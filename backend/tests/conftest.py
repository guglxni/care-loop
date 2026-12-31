"""Pytest fixtures. SQLite memory is for tests only."""

import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["FLASK_ENV"] = "development"
# load_dotenv does not replace a variable that is already set, so a developer's
# backend/.env cannot change these tests.
for _name in (
    "BOLNA_WEBHOOK_SECRET",
    "BOLNA_API_KEY",
    "CARE_LOOP_API_KEY",
    "CARE_LOOP_AGENT_KEY",
    "CARE_LOOP_ENABLE_DEMO",
    "DEMO_PARTICIPANT_PHONE",
    "DEMO_PASSCODE",
    "USER_PHONE_NUMBER",
    "NIGHTSCOUT_URL",
    "OUTBOUND_ALLOWED_PREFIXES",
    "SCHEDULED_CALLS_ENABLED",
    "OUTBOUND_CALLS_PER_HOUR",
    "OUTBOUND_CALLS_PER_NUMBER_PER_HOUR",
):
    os.environ[_name] = ""

import pytest

from app import create_app
from app.db import Base, SessionLocal, get_engine
from app.services.seed_service import seed


@pytest.fixture
def app():
    application = create_app()
    application.config["TESTING"] = True
    application.config["PROPAGATE_EXCEPTIONS"] = False
    with application.app_context():
        Base.metadata.create_all(get_engine())
        session = SessionLocal()
        try:
            seed(session)
        finally:
            session.close()
    yield application
    with application.app_context():
        Base.metadata.drop_all(get_engine())


@pytest.fixture
def client(app):
    return app.test_client()
