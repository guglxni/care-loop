"""Planned check-in calls: when they are due, retries, and what happens with no answer.

``flask run-due-calls`` calls ``run_due_calls`` every few minutes from cron. It places
nothing unless ``SCHEDULED_CALLS_ENABLED=1``.

A call is placed only when all of these hold at the moment of dialing: consent is on the
chart, clinic time is inside calling hours, the chart gives a reason to call, and the
number is allowed. "Not reached" never becomes "missed": silence says nothing about a dose.
"""

import re
import uuid
from datetime import datetime, time, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError, ConflictError, RateLimitError
from app.models import (
    CallPlan,
    CareEvent,
    FactEvidence,
    Medication,
    Patient,
    ScheduledCall,
    VoiceCall,
)
from app.phones import resolve_patient_id_by_phone
from app.schedules import CLINIC_TZ, dose_slots
from app.services.call_guard import check_destination
from app.services.outbound_call import deliver_outbound_call
from app.services.outbound_context import EVENING_HOUR, call_consent_recorded
from app.services.patient_service import PERMISSION_KEY, get_patient
from app.services.voice_service import TERMINAL_STATUSES
from app.timeutil import utcnow
from app.validation import raise_if, reject_unknown_fields, require_choice

CALL_TYPES = ("medication_adherence", "weekly_checkin")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
CALL_FROM = time(9, 0)
CALL_UNTIL = time(21, 0)
MAX_ATTEMPTS = 3
RETRY_AFTER = (timedelta(minutes=45), timedelta(hours=2))
# A call this late is no longer about what it was planned for.
LATE_LIMIT = timedelta(hours=3)
RESULT_LIMIT = timedelta(hours=2)
NOT_REACHED_EVENT = "call_not_reached"
_NOT_REACHED_GROUP = "calls:not-reached"
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def call_plans(session: Session, patient_id: str, *, enabled: bool) -> dict:
    patient = get_patient(session, patient_id)
    plans = session.scalars(select(CallPlan).where(CallPlan.patient_id == patient.id)).all()
    recent = session.scalars(
        select(ScheduledCall)
        .where(ScheduledCall.patient_id == patient.id)
        .order_by(ScheduledCall.due_at.desc())
        .limit(10)
    ).all()
    return {
        "enabled": enabled,
        "consent": call_consent_recorded(session, patient.id),
        "hours": {"from": f"{CALL_FROM:%H:%M}", "until": f"{CALL_UNTIL:%H:%M}"},
        "max_attempts": MAX_ATTEMPTS,
        "plans": [plan.to_dict() for plan in sorted(plans, key=lambda row: row.call_type)],
        "recent": [call.to_dict() for call in recent],
    }


def save_plan(session: Session, patient_id: str, payload: dict) -> None:
    patient = get_patient(session, patient_id)
    details: list[str] = []
    reject_unknown_fields(
        payload, frozenset({"call_type", "local_time", "weekdays", "active"}), details
    )
    call_type = require_choice(payload, "call_type", CALL_TYPES, details)
    local_time = payload.get("local_time")
    if not isinstance(local_time, str) or not _CLOCK.fullmatch(local_time):
        details.append("local_time must be HH:MM")
    elif not CALL_FROM <= _clock(local_time) < CALL_UNTIL:
        details.append(f"local_time must be from {CALL_FROM:%H:%M} and before {CALL_UNTIL:%H:%M}")
    elif call_type == "medication_adherence" and _clock(local_time).hour < EVENING_HOUR:
        details.append(f"A medicine call asks about the evening dose, so it starts after {EVENING_HOUR}:00")
    weekdays = payload.get("weekdays")
    if not isinstance(weekdays, list) or not weekdays or any(day not in WEEKDAYS for day in weekdays):
        details.append("weekdays must list one or more days, such as monday")
    active = payload.get("active")
    if not isinstance(active, bool):
        details.append("active must be true or false")
    raise_if(details)
    if active and not call_consent_recorded(session, patient.id):
        raise ConflictError("Consent to calls is not recorded. Complete an onboarding call first.")
    plan = session.scalar(
        select(CallPlan).where(CallPlan.patient_id == patient.id, CallPlan.call_type == call_type)
    )
    if plan is None:
        plan = CallPlan(patient_id=patient.id, call_type=call_type)
        session.add(plan)
    plan.local_time = local_time
    plan.weekdays = [day for day in WEEKDAYS if day in weekdays]
    plan.active = active
    session.commit()


