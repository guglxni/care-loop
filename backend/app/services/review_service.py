"""Run the care rules over a chart and keep one open item per problem.

``intelligence`` reads a chart and returns findings. This module gives it the chart,
groups what it returns, and saves the groups as care events with their evidence.

Two kinds of item behave differently:

* A **rule** item (a reading or missed doses met a rule) is a record of something that
  happened. New matches join an open item. After someone acknowledges it, the next
  match opens a new one, so a fresh reading is never hidden behind an old answer.
* A **gap** item (a reading or visit is missing) describes the present. It is updated
  on each review and closes by itself once nothing is missing.

A finding a person resolved does not come back.
"""

import logging
import sys
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

# ``intelligence/`` sits beside ``backend/`` in the repository. Appended, not inserted,
# so nothing at the repository root can shadow an installed package.
_REPO_ROOT = str(Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.append(_REPO_ROOT)

from intelligence.engine import evaluate  # noqa: E402
from intelligence.models import (  # noqa: E402
    CarePlan as PlanRecord,
    Consultation as VisitRecord,
    DoseEvent,
    Finding,
    PatientRecord,
    Reading,
)
from intelligence.rules import get_rule, iter_rules, load_catalog  # noqa: E402

from app.errors import ConflictError, NotFoundError  # noqa: E402
from app.models import (  # noqa: E402
    AdherenceLog,
    CareEvent,
    CarePlan,
    Consultation,
    FactEvidence,
    HealthReading,
    Medication,
    Patient,
)
from app.schedules import CLINIC_TZ, dose_slots  # noqa: E402
from app.services.patient_service import get_patient  # noqa: E402
from app.timeutil import json_number, to_iso, utcnow  # noqa: E402
from app.validation import raise_if, reject_unknown_fields, require_choice  # noqa: E402

logger = logging.getLogger(__name__)

WINDOW_DAYS = 7
MG_PER_MMOL = 18.016
OPEN_STATUSES = ("open", "acknowledged")
RECENT_RESOLVED = 10
_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
_GAP_GROUPS = {
    "glucose_missing": "gap:glucose",
    "bp_missing": "gap:blood-pressure",
    "adherence_unconfirmed": "gap:doses-unconfirmed",
    "adherence_missed": "gap:doses-missed",
}
# The engine also groups its own findings. These would repeat the items above.
_REPEATS = frozenset({"repeated_monitoring_gap", "recurring_adherence_concern", "pending_care_task"})
_MEASURED = frozenset({"cgm", "glucometer", "home_monitor", "clinic"})
_COMPARATORS = {
    "gt": "above",
    "gte": "at or above",
    "lt": "below",
    "lte": "at or below",
    "eq": "equal to",
}
_METRICS = {
    "blood_glucose": "glucose",
    "systolic_blood_pressure": "systolic blood pressure",
    "diastolic_blood_pressure": "diastolic blood pressure",
}


@dataclass
class _Group:
    key: str
    event_type: str
    findings: dict[str, Finding] = field(default_factory=dict)

    @property
    def is_gap(self) -> bool:
        return self.key.startswith("gap:")


def review_chart(session: Session, patient_id: str, as_of: datetime | None = None) -> dict:
    """Bring the patient's items up to date, then return them."""
    patient = get_patient(session, patient_id)
    as_of = as_of or utcnow()
    try:
        _save_groups(session, patient, _groups(session, patient, as_of), close_gaps=True)
        session.commit()
    except IntegrityError:
        # Another review saved the same findings first. Theirs is as good as ours.
        session.rollback()
    return work_list(session, patient_id)


def review_after_write(session: Session, patient_id: object) -> None:
    """Check rules right after a reading or dose is saved. Never fails that save.

    Gaps are left to ``review_chart``: a missing reading is not caused by a new one.
    """
    try:
        patient = get_patient(session, str(patient_id))
        groups = [group for group in _groups(session, patient, utcnow()) if not group.is_gap]
        _save_groups(session, patient, groups, close_gaps=False)
        session.commit()
    except IntegrityError:
        session.rollback()
    except (SQLAlchemyError, ValueError, TypeError):
        session.rollback()
        logger.exception("chart_review_failed patient_id=%s", patient_id)


def work_list(session: Session, patient_id: str) -> dict:
    """Open items, most urgent first, then the last few resolved ones."""
    patient = get_patient(session, patient_id)
    events = session.scalars(
        select(CareEvent)
        .where(CareEvent.patient_id == patient.id)
        .order_by(CareEvent.created_at.desc())
    ).all()
    current = [event for event in events if event.status in OPEN_STATUSES]
    current.sort(key=lambda event: (_PRIORITY_ORDER[event.priority], event.status != "open"))
    resolved = [event for event in events if event.status == "resolved"][:RECENT_RESOLVED]
    evidence = _evidence_by_event(session, [*current, *resolved])
    open_items = [_item(event, evidence.get(event.id, [])) for event in current]
    _add_spoken_words(session, patient.id, open_items)
    return {
        "patient": {"id": str(patient.id), "preferred_name": patient.preferred_name},
        "items": open_items,
        "resolved": [_item(event, evidence.get(event.id, [])) for event in resolved],
    }


def set_event_status(session: Session, patient_id: str, event_id: str, payload: dict) -> dict:
    """Acknowledge or resolve one item. A resolved item stays resolved."""
    patient = get_patient(session, patient_id)
    details: list[str] = []
    reject_unknown_fields(payload, frozenset({"status"}), details)
    status = require_choice(payload, "status", ("acknowledged", "resolved"), details)
    raise_if(details)
    try:
        event = session.get(CareEvent, uuid.UUID(event_id))
    except ValueError:
        event = None
    if event is None or event.patient_id != patient.id:
        raise NotFoundError("Care event not found")
    if event.status == "resolved" and status != "resolved":
        raise ConflictError("This item is already resolved")
    if event.status != status:
        event.status = status
        event.resolved_at = utcnow() if status == "resolved" else None
        session.commit()
    return _item(event, _evidence_by_event(session, [event]).get(event.id, []))


def watch_rules(session: Session, patient_id: str) -> dict:
    """Every rule in the catalog, and whether it is on for this patient."""
    patient = get_patient(session, patient_id)
    plans = _care_plans(session, patient)
    enabled = {rule_id for plan in plans for rule_id in _rule_ids(plan)}
    approval = next(
        (
            plan.escalation_protocol["rule_approval"]
            for plan in plans
            if isinstance((plan.escalation_protocol or {}).get("rule_approval"), dict)
        ),
        None,
    )
    return {
        "has_care_plan": bool(plans),
        "approval": approval,
        "rules": [
            {
                "id": rule["id"],
                "text": _rule_text(rule),
                "priority": rule["priority"],
                "reviewed": rule["approved"],
                "enabled": rule["approved"] and rule["id"] in enabled,
            }
            for rule in iter_rules(load_catalog())
        ],
    }


def set_watch_rules(session: Session, patient_id: str, payload: dict) -> dict:
    """Turn reviewed rules on for one patient, in the name of the clinician who asked.

    There is no sign-in per person yet, so ``approved_by`` is what the operator typed.
    """
    patient = get_patient(session, patient_id)
    details: list[str] = []
    reject_unknown_fields(payload, frozenset({"rule_ids", "approved_by"}), details)
    rule_ids = payload.get("rule_ids")
    if not isinstance(rule_ids, list) or not all(isinstance(item, str) for item in rule_ids):
        details.append("rule_ids must be a list of rule ids")
        rule_ids = []
    catalog = load_catalog()
    for rule_id in rule_ids:
        rule = get_rule(catalog, rule_id)
        if rule is None:
            details.append(f"{rule_id[:80]} is not a known rule")
        elif rule["approved"] is not True:
            details.append(f"{rule_id} has not been reviewed by a clinician and cannot be turned on")
    approved_by = payload.get("approved_by")
    if not isinstance(approved_by, str) or not 0 < len(approved_by.strip()) <= 120:
        details.append("approved_by must be the clinician's name")
    raise_if(details)
    plans = _care_plans(session, patient)
    if not plans:
        raise ConflictError("Add a care plan before turning on rules")
    chosen = sorted(set(rule_ids))
    approval = {"approved_by": approved_by.strip(), "recorded_at": to_iso(utcnow())}
    for plan in plans:
        plan.approved_rules = chosen
        plan.escalation_protocol = {**(plan.escalation_protocol or {}), "rule_approval": approval}
    session.commit()
    review_after_write(session, patient.id)
    return watch_rules(session, patient_id)


# --- Reading the chart -------------------------------------------------------


def _groups(session: Session, patient: Patient, as_of: datetime) -> list[_Group]:
    local = as_of.astimezone(CLINIC_TZ)
    since = local.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=WINDOW_DAYS - 1)
    rows = session.scalars(
        select(HealthReading).where(
            HealthReading.patient_id == patient.id,
            HealthReading.measured_at >= since,
            HealthReading.measured_at <= as_of,
        )
    ).all()
    record = PatientRecord(
        patient_id=str(patient.id),
        preferred_name=patient.preferred_name,
        doses=_doses(session, patient, since, local),
        readings=[_reading(row) for row in rows],
        consultations=_visits(session, patient),
        care_plans=[_plan(row) for row in _care_plans(session, patient)],
    )
    catalog = load_catalog()
    result = evaluate(record, local, catalog)
    groups: dict[str, _Group] = {}
    for finding in _strictest(result.findings, catalog):
        if finding.kind in _REPEATS:
            continue
        if finding.rule_id is not None:
            key = f"rule:{finding.rule_id}"
        else:
            key = _GAP_GROUPS.get(finding.kind, f"gap:{finding.dedupe_key}")
        group = groups.setdefault(key, _Group(key, finding.kind))
        group.findings[_source_key(finding)] = finding
    return list(groups.values())


