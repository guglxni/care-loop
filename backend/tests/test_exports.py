"""Glucose summary and the FHIR bundle."""

from datetime import datetime, timedelta, timezone

import pytest

from app.db import session_scope
from app.demo.ravi import PATIENT_ID as RAVI
from app.models import AdherenceLog, HealthReading
from app.services.seed_service import METFORMIN_ID, PATIENT_ID

NOW = datetime(2026, 11, 15, 16, 0, tzinfo=timezone.utc)
AS_OF = {"as_of": NOW.isoformat()}


def _add(app, values, *, source="cgm", unit="mg/dL", minutes=15, **extra):
    with app.app_context(), session_scope() as session:
        for index, value in enumerate(values):
            session.add(
                HealthReading(
                    patient_id=PATIENT_ID,
                    measurement_type="blood_glucose",
                    value=value,
                    unit=unit,
                    measured_at=NOW - timedelta(minutes=minutes * index),
                    source=source,
                    **extra,
                )
            )
        session.commit()


@pytest.fixture
def summary(client, app):
    with app.app_context(), session_scope() as session:
        session.query(HealthReading).filter_by(patient_id=PATIENT_ID).delete()
        session.commit()
    return lambda: client.get(
        f"/api/v1/patients/{PATIENT_ID}/glucose-summary", query_string=AS_OF
    ).get_json()


def test_time_in_range_uses_the_consensus_edges(app, summary):
    _add(app, [53, 54, 69, 70, 180, 181, 250, 251, 100, 100] * 134)
    sensor = summary()["sensor"]
    assert sensor["ranges"] == {
        "very_low": 10.0,
        "low": 20.0,
        "in_range": 40.0,
        "high": 20.0,
        "very_high": 10.0,
    }


def test_no_range_or_a1c_without_enough_sensor_time(app, summary):
    _add(app, [150] * 200)
    sensor = summary()["sensor"]
    assert sensor["enough_data"] is False
    assert sensor["estimated_a1c_percent"] is None
    assert sensor["ranges"] is None


def test_estimated_a1c_with_a_full_period(app, summary):
    _add(app, [154] * (14 * 96))
    sensor = summary()["sensor"]
    assert sensor["coverage_percent"] == 100
    assert sensor["estimated_a1c_percent"] == 7.0


def test_many_readings_in_one_hour_are_not_full_coverage(app, summary):
    _add(app, [100] * 60, minutes=1)
    assert summary()["sensor"]["coverage_percent"] <= 1


def test_finger_sticks_are_counted_apart(app, summary):
    _add(app, [100, 100])
    _add(app, [3.0, 12.0], source="glucometer", unit="mmol/L")
    body = summary()
    assert body["sensor"]["count"] == 2 and body["sensor"]["mean_mg_dl"] == 100
    assert body["meter"]["count"] == 2
    assert (body["meter"]["below_70"], body["meter"]["above_180"]) == (1, 1)


def test_no_readings_is_null_not_zero(summary):
    body = summary()
    assert body["sensor"] is None and body["meter"] is None


def _bundle(client, patient_id=PATIENT_ID):
    response = client.get(f"/api/v1/patients/{patient_id}/fhir", query_string=AS_OF)
    assert response.status_code == 200
    assert response.mimetype == "application/fhir+json"
    return [entry["resource"] for entry in response.get_json()["entry"]]


def test_the_bundle_links_every_entry_to_the_patient(client):
    client.get("/api/v1/demo/ravi")
    for patient_id in (PATIENT_ID, RAVI):
        resources = _bundle(client, patient_id)
        assert resources[0]["resourceType"] == "Patient"
        for resource in resources[1:]:
            owner = resource.get("subject") or resource.get("patient")
            assert owner == {"reference": f"urn:uuid:{patient_id}"}
        ids = [resource["id"] for resource in resources]
        assert len(ids) == len(set(ids))


def test_allergies_are_in_the_bundle(client):
    found = [row for row in _bundle(client) if row["resourceType"] == "AllergyIntolerance"]
    assert [row["code"]["text"] for row in found] == ["Penicillin"]


def test_doses_keep_who_said_so(client, app):
    with app.app_context(), session_scope() as session:
        session.query(AdherenceLog).filter_by(patient_id=PATIENT_ID).delete()
        for hours, status, source, reason in (
            (1, "missed", "app", "Travelling"),
            (2, "unknown", "call_self_report", None),
            (3, "missed", "inferred", None),
        ):
            session.add(
                AdherenceLog(
                    patient_id=PATIENT_ID,
                    medication_id=METFORMIN_ID,
                    schedule_time=NOW - timedelta(hours=hours),
                    reported_status=status,
                    reported_reason=reason,
                    source=source,
                )
            )
        session.commit()
    doses = [row for row in _bundle(client) if row["resourceType"] == "MedicationStatement"]
    doses.sort(key=lambda row: row["effectiveDateTime"], reverse=True)
    assert [row["status"] for row in doses] == ["not-taken", "unknown", "unknown"]
    assert doses[0]["statusReason"] == [{"text": "Travelling"}]
    assert "informationSource" in doses[0] and "informationSource" not in doses[2]
    assert [row["meta"]["tag"][0]["code"] for row in doses] == [
        "reported",
        "unconfirmed",
        "unconfirmed",
    ]


def test_one_blood_pressure_is_one_observation(client):
    client.post(
        f"/api/v1/patients/{PATIENT_ID}/readings/blood-pressure",
        json={
            "systolic": 142,
            "diastolic": 88,
            "unit": "mmHg",
            "measured_at": (NOW - timedelta(minutes=5)).isoformat(),
            "source": "manual",
        },
    )
    panels = [
        row
        for row in _bundle(client)
        if row["resourceType"] == "Observation"
        and "component" in row
        and row["component"][0]["valueQuantity"]["value"] == 142
    ]
    assert len(panels) == 1
    assert [part["valueQuantity"]["value"] for part in panels[0]["component"]] == [142, 88]
    assert panels[0]["meta"]["tag"][0]["code"] == "reported"
