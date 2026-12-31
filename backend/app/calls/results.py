"""Map a completed Bolna execution onto adherence logs, care events, and the voice call.

Nothing here places a call or creates a medication. Uncertain self-report is stored
as unknown. A dose is marked missed only when the extraction says missed. A concern
that names an emergency symptom is saved as high priority.

Each saved fact keeps the words behind it. When the extraction offers a quote that is
not in the transcript, the dose is stored as unknown, because the answer cannot be
trusted.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calls.extraction import collect_fields, is_affirmative, is_blank, token
from app.calls.language import language_code
from app.calls.red_flags import mentions_emergency
from app.calls.transcript import NOT_FOUND, VERIFIED, check_quote, person_lines
from app.models import AdherenceLog, CareEvent, FactEvidence, Medication, Patient, VoiceCall
from app.schedules import last_slot_before
from app.timeutil import utcnow
from app.validation import require_datetime

SOURCE = "call_self_report"
CONCERN_EVENT = "patient_concern"
FOLLOW_UP_EVENT = "follow_up_task"
UNCLEAR_MEDICINE_EVENT = "medicine_unclear"
FOLLOW_UP_DESCRIPTION = "Follow-up requested from the call."
MAX_MEDICINES_PER_CALL = 20
MAX_QUOTE = 500
_STATUS_BY_TOKEN = {
    "missed": "missed",
    "taken": "taken",
    "uncertain": "unknown",
    "unknown": "unknown",
}
_SENTINELS = frozenset({"not_discussed", "none", "n_a", "na", "null", "skipped"})
_CALL_TYPES = frozenset({"outbound", "inbound"})
_ADHERENCE_STATUSES = frozenset({"taken", "missed", "unknown"})


def save_call_result(session: Session, payload: dict) -> dict:
    """Validate and commit chart rows for one execution. The caller does not need a webhook."""
    staged = stage_call_result(session, payload)
    voice_call = staged["voice_call"]
    if voice_call is not None:
        staged["care_events"].extend(stage_spoken_emergency(session, payload, voice_call))
    session.commit()
    for row in (*staged["adherence_logs"], *staged["care_events"]):
        session.refresh(row)
    if voice_call is not None:
        session.refresh(voice_call)
    return {
        "ignored": staged["ignored"],
        "adherence_logs": [row.to_dict() for row in staged["adherence_logs"]],
        "care_events": [row.to_dict() for row in staged["care_events"]],
        "voice_call": voice_call.to_dict() if voice_call is not None else None,
    }


def stage_call_result(
    session: Session,
    payload: dict,
    *,
    patient: Patient | None = None,
    voice_call: VoiceCall | None = None,
) -> dict:
    """Add validated rows to the current transaction. The caller commits."""
    empty = {"ignored": True, "adherence_logs": [], "care_events": [], "voice_call": None}
    if not isinstance(payload, dict) or not _is_completed(payload):
        return empty
    raw_extracted = payload.get("extracted_data")
    if not isinstance(raw_extracted, dict) or is_blank(raw_extracted):
        return empty

    flat = collect_fields(raw_extracted)
    resolved = patient if patient is not None else _patient_from_payload(session, payload)
    voice_call = _upsert_voice_call(session, payload, raw_extracted, resolved, voice_call)
    chart_patient = _chart_patient(session, resolved, voice_call)
    logs: list[AdherenceLog] = []
    events: list[CareEvent] = []
    if chart_patient is not None:
        language = language_code(flat.get("preferred_language"))
        if language is not None:
            chart_patient.preferred_language = language
        call = _Call(payload.get("transcript"), voice_call)
        for answer in _medicine_answers(flat):
            log = _stage_adherence(session, chart_patient, payload, answer, call)
            if log is not None:
                logs.append(log)
            elif _names_no_medicine(session, chart_patient, payload, answer):
                staged = _add_event(
                    session, chart_patient, UNCLEAR_MEDICINE_EVENT, _unclear_text(answer), call
                )
                events.extend([staged] if staged else [])
        events.extend(_stage_events(session, chart_patient, flat, call))
    return {
        "ignored": False,
        "adherence_logs": logs,
        "care_events": events,
        "voice_call": voice_call,
    }


def stage_spoken_emergency(
    session: Session, payload: dict, voice_call: VoiceCall
) -> list[CareEvent]:
    """Read the person's own lines for emergency symptoms, whatever the model extracted.

    One item per call. It stays open even if the person later plays the symptom down,
    and it is raised for a call that ended early.
    """
    spoken = next(
        (line for line in person_lines(payload.get("transcript")) if mentions_emergency(line)), None
    )
    if spoken is None:
        return []
    session.flush()
    key = f"spoken-emergency:{voice_call.bolna_call_id}"
    if session.scalar(
        select(FactEvidence.id).where(
            FactEvidence.patient_id == voice_call.patient_id,
            FactEvidence.source_key == key,
        )
    ):
        return []
    row = CareEvent(
        id=uuid.uuid4(),
        patient_id=voice_call.patient_id,
        event_type=CONCERN_EVENT,
        event_description="Possible emergency symptom said on a call.",
        priority="high",
        status="open",
    )
    session.add(row)
    session.flush()
    session.add(
        FactEvidence(
            patient_id=voice_call.patient_id,
            care_event_id=row.id,
            voice_call_id=voice_call.id,
            source_key=key,
            quote=spoken[:MAX_QUOTE],
            quote_check=VERIFIED,
            details={},
        )
    )
    return [row]


class _Call:
    """The transcript and stored call that this call's facts point back to."""

    def __init__(self, transcript: object, voice_call: VoiceCall | None) -> None:
        self.transcript = transcript
        self.voice_call = voice_call

    def evidence(self, patient: Patient, source_key: str, claimed: object, text: str | None):
        """``claimed`` is a quote the extraction gave. ``text`` is its summary of the answer."""
        quote = text
        if isinstance(claimed, str) and claimed.strip() and not _is_sentinel(claimed):
            quote = claimed.strip()[:MAX_QUOTE]
        if quote is None:
            return None
        check = check_quote(quote, self.transcript)
        return FactEvidence(
            patient_id=patient.id,
            voice_call_id=self.voice_call.id if self.voice_call is not None else None,
            source_key=source_key,
            quote=quote[:MAX_QUOTE] if check == VERIFIED else None,
            quote_check=check,
            details={"summary": text[:MAX_QUOTE]} if text else {},
        )

    def contradicts(self, claimed: object) -> bool:
        """True when a quote was offered and the transcript does not contain it."""
        return (
            isinstance(claimed, str)
            and bool(claimed.strip())
            and not _is_sentinel(claimed)
            and check_quote(claimed, self.transcript) == NOT_FOUND
        )