def _strictest(findings: list[Finding], catalog: dict) -> list[Finding]:
    """A reading that met several rules for one measure counts once, under the strictest."""

    def strictness(finding: Finding) -> tuple[int, float]:
        rule = get_rule(catalog, finding.rule_id)
        value = float(rule["value"])
        return -_PRIORITY_ORDER[finding.priority], -value if rule["comparator"] in ("lt", "lte") else value

    kept: list[Finding] = []
    best: dict[tuple, Finding] = {}
    for finding in findings:
        if finding.rule_id is None or "measured_at" not in finding.evidence:
            kept.append(finding)
            continue
        rule = get_rule(catalog, finding.rule_id)
        key = (rule["metric"], finding.evidence["measured_at"], finding.evidence["value"])
        if key not in best or strictness(finding) > strictness(best[key]):
            best[key] = finding
    return [*kept, *best.values()]


def _reading(row: HealthReading) -> Reading:
    value, unit = float(row.value), row.unit
    if row.measurement_type == "blood_glucose" and unit == "mmol/L":
        # The rules are written in mg/dL. Without this a low mmol/L reading is never checked.
        value, unit = round(value * MG_PER_MMOL, 1), "mg/dL"
    return Reading(
        measurement_type=row.measurement_type,
        value=value,
        secondary_value=float(row.secondary_value) if row.secondary_value is not None else None,
        unit=unit,
        measurement_context=row.measurement_context,
        measured_at=row.measured_at,
        source=row.source,
        data_quality=row.data_quality,
    )


