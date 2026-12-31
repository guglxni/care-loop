"""The update a family member may see about one patient.

Nothing on the chart is shared until the patient's permission is recorded for
their named contact. Every fact says how it is known:

* ``measured``: a device, a clinic, or the phone system recorded it.
* ``reported``: the patient or someone with them said so. It is not proof.
* ``unconfirmed``: it was due and nothing on the chart settles it.
* ``scheduled``: it has not happened yet.

Free text (call summaries, care notes) stays with the care team.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError
from app.models import (
    AdherenceLog,
    CareEvent,
    Consultation,
    HealthReading,
    Medication,
    Patient,
    VoiceCall,
)
from app.services.patient_service import PERMISSION_KEY, get_patient
from app.timeutil import json_number, to_iso, utcnow
from app.validation import raise_if, reject_unknown_fields, require_datetime

CLINIC_TZ = ZoneInfo("Asia/Kolkata")
STALE_READING_DAYS = 7
EARLIEST_YEAR = 2000
MEASURED_SOURCES = frozenset({"cgm", "glucometer", "home_monitor", "clinic"})
UNANSWERED_STATUSES = frozenset({"no_answer", "no-answer", "busy", "failed", "canceled", "cancelled"})
LIMITS = (
    "This update is not medical advice or an emergency alert. "
    "Call the patient or local emergency services if you are worried."
)


def set_permission(session: Session, patient_id: str, payload: dict) -> dict:
    """Record or withdraw the patient's permission to update their contact."""
    patient = get_patient(session, patient_id)
    details: list[str] = []
    reject_unknown_fields(payload, frozenset({"allowed"}), details)
    allowed = payload.get("allowed")
    if not isinstance(allowed, bool):
        details.append("allowed must be true or false")
    raise_if(details)
    contact = {key: value for key, value in (patient.emergency_contact or {}).items() if key != PERMISSION_KEY}
    if allowed:
        if not _text(contact.get("name")):
            raise ConflictError("Add a named contact before recording permission")
        contact[PERMISSION_KEY] = {"recorded_at": to_iso(utcnow())}
    # A new dict, so SQLAlchemy sees the JSON column change.
    patient.emergency_contact = contact
    patient.updated_at = utcnow()
    session.commit()
    return _header(patient)


def build_update(session: Session, patient_id: str, as_of_text: str | None = None) -> dict:
    patient = get_patient(session, patient_id)
    as_of = _as_of(as_of_text)
    update = _header(patient) | {
        "as_of": to_iso(as_of),
        "facts": [],
        "follow_ups": [],
        "limits": LIMITS,
    }
    if update["permission"]["status"] != "granted":
        return update

    doses = _dose_facts(session, patient, as_of)
    glucose = _reading_fact(session, patient, as_of, "blood_glucose", "Glucose")
    pressure = _reading_fact(session, patient, as_of, "systolic_blood_pressure", "Blood pressure")
    call = _last_call(session, patient, as_of)
    visit = _next_visit(session, patient, as_of)

    update["facts"] = [*doses, *(item for item in (glucose, pressure, call, visit) if item)]
    update["follow_ups"] = [
        *_dose_follow_ups(doses),
        *_reading_follow_ups(as_of, glucose, "glucose"),
        *_reading_follow_ups(as_of, pressure, "blood pressure"),
        *_call_follow_ups(call),
        *_care_team_follow_ups(session, patient, as_of),
    ]
    return update


def _header(patient: Patient) -> dict:
    contact = patient.emergency_contact or {}
    permission = contact.get(PERMISSION_KEY)
    recorded_at = permission.get("recorded_at") if isinstance(permission, dict) else None
    return {
        "patient": {"id": str(patient.id), "preferred_name": patient.preferred_name},
        "contact": {"name": _text(contact.get("name")), "relation": _text(contact.get("relation"))},
        "permission": {
            "status": "granted" if recorded_at else "not_recorded",
            "recorded_at": recorded_at,
        },
    }


def _dose_facts(session: Session, patient: Patient, as_of: datetime) -> list[dict]:
    local_day = as_of.astimezone(CLINIC_TZ).date()
    day_start = datetime.combine(local_day, time.min, tzinfo=CLINIC_TZ)
    medications = session.scalars(
        select(Medication)
        .where(
            Medication.patient_id == patient.id,
            Medication.active.is_(True),
            Medication.start_date <= local_day,
        )
        .order_by(Medication.medication_name.asc())
    ).all()
    logs = session.scalars(
        select(AdherenceLog)
        .where(
            AdherenceLog.patient_id == patient.id,
            AdherenceLog.schedule_time >= day_start,
            AdherenceLog.schedule_time < day_start + timedelta(days=1),
            # An inferred row is the system's guess. It settles nothing, and it
            # must not hide what a person said.
            AdherenceLog.source != "inferred",
        )
        .order_by(AdherenceLog.recorded_at.asc())
    ).all()
    latest = {(log.medication_id, log.schedule_time.astimezone(CLINIC_TZ).strftime("%H:%M")): log for log in logs}
    facts = []
    for medication in medications:
        if medication.end_date and medication.end_date < local_day:
            continue
        for clock in _times(medication.schedule):
            due = datetime.combine(local_day, clock, tzinfo=CLINIC_TZ)
            value, basis = _dose_state(latest.get((medication.id, clock.strftime("%H:%M"))), due > as_of)
            facts.append(
                _fact("dose", f"{medication.medication_name} {medication.prescribed_dosage}", value, basis, due)
            )
    return sorted(facts, key=lambda fact: fact["at"])