def _medicine_answers(flat: dict) -> list[dict]:
    """One dict per medicine. A call without a ``medications`` list has a single answer."""
    listed = flat.get("medications")
    if not isinstance(listed, list):
        return [flat]
    answers = []
    for item in listed[:MAX_MEDICINES_PER_CALL]:
        if not isinstance(item, dict):
            continue
        answers.append(
            {
                "medication_id": item.get("medication_id"),
                "medication_name": item.get("name", item.get("medication_name")),
                "medication_status": item.get("status", item.get("medication_status")),
                "missed_reason": item.get("reason", item.get("missed_reason")),
                "medication_quote": item.get("quote", item.get("medication_quote")),
                "schedule_time": item.get("schedule_time", flat.get("schedule_time")),
            }
        )
    return answers or [flat]


def _names_no_medicine(session: Session, patient: Patient, payload: dict, answer: dict) -> bool:
    """A real answer that could be about any of several medicines."""
    return (
        _reported_status(answer) in _ADHERENCE_STATUSES
        and _explicit_medication_id(payload, answer) is None
        and _medication_name(answer) is None
        and len(_active_medications(session, patient.id)) > 1
    )


def _unclear_text(answer: dict) -> str:
    return (
        f"The call recorded a medicine as {_reported_status(answer)}, "
        "but not which medicine. Ask again before marking a dose."
    )