def _doses(session: Session, patient: Patient, since: datetime, until: datetime) -> list[DoseEvent]:
    logs = session.scalars(
        select(AdherenceLog)
        .where(
            AdherenceLog.patient_id == patient.id,
            AdherenceLog.schedule_time >= since,
            # An inferred row is the system's guess, not a report.
            AdherenceLog.source != "inferred",
        )
        .order_by(AdherenceLog.recorded_at.asc())
    ).all()
    latest = {(log.medication_id, _minute(log.schedule_time)): log for log in logs}
    medications = session.scalars(
        select(Medication).where(Medication.patient_id == patient.id, Medication.active.is_(True))
    ).all()
    doses = []
    for medication in medications:
        for slot in dose_slots(medication, since.date(), until.date()):
            if slot > until:
                continue
            log = latest.get((medication.id, _minute(slot)))
            doses.append(
                DoseEvent(
                    medication_id=str(medication.id),
                    medication_name=medication.medication_name,
                    prescribed_dosage=medication.prescribed_dosage,
                    schedule_time=slot,
                    reported_status=log.reported_status if log else None,
                    reported_reason=(log.reported_reason or None) if log else None,
                    report_source=log.source if log else None,
                )
            )
    return doses


def _visits(session: Session, patient: Patient) -> list[VisitRecord]:
    rows = session.scalars(select(Consultation).where(Consultation.patient_id == patient.id)).all()
    return [
        VisitRecord(
            id=str(row.id),
            clinician=row.clinician,
            appointment_date=row.appointment_date,
            consultation_type=row.consultation_type,
            status=row.status,
        )
        for row in rows
    ]


