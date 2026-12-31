"""Emergency wording raises a care event to high priority. Other concerns stay medium."""

import pytest
from sqlalchemy import select

from app.calls.red_flags import mentions_emergency
from app.db import SessionLocal
from app.models import CareEvent
from app.services.seed_service import METFORMIN_ID, PATIENT_ID

WEBHOOK = "/api/v1/bolna/webhook"


def _events(client, extracted: dict) -> list[tuple[str, str, str]]:
    response = client.post(
        WEBHOOK,
        json={
            "id": "exec-red-flag",
            "status": "completed",
            "patient_id": str(PATIENT_ID),
            "extracted_data": extracted,
        },
    )
    assert response.status_code == 200
    with client.application.app_context():
        session = SessionLocal()
        try:
            rows = session.scalars(select(CareEvent)).all()
            return sorted((row.event_type, row.priority, row.event_description) for row in rows)
        finally:
            session.close()


@pytest.mark.parametrize(
    "text",
    [
        "Crushing chest pain and cannot breathe since morning",
        "Pain in my chest",
        "My chest feels very tight",
        "I can\u2019t catch my breath",
        "Difficulty in breathing at night",
        "Shortness of breath",
        "Her speech is slurred and one side is weak",
        "He fainted in the bathroom",
        "Vomiting blood",
        "I want to end my life",
        "seene mein bahut dard hai",
        "saans lene mein takleef",
        "सीने में बहुत दर्द हो रहा है",
        "साँस नहीं आ रही",
        "ಎದೆ ನೋವು ಇದೆ",
        "ಉಸಿರಾಡಲು ತುಂಬಾ ಕಷ್ಟ",
    ],
)
def test_emergency_wording_is_recognised(text):
    assert mentions_emergency(text)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "Dizziness in the afternoon",
        "Felt unsteady on the way home",
        "Knee pain when climbing stairs",
        "Forgot because I was out",
        "Swimming breaststroke again",
        "The medicine chest is empty",
        "घुटने में दर्द",
        "ತಲೆ ನೋವು",
    ],
)
def test_other_wording_is_not_raised(text):
    assert not mentions_emergency(text)


def test_emergency_concern_is_saved_as_high(client):
    text = "Crushing chest pain and cannot breathe since morning"
    events = _events(client, {"Weekly check-in": {"concern": {"subjective": text}}})
    assert events == [("patient_concern", "high", text)]


def test_emergency_in_a_missed_dose_reason_creates_a_concern(client):
    text = "I could not get up, I had chest pain"
    events = _events(
        client,
        {
            "Medication adherence": {
                "medication_status": {"objective": "Missed"},
                "missed_reason": {"subjective": text},
            },
            "Weekly check-in": {
                "concern": {"status": "skipped", "status_reason": "parent_mismatch"}
            },
            "medication_id": str(METFORMIN_ID),
        },
    )
    assert events == [("patient_concern", "high", text)]


def test_an_ordinary_concern_does_not_hide_an_emergency_reason(client):
    events = _events(client, {"concern": "Knee pain", "missed_reason": "I fainted"})
    assert events == [
        ("patient_concern", "high", "I fainted"),
        ("patient_concern", "medium", "Knee pain"),
    ]


def test_documented_weekly_answers_create_the_follow_up(client):
    events = _events(
        client,
        {
            "Weekly check-in": {
                "readings_missed": {"objective": "Yes"},
                "concern": {"subjective": "Dizziness in the afternoon"},
                "follow_up": {"objective": "Yes"},
            }
        },
    )
    assert events == [
        ("follow_up_task", "medium", "Follow-up requested from the call."),
        ("patient_concern", "medium", "Dizziness in the afternoon"),
    ]


@pytest.mark.parametrize("answer", ["No", "Not_Discussed", None, False])
def test_no_follow_up_unless_the_answer_is_yes(client, answer):
    assert _events(client, {"Weekly check-in": {"follow_up": {"objective": answer}}}) == []