def due_plans(session: Session, now: datetime) -> list[CallPlan]:
    """Plans whose time has come today and that have no call yet. Changes nothing."""
    local = now.astimezone(CLINIC_TZ)
    plans = session.scalars(select(CallPlan).where(CallPlan.active.is_(True))).all()
    taken = set(
        session.scalars(
            select(ScheduledCall.slot_key).where(
                ScheduledCall.slot_key.in_([_slot_key(plan, local) for plan in plans])
            )
        ).all()
    )
    return [
        plan
        for plan in plans
        if WEEKDAYS[local.weekday()] in plan.weekdays
        and _clock(plan.local_time) <= local.time()
        and _slot_key(plan, local) not in taken
    ]


def run_due_calls(session: Session, now: datetime) -> dict[str, int]:
    """Settle finished calls, add today's, then dial what is due. Safe to run twice at once."""
    _settle(session, now)
    _add_todays_calls(session, now)
    counts = {"placed": 0, "skipped": 0, "waiting": 0}
    pending = session.scalars(
        select(ScheduledCall)
        .where(ScheduledCall.status == "pending", ScheduledCall.due_at <= now)
        .order_by(ScheduledCall.due_at.asc())
    ).all()
    for call in pending:
        counts[_dial(session, call, now)] += 1
    return counts


def _add_todays_calls(session: Session, now: datetime) -> None:
    local = now.astimezone(CLINIC_TZ)
    for plan in due_plans(session, now):
        due_at = datetime.combine(local.date(), _clock(plan.local_time), tzinfo=CLINIC_TZ)
        call = ScheduledCall(
            patient_id=plan.patient_id,
            call_type=plan.call_type,
            slot_key=_slot_key(plan, local),
            due_at=due_at,
        )
        try:
            with session.begin_nested():
                session.add(call)
                session.flush()
        except IntegrityError:
            continue
    session.commit()


def _dial(session: Session, call: ScheduledCall, now: datetime) -> str:
    if now - call.due_at > LATE_LIMIT:
        return _skip(session, call, "The planned time had passed before the scheduler ran.")
    if not CALL_FROM <= now.astimezone(CLINIC_TZ).time() < CALL_UNTIL:
        if call.attempts:
            _not_reached(session, call, "Calling hours ended before the next try.")
            return "skipped"
        return _skip(session, call, "Outside calling hours.")
    patient = session.get(Patient, call.patient_id)
    details: list[str] = []
    recipient = check_destination(patient.contact_number, details)
    if recipient is None:
        return _skip(session, call, "The chart's contact number cannot be dialed.")
    if resolve_patient_id_by_phone(session, recipient) not in (None, patient.id):
        return _skip(session, call, "The contact number is linked to another chart.")
    if call.call_type == "medication_adherence" and not _evening_dose_was_due(session, patient, now):
        return _skip(session, call, "No evening dose was due yet.")

    # Taken before dialing, so two schedulers cannot ring the same person. If this
    # process dies mid-dial the call is reported as having no result, never redialed.
    claimed = session.execute(
        update(ScheduledCall)
        .where(ScheduledCall.id == call.id, ScheduledCall.status == "pending")
        .values(status="dialing", attempts=ScheduledCall.attempts + 1, updated_at=now)
    ).rowcount
    session.commit()
    if not claimed:
        return "waiting"
    session.refresh(call)
    try:
        placed = deliver_outbound_call(session, str(patient.id), call.call_type, recipient)
    except ConflictError as exc:
        return _skip(session, call, exc.message)
    except RateLimitError:
        call.status, call.attempts = "pending", call.attempts - 1
        call.due_at = now + timedelta(minutes=15)
        session.commit()
        return "waiting"
    except ApiError:
        _try_again(session, call, now, "The phone service did not place the call.")
        return "waiting"
    call.status, call.bolna_call_id, call.note = "placed", placed["execution_id"], None
    call.updated_at = now
    session.commit()
    return "placed"