def _plan(row: CarePlan) -> PlanRecord:
    return PlanRecord(
        id=str(row.id),
        condition=row.condition,
        monitoring_schedule=row.monitoring_schedule or {},
        approved_rule_ids=_rule_ids(row),
        escalation_protocol=row.escalation_protocol or {},
    )


def _care_plans(session: Session, patient: Patient) -> list[CarePlan]:
    return list(
        session.scalars(
            select(CarePlan)
            .where(CarePlan.patient_id == patient.id)
            .order_by(CarePlan.created_at.desc())
        ).all()
    )


def _rule_ids(plan: CarePlan) -> list[str]:
    return [item for item in plan.approved_rules or [] if isinstance(item, str) and item.strip()]


def _minute(moment: datetime) -> str:
    return moment.astimezone(CLINIC_TZ).strftime("%Y-%m-%dT%H:%M")


def _source_key(finding: Finding) -> str:
    """Repeated missed doses share one engine key, so add the newest dose to tell them apart."""
    missed = finding.evidence.get("missed_schedule_times")
    return f"{finding.dedupe_key}:{missed[-1]}" if missed else finding.dedupe_key


# --- Saving items ------------------------------------------------------------


def _save_groups(
    session: Session, patient: Patient, groups: Iterable[_Group], *, close_gaps: bool
) -> None:
    rows = session.scalars(select(FactEvidence).where(FactEvidence.patient_id == patient.id)).all()
    known = {row.source_key: row for row in rows}
    event_ids = {row.care_event_id for row in rows if row.group_key and row.care_event_id}
    events = {
        event.id: event
        for event in session.scalars(select(CareEvent).where(CareEvent.id.in_(event_ids))).all()
    }
    active: dict[str, CareEvent] = {}
    for row in rows:
        event = events.get(row.care_event_id)
        if row.group_key is None or event is None:
            continue
        statuses = OPEN_STATUSES if row.group_key.startswith("gap:") else ("open",)
        if event.status in statuses:
            active[row.group_key] = event

    seen = set()
    for group in groups:
        seen.add(group.key)
        _save_group(session, patient, group, active.get(group.key), known)
    if close_gaps:
        for key, event in active.items():
            if key.startswith("gap:") and key not in seen:
                event.status = "resolved"
                event.resolved_at = utcnow()


def _save_group(
    session: Session,
    patient: Patient,
    group: _Group,
    event: CareEvent | None,
    known: dict[str, FactEvidence],
) -> None:
    fresh = {key: finding for key, finding in group.findings.items() if key not in known}
    mine = [row for row in known.values() if event is not None and row.care_event_id == event.id]
    if event is not None and group.is_gap:
        for row in mine:
            if row.source_key not in group.findings:
                session.delete(row)
        mine = [row for row in mine if row.source_key in group.findings]
        if not mine and not fresh:
            # What is still missing was already resolved by a person in another item.
            event.status, event.resolved_at = "resolved", utcnow()
            return
    elif not fresh:
        return
    if event is None:
        if not fresh:
            return
        event = CareEvent(
            id=uuid.uuid4(),
            patient_id=patient.id,
            event_type=group.event_type,
            event_description="",
            priority="low",
            status="open",
        )
        session.add(event)
    details = [*(row.details for row in mine), *(finding.evidence for finding in fresh.values())]
    priorities = [finding.priority for finding in group.findings.values()]
    if mine:
        priorities.append(event.priority)
    event.priority = min(priorities, key=_PRIORITY_ORDER.__getitem__)
    event.event_description = _describe(group, details)
    session.flush()
    for key, finding in fresh.items():
        session.add(
            FactEvidence(
                patient_id=patient.id,
                care_event_id=event.id,
                source_key=key,
                group_key=group.key,
                rule_id=finding.rule_id,
                team=finding.evidence.get("team"),
                details=finding.evidence,
            )
        )


