"""The care rules run over the chart and leave one item per problem."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.db import SessionLocal
from app.models import CareEvent, CarePlan
from app.services.seed_service import METFORMIN_ID, PATIENT_ID
from tests.helpers import assert_error, count_rows

BASE = f"/api/v1/patients/{PATIENT_ID}"
DEMO_EVENING = "2026-11-15T21:30:00+05:30"


def _iso(minutes_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def _enable(client, *rule_ids):
    body = {"rule_ids": list(rule_ids), "approved_by": "Dr. Anika Shah"}
    response = client.put(f"{BASE}/watch-rules", json=body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def _approve_drafts(monkeypatch):
    """Stand in for the clinician review that the draft rules still need."""
    from intelligence.rules import load_catalog

    catalog = load_catalog()
    for rule in catalog["rules"]:
        rule["approved"] = True
    monkeypatch.setattr("app.services.review_service.load_catalog", lambda: catalog)


def _glucose(client, value, minutes_ago, unit="mg/dL", context="fasting"):
    response = client.post(
        f"{BASE}/readings/glucose",
        json={
            "value": value,
            "unit": unit,
            "measurement_context": context,
            "measured_at": _iso(minutes_ago),
            "source": "glucometer",
        },
    )
    assert response.status_code == 201


def _pressure(client, systolic, diastolic, minutes_ago=5):
    response = client.post(
        f"{BASE}/readings/blood-pressure",
        json={
            "systolic": systolic,
            "diastolic": diastolic,
            "unit": "mmHg",
            "measured_at": _iso(minutes_ago),
            "source": "home_monitor",
        },
    )
    assert response.status_code == 201


def _items(client):
    return client.get(f"{BASE}/work-list").get_json()["items"]


def _rule_items(client):
    return [item for item in _items(client) if item["evidence"] and item["evidence"][0]["rule_id"]]


def _close(client, item, status="resolved"):
    return client.post(f"{BASE}/care-events/{item['id']}/status", json={"status": status})


def test_no_rule_runs_until_a_clinician_turns_it_on(client):
    _glucose(client, 240, 5)
    assert _items(client) == []


def test_a_high_reading_opens_one_item_with_its_evidence(client):
    _enable(client, "glucose-fasting-review")
    _glucose(client, 240, 30)
    _glucose(client, 200, 10)
    [item] = _items(client)
    assert item["priority"] == "high"
    assert item["event_description"] == (
        "2 readings matched: fasting glucose at or above 180 mg/dL. Latest 200 mg/dL."
    )
    assert [row["details"]["value"] for row in item["evidence"]] == [200, 240]
    assert {row["basis"] for row in item["evidence"]} == {"measured"}


def test_a_reading_after_acknowledgement_opens_a_new_item(client):
    _enable(client, "glucose-fasting-review")
    _glucose(client, 240, 30)
    [first] = _items(client)
    assert _close(client, first, "acknowledged").status_code == 200
    _glucose(client, 250, 5)
    assert sorted(item["status"] for item in _items(client)) == ["acknowledged", "open"]


def test_a_resolved_finding_does_not_come_back(client):
    _enable(client, "glucose-fasting-review")
    _glucose(client, 240, 30)
    [item] = _items(client)
    body = _close(client, item).get_json()
    assert body["status"] == "resolved" and body["resolved_at"]
    client.post(f"{BASE}/review")
    assert _rule_items(client) == []
    _glucose(client, 110, 5)
    assert _rule_items(client) == []


@pytest.mark.parametrize(
    ("value", "unit", "rule"),
    [
        (48, "mg/dL", "glucose-very-low-review"),
        (62, "mg/dL", "glucose-low-review"),
        (2.7, "mmol/L", "glucose-very-low-review"),
    ],
)
def test_low_glucose_is_caught_once_the_draft_rules_are_reviewed(client, monkeypatch, value, unit, rule):
    _approve_drafts(monkeypatch)
    _enable(client, "glucose-low-review", "glucose-very-low-review")
    _glucose(client, value, 5, unit=unit)
    [item] = _items(client)
    assert item["evidence"][0]["rule_id"] == rule


def test_very_high_pressure_is_told_apart_from_high(client, monkeypatch):
    _approve_drafts(monkeypatch)
    _enable(
        client, "bp-systolic-review", "bp-systolic-very-high-review", "bp-diastolic-review"
    )
    _pressure(client, 205, 95)
    [item] = _items(client)
    assert item["evidence"][0]["rule_id"] == "bp-systolic-very-high-review"
    _pressure(client, 150, 125, minutes_ago=2)
    assert {item["evidence"][0]["rule_id"] for item in _items(client)} == {
        "bp-systolic-very-high-review",
        "bp-diastolic-review",
    }


def test_the_new_safety_rules_stay_off_until_a_clinician_reviews_them(client):
    rules = {rule["id"]: rule for rule in client.get(f"{BASE}/watch-rules").get_json()["rules"]}
    drafts = {
        "glucose-low-review",
        "glucose-very-low-review",
        "bp-diastolic-review",
        "bp-systolic-very-high-review",
        "bp-diastolic-very-high-review",
    }
    assert drafts <= set(rules)
    assert not any(rules[rule_id]["reviewed"] for rule_id in drafts)
    body = {"rule_ids": ["glucose-low-review"], "approved_by": "Dr. Anika Shah"}
    assert_error(client.put(f"{BASE}/watch-rules", json=body), 400, "validation_error")


def test_turning_rules_on_records_who_asked(client):
    body = _enable(client, "bp-systolic-review")
    assert body["approval"]["approved_by"] == "Dr. Anika Shah"
    assert [rule["id"] for rule in body["rules"] if rule["enabled"]] == ["bp-systolic-review"]
    for bad in ({"rule_ids": ["bp-systolic-review"]}, {"rule_ids": "x", "approved_by": "Dr. A"}):
        assert_error(client.put(f"{BASE}/watch-rules", json=bad), 400, "validation_error")


def test_missing_readings_are_one_item_that_closes_itself(client, app):
    url = f"{BASE}/review"
    first = client.post(url, query_string={"as_of": DEMO_EVENING}).get_json()
    texts = [item["event_description"] for item in first["items"]]
    assert sum("glucose reading" in text for text in texts) == 1
    assert sum("blood pressure reading" in text for text in texts) == 1
    before = count_rows(app, CareEvent)
    again = client.post(url, query_string={"as_of": DEMO_EVENING}).get_json()
    assert [item["id"] for item in again["items"]] == [item["id"] for item in first["items"]]
    assert count_rows(app, CareEvent) == before

    with app.app_context():
        session = SessionLocal()
        for plan in session.query(CarePlan).filter_by(patient_id=PATIENT_ID):
            plan.monitoring_schedule = {}
        session.commit()
        session.close()
    after = client.post(url, query_string={"as_of": DEMO_EVENING}).get_json()
    assert not any("reading" in item["event_description"] for item in after["items"])


def test_a_missed_dose_is_reported_and_an_unanswered_one_is_not_called_missed(client):
    client.post(
        f"{BASE}/adherence",
        json={
            "medication_id": str(METFORMIN_ID),
            "schedule_time": "2026-11-15T08:00:00+05:30",
            "reported_status": "missed",
            "source": "app",
        },
    )
    body = client.post(f"{BASE}/review", query_string={"as_of": DEMO_EVENING}).get_json()
    items = {item["event_type"]: item for item in body["items"]}
    assert items["adherence_missed"]["event_description"].startswith("1 dose reported missed")
    assert items["adherence_missed"]["evidence"][0]["basis"] == "reported"
    assert {row["basis"] for row in items["adherence_unconfirmed"]["evidence"]} == {"unconfirmed"}


def test_repeated_missed_doses_open_one_rule_item(client):
    _enable(client, "adherence-repeat-gap")
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    for days_ago in (1, 2, 3):
        day = (today - timedelta(days=days_ago)).isoformat()
        client.post(
            f"{BASE}/adherence",
            json={
                "medication_id": str(METFORMIN_ID),
                "schedule_time": f"{day}T08:00:00+05:30",
                "reported_status": "missed",
                "source": "app",
            },
        )
    [item] = _items(client)
    assert item["event_description"] == "Metformin: 3 doses reported missed in 7 days."


def test_an_item_belongs_to_one_patient(client):
    from app.demo.ravi import PATIENT_ID as RAVI

    client.get("/api/v1/demo/ravi")
    client.post(
        f"{BASE}/care-events",
        json={"event_type": "note", "event_description": "x", "priority": "low"},
    )
    [item] = _items(client)
    url = f"/api/v1/patients/{RAVI}/care-events/{item['id']}/status"
    assert_error(client.post(url, json={"status": "resolved"}), 404, "not_found")
    for bad in (uuid.uuid4(), "nope"):
        response = client.post(f"{BASE}/care-events/{bad}/status", json={"status": "resolved"})
        assert_error(response, 404, "not_found")
    assert_error(_close(client, item, "open"), 400, "validation_error")
    assert _close(client, item).status_code == 200
    assert_error(_close(client, item, "acknowledged"), 409, "conflict")


def test_a_failed_review_does_not_lose_the_reading(client, monkeypatch):
    def fail(*_args, **_kwargs):
        raise ValueError("bad catalog")

    monkeypatch.setattr("app.services.review_service.evaluate", fail)
    _glucose(client, 120, 5)


def test_the_voice_agent_cannot_reach_the_work_list(client, app):
    app.config["CARE_LOOP_API_KEY"] = "o" * 40
    app.config["CARE_LOOP_AGENT_KEY"] = "a" * 40
    headers = {"Authorization": "Bearer " + "a" * 40}
    for method, path in (
        ("get", "work-list"),
        ("post", "review"),
        ("get", "watch-rules"),
        ("put", "watch-rules"),
        ("get", "call-plans"),
        ("put", "call-plans"),
        ("get", "glucose-summary"),
        ("get", "fhir"),
        ("post", f"care-events/{uuid.uuid4()}/status"),
    ):
        response = getattr(client, method)(f"{BASE}/{path}", headers=headers)
        assert_error(response, 403, "forbidden")
