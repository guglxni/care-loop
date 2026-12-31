"""Small assertions shared by the API tests."""


def assert_error(response, status: int, code: str) -> dict:
    assert response.status_code == status
    body = response.get_json()
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["details"], list)
    return error


def count_rows(app, model) -> int:
    from sqlalchemy import func, select

    from app.db import SessionLocal

    with app.app_context():
        session = SessionLocal()
        try:
            value = session.scalar(select(func.count()).select_from(model))
            return int(value or 0)
        finally:
            session.close()


def voice_calls(app) -> list[dict]:
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import VoiceCall

    with app.app_context():
        session = SessionLocal()
        try:
            rows = session.scalars(select(VoiceCall).order_by(VoiceCall.created_at.asc())).all()
            return [row.to_dict() for row in rows]
        finally:
            session.close()


CONSENT_CALL_ID = "exec-onboarding-consent"


def onboarding_payload(patient_id, consented: str, call_id: str = CONSENT_CALL_ID) -> dict:
    """A finished onboarding call, with the dispositions in docs/call-extractions.md."""
    return {
        "id": call_id,
        "status": "completed",
        "patient_id": str(patient_id),
        "extracted_data": {
            "Onboarding": {
                "consented": {"objective": consented, "subjective": None},
                "preferred_language": {"objective": "Hindi", "subjective": None},
            },
            "Weekly check-in": {
                "concern": {"status": "skipped", "status_reason": "parent_mismatch"},
            },
        },
    }


def ravi_agrees_to_calls(client) -> None:
    from app.demo.ravi import PATIENT_ID

    assert client.get("/api/v1/demo/ravi").status_code == 200
    response = client.post("/api/v1/bolna/webhook", json=onboarding_payload(PATIENT_ID, "Yes"))
    assert response.status_code == 200


def placed_calls(app) -> list[dict]:
    """Calls other than the onboarding call that recorded consent."""
    return [row for row in voice_calls(app) if row["bolna_call_id"] != CONSENT_CALL_ID]