def _chart_patient(
    session: Session,
    patient: Patient | None,
    voice_call: VoiceCall | None,
) -> Patient | None:
    if voice_call is not None and patient is not None and voice_call.patient_id != patient.id:
        return None
    if patient is not None:
        return patient
    if voice_call is None:
        return None
    return session.get(Patient, voice_call.patient_id)


def _stage_adherence(
    session: Session,
    patient: Patient,
    payload: dict,
    flat: dict,
    call: _Call,
) -> AdherenceLog | None:
    reported_status = _reported_status(flat)
    if reported_status not in _ADHERENCE_STATUSES:
        return None
    medication = _resolve_medication(session, patient, payload, flat)
    if medication is None or medication.patient_id != patient.id:
        return None
    schedule_time = _schedule_time(payload, flat, medication)
    if schedule_time is None:
        return None
    reason = _reason(flat)
    if reason is not None and len(reason) > 500:
        return None
    claimed = flat.get("medication_quote")
    if call.contradicts(claimed):
        reported_status = "unknown"
    row = AdherenceLog(
        id=uuid.uuid4(),
        patient_id=patient.id,
        medication_id=medication.id,
        schedule_time=schedule_time,
        reported_status=reported_status,
        reported_reason=reason,
        recorded_at=utcnow(),
        source=SOURCE,
    )
    if row.reported_status not in _ADHERENCE_STATUSES or row.source != SOURCE:
        return None
    session.add(row)
    session.flush()
    evidence = call.evidence(patient, f"dose:{row.id}", claimed, reason)
    if evidence is not None:
        evidence.adherence_log_id = row.id
        session.add(evidence)
    return row


def _stage_events(
    session: Session, patient: Patient, flat: dict, call: _Call
) -> list[CareEvent]:
    rows: list[CareEvent] = []
    concern = _concern_text(flat)
    reports = [concern] if concern is not None else []
    # A medication call skips the concern question, so an emergency may only appear
    # in the reason a dose was missed.
    reason = _reason(flat)
    if reason is not None and mentions_emergency(reason) and not mentions_emergency(concern):
        reports.append(reason)
    for report in reports:
        claimed = flat.get("concern_quote") if report == concern else None
        staged = _add_event(session, patient, CONCERN_EVENT, report, call, claimed)
        if staged is not None:
            rows.append(staged)
    if _follow_up_required(flat):
        staged = _add_event(session, patient, FOLLOW_UP_EVENT, _follow_up_description(flat), call)
        if staged is not None:
            rows.append(staged)
    return rows


def _add_event(
    session: Session,
    patient: Patient,
    event_type: str,
    description: str,
    call: _Call,
    claimed: object = None,
) -> CareEvent | None:
    if not isinstance(description, str):
        return None
    text = description.strip()
    if not text or len(text) > 4000 or _is_sentinel(text):
        return None
    row = CareEvent(
        id=uuid.uuid4(),
        patient_id=patient.id,
        event_type=event_type,
        event_description=text,
        priority="high" if mentions_emergency(text) else "medium",
        status="open",
        resolved_at=None,
    )
    session.add(row)
    session.flush()
    # Only a concern repeats the person. The other texts are written by this module.
    text = text if event_type == CONCERN_EVENT else None
    evidence = call.evidence(patient, f"event:{row.id}", claimed, text)
    if evidence is not None:
        evidence.care_event_id = row.id
        session.add(evidence)
    return row