# --- Wording -----------------------------------------------------------------


def _describe(group: _Group, details: list[dict]) -> str:
    count = len(details)
    if group.key.startswith("rule:"):
        rule = get_rule(load_catalog(), group.key.removeprefix("rule:"))
        if rule["metric"] == "adherence_missed":
            latest = max(details, key=lambda item: item["missed_schedule_times"][-1])
            return f"{latest['medication_name']}: {latest['count']} doses reported missed in 7 days."
        latest = max(details, key=lambda item: item["measured_at"])
        readings = "reading" if count == 1 else "readings"
        return (
            f"{count} {readings} matched: {_rule_text(rule)}. "
            f"Latest {json_number(latest['value'])} {latest['unit']}."
        )
    if group.key in ("gap:glucose", "gap:blood-pressure"):
        name = "glucose" if group.key == "gap:glucose" else "blood pressure"
        days = len({item["date"] for item in details})
        return f"No scheduled {name} reading on {days} of the last {WINDOW_DAYS} days."
    if group.key == "gap:doses-unconfirmed":
        return f"{count} {'dose' if count == 1 else 'doses'} not confirmed in the last {WINDOW_DAYS} days."
    if group.key == "gap:doses-missed":
        return f"{count} {'dose' if count == 1 else 'doses'} reported missed in the last {WINDOW_DAYS} days."
    return next(iter(group.findings.values())).description


def _rule_text(rule: dict) -> str:
    if rule["metric"] == "adherence_missed":
        days = int(rule["window_hours"]) // 24
        return f"{rule['min_occurrences']} or more doses of a medicine reported missed in {days} days"
    context = "fasting " if rule["context"] == "fasting" else ""
    text = f"{context}{_METRICS[rule['metric']]} {_COMPARATORS[rule['comparator']]}"
    return f"{text} {json_number(rule['value'])} {rule['unit']}"


def _evidence_by_event(
    session: Session, events: list[CareEvent]
) -> dict[uuid.UUID, list[FactEvidence]]:
    rows = session.scalars(
        select(FactEvidence)
        .where(FactEvidence.care_event_id.in_([event.id for event in events]))
        .order_by(FactEvidence.source_key.desc())
    ).all()
    grouped: dict[uuid.UUID, list[FactEvidence]] = {}
    for row in rows:
        grouped.setdefault(row.care_event_id, []).append(row)
    return grouped


def _add_spoken_words(session: Session, patient_id: uuid.UUID, items: list[dict]) -> None:
    """Put what the person said on a call next to the dose it is about."""
    said = session.execute(
        select(AdherenceLog, FactEvidence)
        .join(FactEvidence, FactEvidence.adherence_log_id == AdherenceLog.id)
        .where(AdherenceLog.patient_id == patient_id)
        .order_by(AdherenceLog.recorded_at.asc())
    ).all()
    by_dose = {
        (str(log.medication_id), _minute(log.schedule_time)): words for log, words in said
    }
    for item in items:
        for row in item["evidence"]:
            medication_id, slot = (row["details"].get(key) for key in ("medication_id", "schedule_time"))
            if medication_id is None or slot is None:
                continue
            words = by_dose.get((medication_id, _minute(datetime.fromisoformat(slot))))
            if words is not None:
                row["quote"], row["quote_check"] = words.quote, words.quote_check
                row["voice_call_id"] = str(words.voice_call_id) if words.voice_call_id else None


def _item(event: CareEvent, evidence: list[FactEvidence]) -> dict:
    return event.to_dict() | {"evidence": [_public_evidence(row) for row in evidence]}


def _was_reported(details: dict) -> bool:
    return details.get("reported_status") == "missed" or "missed_schedule_times" in details


def _public_evidence(row: FactEvidence) -> dict:
    body = row.to_dict()
    source = row.details.get("source")
    if source is not None:
        body["basis"] = "measured" if source in _MEASURED else "reported"
    elif row.quote_check is not None or _was_reported(row.details):
        body["basis"] = "reported"
    else:
        body["basis"] = "unconfirmed"
    return body