def _dose_state(log: AdherenceLog | None, upcoming: bool) -> tuple[str, str]:
    if log is not None and log.reported_status in {"taken", "missed"}:
        return log.reported_status, "reported"
    return ("due", "scheduled") if upcoming else ("not confirmed", "unconfirmed")


def _reading_fact(
    session: Session, patient: Patient, as_of: datetime, measurement_type: str, label: str
) -> dict | None:
    row = session.scalar(
        select(HealthReading)
        .where(
            HealthReading.patient_id == patient.id,
            HealthReading.measurement_type == measurement_type,
            HealthReading.data_quality == "valid",
            HealthReading.measured_at <= as_of,
        )
        .order_by(HealthReading.measured_at.desc(), HealthReading.created_at.desc())
        .limit(1)
    )
    if row is None:
        return None
    value = str(json_number(row.value))
    if row.secondary_value is not None:
        value += f"/{json_number(row.secondary_value)}"
    basis = "measured" if row.source in MEASURED_SOURCES else "reported"
    return _fact("reading", label, f"{value} {row.unit}", basis, row.measured_at) | {"source": row.source}


def _last_call(session: Session, patient: Patient, as_of: datetime) -> dict | None:
    row = session.scalar(
        select(VoiceCall)
        .where(VoiceCall.patient_id == patient.id, VoiceCall.created_at <= as_of)
        .order_by(VoiceCall.created_at.desc())
        .limit(1)
    )
    if row is None:
        return None
    status = row.call_status.strip().lower()
    if status == "completed":
        value, basis = "completed", "measured"
    elif status in UNANSWERED_STATUSES:
        value, basis = "not completed", "measured"
    else:
        value, basis = "in progress", "unconfirmed"
    return _fact("call", "Check-in call", value, basis, row.created_at)


def _next_visit(session: Session, patient: Patient, as_of: datetime) -> dict | None:
    row = session.scalar(
        select(Consultation)
        .where(
            Consultation.patient_id == patient.id,
            Consultation.status == "scheduled",
            Consultation.appointment_date > as_of,
        )
        .order_by(Consultation.appointment_date.asc())
        .limit(1)
    )
    if row is None:
        return None
    return _fact("visit", "Next visit", row.clinician, "scheduled", row.appointment_date)


def _dose_follow_ups(doses: list[dict]) -> list[dict]:
    items = []
    for dose in doses:
        if dose["value"] == "missed":
            items.append(_follow_up("dose_missed", f"{dose['label']} was reported missed.", dose["at"]))
        elif dose["basis"] == "unconfirmed":
            items.append(_follow_up("dose_unconfirmed", f"{dose['label']} is not confirmed.", dose["at"]))
    return items


def _reading_follow_ups(as_of: datetime, reading: dict | None, name: str) -> list[dict]:
    if reading is None:
        return [_follow_up("reading_missing", f"No {name} reading is on the chart.", None)]
    if as_of - datetime.fromisoformat(reading["at"]) > timedelta(days=STALE_READING_DAYS):
        return [
            _follow_up("reading_stale", f"No {name} reading in the last {STALE_READING_DAYS} days.", reading["at"])
        ]
    return []


def _call_follow_ups(call: dict | None) -> list[dict]:
    if call is None or call["value"] != "not completed":
        return []
    return [_follow_up("call_missed", "The last check-in call was not completed.", call["at"])]


def _care_team_follow_ups(session: Session, patient: Patient, as_of: datetime) -> list[dict]:
    """Say that an urgent item is open, without repeating what it says."""
    row = session.scalar(
        select(CareEvent)
        .where(
            CareEvent.patient_id == patient.id,
            CareEvent.status == "open",
            CareEvent.priority == "high",
            CareEvent.created_at <= as_of,
        )
        .order_by(CareEvent.created_at.desc())
        .limit(1)
    )
    if row is None:
        return []
    return [_follow_up("care_team", "A high-priority item is open with the care team.", to_iso(row.created_at))]


def _fact(kind: str, label: str, value: str, basis: str, at: datetime) -> dict:
    return {"kind": kind, "label": label, "value": value, "basis": basis, "at": to_iso(at)}


def _follow_up(kind: str, text: str, at: str | None) -> dict:
    return {"kind": kind, "text": text, "at": at}


def _times(schedule: object) -> list[time]:
    raw = schedule.get("times") if isinstance(schedule, dict) else None
    times = []
    for item in raw if isinstance(raw, list) else []:
        try:
            times.append(datetime.strptime(item, "%H:%M").time())
        except (TypeError, ValueError):
            continue
    return times


def _as_of(text: str | None) -> datetime:
    if text is None:
        return utcnow()
    details: list[str] = []
    value = require_datetime({"as_of": text}, "as_of", details, reject_far_future=True)
    if value is not None and value.year < EARLIEST_YEAR:
        details.append("as_of is out of range")
    raise_if(details)
    return value


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None