def _upsert_voice_call(
    session: Session,
    payload: dict,
    raw_extracted: dict,
    patient: Patient | None,
    voice_call: VoiceCall | None,
) -> VoiceCall | None:
    summary = _summary(payload)
    bolna_call_id = _bolna_call_id(payload)
    if voice_call is None and bolna_call_id is not None:
        voice_call = session.scalar(select(VoiceCall).where(VoiceCall.bolna_call_id == bolna_call_id))
    if voice_call is not None:
        if summary is not None:
            voice_call.summary = summary
        voice_call.extracted_data = raw_extracted
        voice_call.call_status = "completed"
        return voice_call
    if patient is None or bolna_call_id is None:
        return None
    call_type = _call_type(payload)
    language = _language(payload, patient)
    if call_type is None or language is None:
        return None
    row = VoiceCall(
        patient_id=patient.id,
        bolna_call_id=bolna_call_id,
        call_type=call_type,
        language=language,
        call_status="completed",
        summary=summary,
        extracted_data=raw_extracted,
    )
    session.add(row)
    return row


def _resolve_medication(
    session: Session,
    patient: Patient,
    payload: dict,
    flat: dict,
) -> Medication | None:
    explicit = _explicit_medication_id(payload, flat)
    if explicit is not None:
        parsed = _uuid(explicit)
        if parsed is None:
            return None
        return session.scalar(
            select(Medication).where(Medication.id == parsed, Medication.patient_id == patient.id)
        )
    name = _medication_name(flat)
    if name is not None:
        return _match_name(session, patient.id, name)
    active = _active_medications(session, patient.id)
    if len(active) == 1:
        return active[0]
    return None


def _explicit_medication_id(payload: dict, flat: dict) -> object | None:
    candidates: list[object] = []
    if "medication_id" in flat:
        candidates.append(flat.get("medication_id"))
    if "medication_id" in payload:
        candidates.append(payload.get("medication_id"))
    context = payload.get("context_details")
    if isinstance(context, dict):
        recipient = context.get("recipient_data")
        if isinstance(recipient, dict) and "medication_id" in recipient:
            candidates.append(recipient.get("medication_id"))
    for candidate in candidates:
        if is_blank(candidate):
            continue
        return candidate
    return None


def _match_name(session: Session, patient_id: uuid.UUID, name: str) -> Medication | None:
    target = name.strip().lower()
    rows = session.scalars(select(Medication).where(Medication.patient_id == patient_id)).all()
    matches = [row for row in rows if row.medication_name.strip().lower() == target]
    if len(matches) == 1:
        return matches[0]
    active = [row for row in matches if row.active]
    if len(active) == 1:
        return active[0]
    return None


def _active_medications(session: Session, patient_id: uuid.UUID) -> list[Medication]:
    today = datetime.now(timezone.utc).date()
    rows = session.scalars(
        select(Medication).where(Medication.patient_id == patient_id, Medication.active.is_(True))
    ).all()
    return [row for row in rows if row.end_date is None or row.end_date >= today]


def _reported_status(flat: dict) -> str | None:
    if "medication_status" in flat:
        raw = flat.get("medication_status")
    elif "medication_adherence" in flat:
        raw = flat.get("medication_adherence")
    else:
        return None
    if not isinstance(raw, str):
        return None
    return _STATUS_BY_TOKEN.get(token(raw))


def _concern_text(flat: dict) -> str | None:
    if "concern" in flat:
        raw = flat.get("concern")
    elif "patient_concern" in flat:
        raw = flat.get("patient_concern")
    else:
        return None
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text or len(text) > 4000 or _is_sentinel(text):
        return None
    return text


def _follow_up_required(flat: dict) -> bool:
    """``follow_up`` is the live disposition. ``follow_up_required`` is the earlier name."""
    return any(is_affirmative(flat.get(name)) for name in ("follow_up", "follow_up_required"))


def _follow_up_description(flat: dict) -> str:
    for key in ("follow_up_note", "follow_up_reason"):
        value = flat.get(key)
        if not isinstance(value, str):
            continue
        text = value.strip()
        if text and not _is_sentinel(text) and len(text) <= 4000:
            return text
    return FOLLOW_UP_DESCRIPTION


