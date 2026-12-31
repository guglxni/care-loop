"""The family update shares nothing without permission and never overstates a fact."""

import pytest

from app.db import SessionLocal
from app.models import CareEvent, HealthReading, VoiceCall
from app.services.seed_service import METFORMIN_ID, PATIENT_ID, seed_morning_doses

PATH = f"/api/v1/patients/{PATIENT_ID}"
AS_OF = "2026-11-15T12:00:00+05:30"
EVENING = "2026-11-15T21:30:00+05:30"


@pytest.fixture(autouse=True)
def morning_doses(client):
    session = SessionLocal()
    seed_morning_doses(session)
    session.close()


def update(client, as_of=AS_OF):
    response = client.get(f"{PATH}/family-update", query_string={"as_of": as_of} if as_of else {})
    assert response.status_code == 200
    return response.get_json()


def allow(client, allowed=True):
    return client.put(f"{PATH}/family-permission", json={"allowed": allowed})


def add(row):
    session = SessionLocal()
    session.add(row)
    session.commit()
    session.close()


def fact(body, label):
    return next(item for item in body["facts"] if item["label"] == label)


def report(client, status, source="call_self_report", clock="08:00"):
    response = client.post(
        f"{PATH}/adherence",
        json={
            "medication_id": str(METFORMIN_ID),
            "schedule_time": f"2026-11-15T{clock}:00+05:30",
            "reported_status": status,
            "source": source,
        },
    )
    assert response.status_code == 201


def test_nothing_is_shared_before_permission(client):
    body = update(client)
    assert body["permission"] == {"status": "not_recorded", "recorded_at": None}
    assert body["facts"] == []
    assert body["follow_ups"] == []


def test_permission_can_be_given_and_withdrawn(client):
    assert allow(client).get_json()["permission"]["status"] == "granted"
    assert update(client)["facts"]
    assert allow(client, False).get_json()["permission"]["status"] == "not_recorded"
    assert update(client)["facts"] == []


def test_changing_the_contact_withdraws_permission(client):
    allow(client)
    client.patch(PATH, json={"emergency_contact": {"name": "Someone Else", "relation": "Friend"}})
    assert update(client)["permission"]["status"] == "not_recorded"


def test_permission_cannot_be_set_through_the_profile(client):
    contact = {"name": "Arjun Iyer", "update_permission": {"recorded_at": "2026-11-01T00:00:00Z"}}
    assert client.patch(PATH, json={"emergency_contact": contact}).status_code == 400


def test_permission_needs_a_named_contact(client):
    client.patch(PATH, json={"emergency_contact": {}})
    assert allow(client).status_code == 409


@pytest.mark.parametrize("payload", [{}, {"allowed": "yes"}, {"allowed": 1}, {"allowed": True, "extra": 1}])
def test_permission_payload_is_checked(client, payload):
    assert client.put(f"{PATH}/family-permission", json=payload).status_code == 400


def dose_states(body):
    return [(item["value"], item["basis"]) for item in body["facts"] if item["kind"] == "dose"]


def test_a_dose_nobody_reported_becomes_unconfirmed(client):
    allow(client)
    morning = [("taken", "reported"), ("taken", "reported")]
    assert dose_states(update(client)) == [*morning, ("due", "scheduled")]
    evening = update(client, EVENING)
    assert dose_states(evening) == [*morning, ("not confirmed", "unconfirmed")]
    assert [item["text"] for item in evening["follow_ups"]] == ["Metformin 500 mg is not confirmed."]


def test_a_dose_said_on_a_call_is_reported_not_measured(client):
    allow(client)
    report(client, "taken")
    assert (fact(update(client), "Metformin 500 mg")["value"], fact(update(client), "Metformin 500 mg")["basis"]) == (
        "taken",
        "reported",
    )
    report(client, "missed")
    assert "Metformin 500 mg was reported missed." in [item["text"] for item in update(client)["follow_ups"]]


def test_an_inferred_dose_does_not_count(client):
    allow(client)
    report(client, "taken", source="inferred", clock="20:00")
    assert dose_states(update(client, EVENING))[-1] == ("not confirmed", "unconfirmed")


def test_an_inferred_dose_does_not_hide_a_report(client):
    allow(client)
    report(client, "missed", source="inferred")
    assert dose_states(update(client))[0] == ("taken", "reported")


def test_reading_basis_follows_its_source(client):
    allow(client)
    body = update(client)
    assert fact(body, "Glucose")["value"] == "125 mg/dL"
    assert fact(body, "Glucose")["basis"] == "measured"
    assert fact(body, "Blood pressure")["value"] == "126/80 mmHg"
    # The latest value by 11 November was typed in by hand.
    assert fact(update(client, "2026-11-11T00:00:00+05:30"), "Glucose")["basis"] == "reported"


def test_old_readings_ask_for_follow_up(client):
    allow(client)
    kinds = [item["kind"] for item in update(client, "2026-11-30T12:00:00+05:30")["follow_ups"]]
    assert kinds.count("reading_stale") == 2


def test_rejected_readings_are_left_out(client):
    from datetime import datetime

    allow(client)
    add(
        HealthReading(
            patient_id=PATIENT_ID,
            measurement_type="blood_glucose",
            value=999,
            unit="mg/dL",
            measured_at=datetime.fromisoformat("2026-11-15T11:00:00+05:30"),
            source="cgm",
            data_quality="rejected",
        )
    )
    assert fact(update(client), "Glucose")["value"] == "125 mg/dL"


def test_free_text_stays_with_the_care_team(client):
    allow(client)
    add(
        VoiceCall(
            patient_id=PATIENT_ID,
            bolna_call_id="call-1",
            call_type="outbound",
            language="en",
            call_status="no-answer",
            summary="private call note",
        )
    )
    add(
        CareEvent(
            patient_id=PATIENT_ID,
            event_type="clinical_escalation",
            event_description="private care note",
            priority="high",
        )
    )
    response = client.get(f"{PATH}/family-update")
    assert "private" not in response.get_data(as_text=True)
    kinds = {item["kind"] for item in response.get_json()["follow_ups"]}
    assert {"call_missed", "care_team"} <= kinds


@pytest.mark.parametrize("as_of", ["yesterday", "2026-11-15T12:00:00", "0001-01-01T00:00:00Z", "9999-12-31T23:59:59Z"])
def test_as_of_is_checked(client, as_of):
    assert client.get(f"{PATH}/family-update", query_string={"as_of": as_of}).status_code == 400


def test_the_agent_key_cannot_read_or_change_it(client, app):
    app.config["CARE_LOOP_API_KEY"] = "operator-key-for-tests-0123456789abcdef"
    app.config["CARE_LOOP_AGENT_KEY"] = "agent-key-for-tests-0123456789abcdefgh"
    headers = {"Authorization": "Bearer agent-key-for-tests-0123456789abcdefgh"}
    assert client.get(f"{PATH}/family-update", headers=headers).status_code == 403
    assert client.put(f"{PATH}/family-permission", json={"allowed": True}, headers=headers).status_code == 403
