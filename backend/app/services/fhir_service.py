"""One chart as a FHIR R4 collection Bundle, for a clinic system to import.

Every entry keeps how its fact is known, as a ``meta.tag``. A dose the patient reported
names the patient as the source. A dose nobody confirmed is ``unknown``, never
``not-taken``. Internal care-team items are left out.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdherenceLog,
    Condition,
    Consultation,
    HealthReading,
    Medication,
    Patient,
)
from app.services.patient_service import get_patient
from app.timeutil import json_number, to_iso

HISTORY_DAYS = 90
BASIS_SYSTEM = "urn:care-loop:basis"
_LOINC = "http://loinc.org"
_UCUM = "http://unitsofmeasure.org"
_SNOMED = "http://snomed.info/sct"
_CONDITIONS = {
    "type_2_diabetes": ("44054006", "Type 2 diabetes mellitus"),
    "hypertension": ("38341003", "Hypertension"),
}
_GLUCOSE = {
    "mg/dL": ("2339-0", "Glucose [Mass/volume] in Blood"),
    "mmol/L": ("15074-8", "Glucose [Moles/volume] in Blood"),
}
_SYSTOLIC = ("8480-6", "Systolic blood pressure")
_DIASTOLIC = ("8462-4", "Diastolic blood pressure")
_DOSE_STATUS = {"taken": "completed", "missed": "not-taken", "unknown": "unknown"}
_VISIT_STATUS = {
    "scheduled": "planned",
    "rescheduled": "planned",
    "completed": "finished",
    "cancelled": "cancelled",
}


def chart_bundle(session: Session, patient_id: str, as_of: datetime) -> dict:
    patient = get_patient(session, patient_id)
    since = as_of - timedelta(days=HISTORY_DAYS)

    def rows(model, *where):
        return session.scalars(select(model).where(model.patient_id == patient.id, *where)).all()

    medications = rows(Medication)
    readings = rows(
        HealthReading,
        HealthReading.data_quality != "rejected",
        HealthReading.measured_at > since,
        HealthReading.measured_at <= as_of,
    )
    doses = rows(
        AdherenceLog, AdherenceLog.schedule_time > since, AdherenceLog.schedule_time <= as_of
    )
    subject = _ref(patient.id)
    resources = [
        _patient(patient),
        *(_allergy(patient, name, subject) for name in patient.allergies or []),
        *(_condition(row, subject) for row in rows(Condition)),
        *(_prescription(row, subject) for row in medications),
        *(_dose(row, subject, {item.id: item for item in medications}) for row in doses),
        *_observations(readings, subject),
        *(_visit(row, subject) for row in rows(Consultation)),
    ]
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": to_iso(as_of),
        "entry": [
            {"fullUrl": f"urn:uuid:{resource['id']}", "resource": resource}
            for resource in resources
        ],
    }


def _patient(row: Patient) -> dict:
    return {
        "resourceType": "Patient",
        "id": str(row.id),
        "name": [{"text": row.preferred_name}],
        "birthDate": row.date_of_birth.isoformat(),
        "telecom": [{"system": "phone", "value": row.contact_number}],
        "communication": [
            {
                "language": {
                    "coding": [{"system": "urn:ietf:bcp:47", "code": row.preferred_language}]
                },
                "preferred": True,
            }
        ],
    }


def _allergy(patient: Patient, name: object, subject: dict) -> dict:
    system = "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical"
    return {
        "resourceType": "AllergyIntolerance",
        # The chart stores allergies as names, so the id is made from the name.
        "id": str(uuid.uuid5(patient.id, f"allergy:{name}")),
        "clinicalStatus": {"coding": [{"system": system, "code": "active"}]},
        "code": {"text": str(name)},
        "patient": subject,
    }


def _condition(row: Condition, subject: dict) -> dict:
    code, text = _CONDITIONS[row.condition_type]
    return {
        "resourceType": "Condition",
        "id": str(row.id),
        "clinicalStatus": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                    "code": "active",
                }
            ]
        },
        "code": _concept(_SNOMED, code, text),
        "subject": subject,
        "onsetDateTime": row.diagnosis_date.isoformat(),
        "asserter": {"display": row.treating_clinician},
    }


def _prescription(row: Medication, subject: dict) -> dict:
    return {
        "resourceType": "MedicationRequest",
        "id": str(row.id),
        "status": "active" if row.active else "stopped",
        "intent": "order",
        "medicationCodeableConcept": {"text": row.medication_name},
        "subject": subject,
        "requester": {"display": row.prescribing_clinician},
        "dosageInstruction": [{"text": f"{row.prescribed_dosage}, {row.frequency}"}],
    }


def _dose(row: AdherenceLog, subject: dict, medications: dict[uuid.UUID, Medication]) -> dict:
    reported = row.source != "inferred"
    status = _DOSE_STATUS[row.reported_status] if reported else "unknown"
    body = {
        "resourceType": "MedicationStatement",
        "id": str(row.id),
        "meta": _basis("unconfirmed" if status == "unknown" else "reported"),
        "basedOn": [_ref(row.medication_id)],
        "status": status,
        "medicationCodeableConcept": {"text": medications[row.medication_id].medication_name},
        "subject": subject,
        "effectiveDateTime": to_iso(row.schedule_time),
        "dateAsserted": to_iso(row.recorded_at),
    }
    if reported:
        body["informationSource"] = subject
        if row.reported_reason:
            body["statusReason"] = [{"text": row.reported_reason}]
    return body


def _observations(rows: list[HealthReading], subject: dict) -> list[dict]:
    """Systolic and diastolic rows of one measurement become one blood pressure panel."""
    diastolic = {
        (row.measured_at, row.source): row
        for row in rows
        if row.measurement_type == "diastolic_blood_pressure"
    }
    result = []
    for row in rows:
        kind, unit, value = row.measurement_type, row.unit, row.value
        if kind == "blood_glucose" and unit in _GLUCOSE:
            body = {
                "code": _concept(_LOINC, *_GLUCOSE[unit]),
                "valueQuantity": _quantity(value, unit, unit),
            }
        elif kind == "systolic_blood_pressure":
            other = diastolic.pop((row.measured_at, row.source), None)
            low = other.value if other is not None else row.secondary_value
            parts = [(_SYSTOLIC, value)] + ([(_DIASTOLIC, low)] if low is not None else [])
            body = _pressure(parts)
        elif kind == "pulse":
            body = {
                "code": _concept(_LOINC, "8867-4", "Heart rate"),
                "valueQuantity": _quantity(value, "beats/minute", "/min"),
            }
        else:
            continue
        result.append(_observation(row, subject, body))
    # A diastolic value with no systolic beside it is still a measurement.
    result.extend(
        _observation(row, subject, _pressure([(_DIASTOLIC, row.value)]))
        for row in diastolic.values()
    )
    return result


def _pressure(parts: list) -> dict:
    return {
        "code": _concept(_LOINC, "85354-9", "Blood pressure panel"),
        "component": [
            {"code": _concept(_LOINC, *code), "valueQuantity": _quantity(value, "mmHg", "mm[Hg]")}
            for code, value in parts
        ],
    }


def _observation(row: HealthReading, subject: dict, body: dict) -> dict:
    by_hand = row.source == "manual"
    observation = {
        "resourceType": "Observation",
        "id": str(row.id),
        "meta": _basis("reported" if by_hand else "measured"),
        "status": "final" if row.data_quality == "valid" else "preliminary",
        "subject": subject,
        "effectiveDateTime": to_iso(row.measured_at),
    } | body
    if by_hand:
        observation["performer"] = [subject]
    notes = [
        text
        for text in (
            f"Context: {row.measurement_context.replace('_', ' ')}" if row.measurement_context else "",
            "Synthetic data, not from a real device." if "synthetic" in (row.support or "") else "",
        )
        if text
    ]
    if notes:
        observation["note"] = [{"text": text} for text in notes]
    return observation


def _visit(row: Consultation, subject: dict) -> dict:
    return {
        "resourceType": "Encounter",
        "id": str(row.id),
        "status": _VISIT_STATUS[row.status],
        "class": {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
            "code": "AMB",
            "display": "ambulatory",
        },
        "type": [{"text": row.consultation_type.replace("_", " ")}],
        "subject": subject,
        "participant": [{"individual": {"display": row.clinician}}],
        "period": {"start": to_iso(row.appointment_date)},
    }


def _ref(row_id: uuid.UUID) -> dict:
    return {"reference": f"urn:uuid:{row_id}"}


def _basis(code: str) -> dict:
    return {"tag": [{"system": BASIS_SYSTEM, "code": code, "display": code.capitalize()}]}


def _concept(system: str, code: str, text: str) -> dict:
    return {"coding": [{"system": system, "code": code, "display": text}], "text": text}


def _quantity(value, unit: str, code: str) -> dict:
    return {"value": json_number(value), "unit": unit, "system": _UCUM, "code": code}
