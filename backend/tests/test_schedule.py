"""Planned calls: consent, calling hours, retries, and no answer. Nothing here dials."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.db import session_scope
from app.demo.ravi import PATIENT_ID as RAVI
from app.models import CallPlan, CareEvent, FactEvidence, Patient, ScheduledCall
from app.services.bolna_outbound import BolnaError
from app.services.schedule_service import WEEKDAYS, run_due_calls
from tests.helpers import assert_error, onboarding_payload, ravi_agrees_to_calls

IST = ZoneInfo("Asia/Kolkata")
URL = f"/api/v1/patients/{RAVI}/call-plans"
WEBHOOK = "/api/v1/bolna/webhook"
NUMBER = "+15555550123"
MONDAY = datetime(2026, 11, 16, 20, 31, tzinfo=IST)


@pytest.fixture
def dialed(monkeypatch):
    calls: list[dict] = []

    def fake(**kwargs):
        calls.append(kwargs)
        return f"exec-{len(calls)}"

    monkeypatch.setattr("app.services.outbound_call.start_outbound_call", fake)
    return calls


@pytest.fixture
def planned(client, app):
    """Ravi agreed to calls, has a number that may be dialed, and a daily medicine call."""
    ravi_agrees_to_calls(client)
    with app.app_context(), session_scope() as session:
        session.get(Patient, RAVI).contact_number = NUMBER
        session.commit()
    assert _plan(client).status_code == 200


def _plan(client, **changes):
    body = {
        "call_type": "medication_adherence",
        "local_time": "20:30",
        "weekdays": list(WEEKDAYS),
        "active": True,
    }
    return client.put(URL, json=body | changes)


def _run(app, now):
    with app.app_context(), session_scope() as session:
        return run_due_calls(session, now)


def _calls(app):
    with app.app_context(), session_scope() as session:
        rows = session.scalars(select(ScheduledCall).order_by(ScheduledCall.due_at)).all()
        return [(row.status, row.attempts, row.note) for row in rows]


def _finish(client, number, status, **extra):
    body = {"id": f"exec-{number}", "status": status, "patient_id": str(RAVI)} | extra
    assert client.post(WEBHOOK, json=body).status_code == 200


def test_a_plan_needs_consent_first(client):
    client.get("/api/v1/demo/ravi")
    assert_error(_plan(client), 409, "conflict")
    assert _plan(client, active=False).status_code == 200


@pytest.mark.parametrize(
    "bad",
    [
        {"local_time": "21:00"},
        {"local_time": "08:30"},
        {"local_time": "10:00"},
        {"local_time": "8pm"},
        {"weekdays": []},
        {"weekdays": ["funday"]},
        {"active": "yes"},
        {"call_type": "onboarding"},
        {"phone": NUMBER},
    ],
)
def test_a_plan_that_could_ring_at_a_bad_time_is_refused(client, bad):
    ravi_agrees_to_calls(client)
    assert_error(_plan(client, **bad), 400, "validation_error")


def test_a_due_call_is_placed_once(client, app, planned, dialed):
    assert _run(app, MONDAY - timedelta(minutes=5)) == {"placed": 0, "skipped": 0, "waiting": 0}
    assert _run(app, MONDAY)["placed"] == 1
    _run(app, MONDAY + timedelta(minutes=5))
    assert [call["recipient_phone_number"] for call in dialed] == [NUMBER]
    assert dialed[0]["user_data"]["preferred_language"] == "hi"
    _finish(client, 1, "completed", extracted_data={"medication_status": "Taken"})
    _run(app, MONDAY + timedelta(minutes=10))
    assert _calls(app) == [("answered", 1, None)]
    assert len(dialed) == 1


def test_an_answered_dose_is_not_asked_about_again_but_tomorrow_is(client, app, planned, dialed):
    now = datetime.now(IST)
    # The call context reads the real clock, so answer today's dose for today.
    client.post(
        WEBHOOK,
        json={
            "id": "manual",
            "status": "completed",
            "patient_id": str(RAVI),
            "extracted_data": {
                "medication_status": "Taken",
                "schedule_time": now.replace(hour=20, minute=0, second=0, microsecond=0).isoformat(),
            },
        },
    )
    _run(app, now.replace(hour=20, minute=31))
    [(status, _attempts, note)] = _calls(app)
    assert status == "skipped" and "no unconfirmed evening medication" in note
    assert dialed == []


def test_no_answer_is_retried_then_handed_to_a_person(client, app, dialed):
    ravi_agrees_to_calls(client)
    with app.app_context(), session_scope() as session:
        session.get(Patient, RAVI).contact_number = NUMBER
        session.commit()
    assert _plan(client, call_type="weekly_checkin", local_time="10:00").status_code == 200
    at = MONDAY.replace(hour=10, minute=0)
    for attempt, wait in ((1, 0), (2, 46), (3, 121)):
        _run(app, at := at + timedelta(minutes=wait))
        assert len(dialed) == attempt
        _finish(client, attempt, "no-answer")
        _run(app, at := at + timedelta(minutes=1))
    assert _calls(app) == [("not_reached", 3, "Not answered (no-answer).")]
    _run(app, at + timedelta(hours=2))
    assert len(dialed) == 3
    items = client.get(f"/api/v1/patients/{RAVI}/work-list").get_json()["items"]
    [item] = [row for row in items if row["event_type"] == "call_not_reached"]
    assert "missed" not in item["event_description"]
    assert item["evidence"][0]["details"]["attempts"] == 3
    assert item["evidence"][0]["basis"] == "unconfirmed"


def test_a_retry_does_not_run_past_calling_hours(client, app, planned, dialed):
    _run(app, MONDAY)
    _finish(client, 1, "busy")
    _run(app, MONDAY + timedelta(minutes=1))
    assert _calls(app) == [("not_reached", 1, "Not answered (busy).")]
    assert len(dialed) == 1


def test_withdrawn_consent_stops_a_planned_call(client, app, planned, dialed):
    client.post(WEBHOOK, json=onboarding_payload(RAVI, "No", "exec-stop"))
    _run(app, MONDAY)
    [(status, _attempts, note)] = _calls(app)
    assert status == "skipped" and "consent" in note
    assert dialed == []


def test_a_late_scheduler_does_not_ring_at_the_wrong_time(client, app, planned, dialed):
    _run(app, MONDAY.replace(hour=23, minute=45))
    [(status, _attempts, _note)] = _calls(app)
    assert status == "skipped"
    assert dialed == []


def test_the_synthetic_chart_number_is_never_dialed(client, app, dialed):
    ravi_agrees_to_calls(client)
    _plan(client)
    _run(app, MONDAY)
    assert _calls(app)[0][0] == "skipped"
    assert dialed == []


def test_a_call_service_failure_is_retried(client, app, planned, monkeypatch):
    def fail(**_kwargs):
        raise BolnaError("down")

    monkeypatch.setattr("app.services.outbound_call.start_outbound_call", fail)
    _plan(client, call_type="weekly_checkin", local_time="09:00")
    _plan(client, active=False)
    _run(app, MONDAY.replace(hour=9, minute=1))
    assert _calls(app) == [("pending", 1, "The phone service did not place the call.")]


def test_a_call_with_no_result_is_never_dialed_again(client, app, planned, dialed):
    _run(app, MONDAY)
    _run(app, MONDAY + timedelta(hours=3))
    assert _calls(app)[0][0] == "not_reached"
    assert len(dialed) == 1


def test_the_command_places_nothing_unless_it_is_turned_on(client, app, planned, dialed, monkeypatch):
    monkeypatch.setattr("app.timeutil.utcnow", lambda: MONDAY)
    runner = app.test_cli_runner()
    output = runner.invoke(args=["run-due-calls"]).output
    assert "due: medication_adherence at 20:30" in output
    assert "SCHEDULED_CALLS_ENABLED=1" in output
    assert _calls(app) == [] and dialed == []
    app.config["SCHEDULED_CALLS_ENABLED"] = True
    assert "Dry run" in runner.invoke(args=["run-due-calls", "--dry-run"]).output
    assert dialed == []
    assert "placed: 1" in runner.invoke(args=["run-due-calls"]).output
    assert len(dialed) == 1


def test_demo_reset_clears_plans_and_items(client, app, planned, dialed):
    _run(app, MONDAY)
    _run(app, MONDAY + timedelta(hours=3))
    assert client.post("/api/v1/demo/ravi/reset").status_code == 200
    with app.app_context(), session_scope() as session:
        for model in (CallPlan, ScheduledCall, FactEvidence):
            assert session.scalars(select(model)).all() == []
        kinds = session.scalars(select(CareEvent.event_type)).all()
        assert "call_not_reached" not in kinds