def _settle(session: Session, now: datetime) -> None:
    """Read the results of placed calls. An unanswered call is tried again."""
    open_calls = session.scalars(
        select(ScheduledCall).where(ScheduledCall.status.in_(("placed", "dialing")))
    ).all()
    for call in open_calls:
        result = None
        if call.bolna_call_id:
            result = session.scalar(
                select(VoiceCall.call_status).where(VoiceCall.bolna_call_id == call.bolna_call_id)
            )
        status = (result or "").strip().lower()
        if status == "completed":
            call.status, call.note, call.updated_at = "answered", None, now
            session.commit()
        elif status in TERMINAL_STATUSES:
            _try_again(session, call, now, f"Not answered ({status}).")
        elif now - call.updated_at > RESULT_LIMIT:
            _not_reached(session, call, "No result arrived for this call.")


def _try_again(session: Session, call: ScheduledCall, now: datetime, note: str) -> None:
    if call.attempts >= MAX_ATTEMPTS:
        _not_reached(session, call, note)
        return
    due_at = now + RETRY_AFTER[call.attempts - 1]
    local = due_at.astimezone(CLINIC_TZ)
    same_day = local.date() == now.astimezone(CLINIC_TZ).date()
    if not same_day or not CALL_FROM <= local.time() < CALL_UNTIL:
        _not_reached(session, call, note)
        return
    call.status, call.due_at, call.note, call.updated_at = "pending", due_at, note, now
    session.commit()


def _skip(session: Session, call: ScheduledCall, note: str) -> str:
    call.status, call.note, call.updated_at = "skipped", note[:300], utcnow()
    session.commit()
    return "skipped"


def _not_reached(session: Session, call: ScheduledCall, note: str) -> None:
    """Leave one open item for the care team, whatever the number of unanswered days."""
    call.status, call.note, call.updated_at = "not_reached", note, utcnow()
    rows = session.scalars(
        select(FactEvidence).where(
            FactEvidence.patient_id == call.patient_id,
            FactEvidence.group_key == _NOT_REACHED_GROUP,
        )
    ).all()
    event = next(
        (
            found
            for row in rows
            if (found := session.get(CareEvent, row.care_event_id)) is not None
            and found.status == "open"
        ),
        None,
    )
    earlier = sum(1 for row in rows if event is not None and row.care_event_id == event.id)
    if event is None:
        event = CareEvent(
            id=uuid.uuid4(),
            patient_id=call.patient_id,
            event_type=NOT_REACHED_EVENT,
            event_description="",
            priority="medium",
            status="open",
        )
        session.add(event)
    event.event_description = _not_reached_text(session.get(Patient, call.patient_id), earlier + 1)
    session.flush()
    session.add(
        FactEvidence(
            patient_id=call.patient_id,
            care_event_id=event.id,
            source_key=f"call:{call.slot_key}",
            group_key=_NOT_REACHED_GROUP,
            details={
                "call_type": call.call_type,
                "date": call.slot_key.rsplit(":", 1)[-1],
                "attempts": call.attempts,
                "note": note,
            },
        )
    )
    session.commit()


def _not_reached_text(patient: Patient, count: int) -> str:
    calls = "A planned call was" if count == 1 else f"{count} planned calls were"
    text = f"{calls} not answered. Nothing is known about the topics they covered."
    contact = patient.emergency_contact or {}
    name = contact.get("name")
    if contact.get(PERMISSION_KEY) and isinstance(name, str) and name.strip():
        text += f" {patient.preferred_name} agreed that {name.strip()} may be updated."
    return text


def _evening_dose_was_due(session: Session, patient: Patient, now: datetime) -> bool:
    today = now.astimezone(CLINIC_TZ).date()
    medications = session.scalars(
        select(Medication).where(Medication.patient_id == patient.id, Medication.active.is_(True))
    ).all()
    return any(
        slot <= now and slot.hour >= EVENING_HOUR
        for medication in medications
        for slot in dose_slots(medication, today, today)
    )


def _slot_key(plan: CallPlan, local: datetime) -> str:
    return f"{plan.patient_id}:{plan.call_type}:{local.date().isoformat()}"


def _clock(text: str) -> time:
    return time.fromisoformat(text)
