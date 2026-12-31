"""Consent comes from the documented onboarding answer and gates every later call."""

from datetime import datetime, timedelta, timezone

import pytest

from app.calls.consent import consent_answer, consent_recorded
from app.db import SessionLocal
from app.demo.ravi import PATIENT_ID as RAVI_ID
from app.models import VoiceCall
from tests.helpers import (
    assert_error,
    onboarding_payload,
    placed_calls,
    ravi_agrees_to_calls,
    voice_calls,
)

DEMO = "/api/v1/demo/ravi"
DEMO_CALLS = "/api/v1/demo/calls"
WEBHOOK = "/api/v1/bolna/webhook"
USER_NUMBER = "+15555550123"
START = datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc)
YES = {"Onboarding": {"consented": {"objective": "Yes"}}}
NO = {"Onboarding": {"consented": {"objective": "No"}}}
SKIPPED = {"Onboarding": {"consented": {"objective": "Yes", "status": "skipped"}}}
NOT_DISCUSSED = {"Onboarding": {"consented": {"objective": "Not_Discussed"}}}


@pytest.fixture
def dialed(monkeypatch):
    captured: list[dict] = []

    def fake_start_outbound_call(**kwargs):
        captured.append(kwargs)
        return f"exec-dialed-{len(captured)}"

    monkeypatch.setattr("app.services.outbound_call.start_outbound_call", fake_start_outbound_call)
    return captured


def _start(client, scenario: str):
    return client.post(DEMO_CALLS, json={"scenario": scenario, "to": USER_NUMBER})


@pytest.mark.parametrize("scenario", ["medication", "weekly"])
def test_follow_up_call_without_consent_does_not_dial(client, dialed, scenario):
    error = assert_error(_start(client, scenario), 409, "conflict")
    assert "consent" in error["message"].lower()
    assert dialed == []
    assert voice_calls(client.application) == []


def test_reminder_without_consent_does_not_dial(client, dialed):
    client.get(DEMO)
    response = client.post(f"/api/v1/patients/{RAVI_ID}/bolna/remind", json={"to": USER_NUMBER})
    error = assert_error(response, 409, "conflict")
    assert "consent" in error["message"].lower()
    assert dialed == []


def test_documented_yes_is_recorded_and_opens_follow_up_calls(client, dialed):
    ravi_agrees_to_calls(client)
    profile = client.get(DEMO).get_json()["profile"]
    assert profile["consent_recorded"] is True
    assert profile["onboarding_status"] == "onboarded"
    assert _start(client, "weekly").status_code == 201
    assert _start(client, "medication").status_code == 201
    assert len(dialed) == len(placed_calls(client.application)) == 2
    # Onboarding has nothing left to ask.
    error = assert_error(_start(client, "onboarding"), 409, "conflict")
    assert "already recorded" in error["message"]


def test_a_later_no_withdraws_consent(client, app, dialed):
    ravi_agrees_to_calls(client)
    client.post(WEBHOOK, json=onboarding_payload(RAVI_ID, "No", "exec-withdrawn"))
    with app.app_context():
        session = SessionLocal()
        try:
            row = session.query(VoiceCall).filter_by(bolna_call_id="exec-withdrawn").one()
            row.created_at = row.created_at + timedelta(minutes=1)
            session.commit()
        finally:
            session.close()
    assert client.get(DEMO).get_json()["profile"]["consent_recorded"] is False
    assert_error(_start(client, "weekly"), 409, "conflict")
    assert dialed == []


def test_a_declined_onboarding_call_does_not_open_calls(client, dialed):
    client.get(DEMO)
    client.post(WEBHOOK, json=onboarding_payload(RAVI_ID, "No"))
    assert_error(_start(client, "medication"), 409, "conflict")
    assert dialed == []


@pytest.mark.parametrize(
    ("status", "data", "expected"),
    [
        ("completed", YES, True),
        ("completed", {"consented": "Yes"}, True),
        ("completed", {"consent_recorded": True}, True),
        ("completed", NO, False),
        ("completed", {**NO, "consent_recorded": True}, False),
        # An unfinished call cannot grant consent, but it can refuse it.
        ("in-progress", YES, None),
        ("call-disconnected", NO, False),
        ("completed", SKIPPED, None),
        ("completed", NOT_DISCUSSED, None),
        ("completed", {"consented": "Maybe"}, None),
        ("completed", {"consent_recorded": "Yes"}, None),
        ("completed", {"consent_recorded": False}, None),
        ("completed", {}, None),
        ("completed", None, None),
    ],
)
def test_consent_answer(status, data, expected):
    assert consent_answer(status, data) is expected


def test_the_newest_answer_decides_in_any_order():
    yes = (START, "completed", YES)
    no = (START + timedelta(days=1), "completed", NO)
    silent = (START + timedelta(days=2), "completed", {"medication_status": "taken"})
    yes_again = (START + timedelta(days=3), "completed", YES)
    assert consent_recorded([]) is False
    assert consent_recorded([silent, yes]) is True
    assert consent_recorded([no, silent, yes]) is False
    assert consent_recorded([yes_again, no, yes]) is True
    assert consent_recorded([yes, (START, "completed", NO)]) is False