def _reason(flat: dict) -> str | None:
    for key in ("missed_reason", "reported_reason", "reason"):
        value = flat.get(key)
        if not isinstance(value, str):
            continue
        text = value.strip()
        if not text or _is_sentinel(text) or len(text) > 500:
            continue
        return text
    return None


def _medication_name(flat: dict) -> str | None:
    for key in ("medication_name", "medication"):
        value = flat.get(key)
        if not isinstance(value, str):
            continue
        text = value.strip()
        if not text or _is_sentinel(text) or token(text) in _STATUS_BY_TOKEN:
            continue
        return text
    return None


def _schedule_time(payload: dict, flat: dict, medication: Medication) -> datetime | None:
    """The dose this answer is about. Without one, the latest dose due before the call."""
    if flat.get("schedule_time") is not None:
        return _parse_datetime(flat.get("schedule_time"))
    if payload.get("schedule_time") is not None:
        return _parse_datetime(payload.get("schedule_time"))
    for key in ("updated_at", "created_at", "initiated_at"):
        if payload.get(key) is None:
            continue
        parsed = _parse_datetime(payload.get(key))
        if parsed is not None:
            return last_slot_before(medication, parsed) or parsed
    now = utcnow()
    return last_slot_before(medication, now) or now


def _parse_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            return None
        return value.astimezone(timezone.utc)
    if not isinstance(value, str):
        return None
    details: list[str] = []
    return require_datetime({"value": value}, "value", details, reject_far_future=False)


def _summary(payload: dict) -> str | None:
    value = payload.get("summary")
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > 8000:
        return None
    return text


def _bolna_call_id(payload: dict) -> str | None:
    for key in ("id", "bolna_call_id", "execution_id"):
        if key not in payload or payload[key] is None:
            continue
        value = payload[key]
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            text = str(value)
        elif isinstance(value, str):
            text = value.strip()
        else:
            return None
        if not text or len(text) > 200:
            return None
        return text
    return None


def _call_type(payload: dict) -> str | None:
    candidates = [payload.get("call_type")]
    telephony = payload.get("telephony_data")
    if isinstance(telephony, dict):
        candidates.append(telephony.get("call_type"))
    saw_explicit = False
    for candidate in candidates:
        if candidate is None:
            continue
        saw_explicit = True
        if isinstance(candidate, str) and candidate.strip().lower() in _CALL_TYPES:
            return candidate.strip().lower()
    if saw_explicit:
        return None
    return "outbound"


def _language(payload: dict, patient: Patient | None) -> str | None:
    value = payload.get("language")
    if isinstance(value, str) and value.strip():
        text = value.strip()
        if len(text) > 35 or any(character.isspace() for character in text):
            return None
        return text
    if patient is not None and patient.preferred_language.strip():
        return patient.preferred_language.strip()
    return None


def _patient_from_payload(session: Session, payload: dict) -> Patient | None:
    candidates: list[str] = []
    direct = payload.get("patient_id")
    if isinstance(direct, str) and direct.strip():
        candidates.append(direct.strip())
    context = payload.get("context_details")
    if isinstance(context, dict):
        recipient = context.get("recipient_data")
        if isinstance(recipient, dict):
            nested = recipient.get("patient_id")
            if isinstance(nested, str) and nested.strip():
                candidates.append(nested.strip())
    for candidate in candidates:
        parsed = _uuid(candidate)
        if parsed is None:
            continue
        patient = session.get(Patient, parsed)
        if patient is not None:
            return patient
    return None


def _is_completed(payload: dict) -> bool:
    status = payload.get("status")
    return isinstance(status, str) and status.strip().lower() == "completed"


def _is_sentinel(value: str) -> bool:
    return token(value) in _SENTINELS


def _uuid(value: object) -> uuid.UUID | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return uuid.UUID(value.strip())
    except ValueError:
        return None
