"""Passcode sign-in for a hosted demo. Off unless DEMO_PASSCODE is set.

A visitor who enters the passcode gets a signed, HttpOnly cookie. It reaches only
``DEMO_ENDPOINTS``: the fictional charts, never a call, a phone number, or an upload.
The cookie holds an expiry time and a signature, so there is nothing to store.
Changing the passcode or the operator key ends every session.

This is one shared passcode, not a sign-in per person. It does not make the app
fit for a real patient's data.
"""

import hashlib
import hmac
import time

from flask import Blueprint, Response, current_app, jsonify, request

from app.errors import UnauthorizedError
from app.validation import read_json_object

COOKIE = "care_loop_demo"
SESSION_SECONDS = 12 * 60 * 60

# New routes stay closed to visitors until they are added here.
DEMO_ENDPOINTS = frozenset(
    {
        "patients.get_patient",
        "patients.get_history",
        "patients.get_family_update",
        "patients.put_family_permission",
        "patients.get_phone_links",
        "knowledge.get_knowledge",
        "knowledge.refresh_knowledge",
        "medications.get_medications",
        "medications.post_adherence",
        "consultations.upcoming",
        "care_events.get_care_events",
        "care_team.get_work_list",
        "care_team.post_review",
        "care_team.post_event_status",
        "care_team.get_watch_rules",
        "care_team.put_watch_rules",
        "care_team.get_call_plans",
        "care_team.put_call_plan",
        "care_team.get_glucose_summary",
        "care_team.get_fhir_bundle",
        "ingest_nightscout.get_ingest_status",
        "ingest_nightscout.post_nightscout_mock",
        "glucose_forecast.get_glucose_forecast",
        "glucose_forecast.get_glucose_representation",
        "demo_ravi.get_ravi",
        "demo_ravi.reset_ravi_route",
        "demo_ravi.get_demo_call",
    }
)

bp = Blueprint("demo_access", __name__)
SIGN_IN_ENDPOINTS = frozenset({"demo_access.get_access", "demo_access.sign_in"})


@bp.get("/api/v1/demo-access")
def get_access():
    return jsonify({"signed_in": has_demo_session()})


@bp.post("/api/v1/demo-access")
def sign_in() -> Response:
    given = read_json_object().get("passcode")
    given = given.strip() if isinstance(given, str) else ""
    if not _equal(given, current_app.config["DEMO_PASSCODE"]):
        current_app.logger.warning("demo_sign_in_refused remote=%s", request.remote_addr or "unknown")
        raise UnauthorizedError("That passcode is not right")
    expires = str(int(time.time()) + SESSION_SECONDS)
    response = jsonify({"signed_in": True})
    response.set_cookie(
        COOKIE,
        f"{expires}.{_signature(expires)}",
        max_age=SESSION_SECONDS,
        # The website sends some of its own files only to a signed-in visitor.
        path="/",
        secure=True,
        httponly=True,
        samesite="Strict",
    )
    return response


def has_demo_session() -> bool:
    """True when this request carries a cookie this app signed and that has not expired."""
    if not current_app.config.get("DEMO_PASSCODE"):
        return False
    expires, _, signature = request.cookies.get(COOKIE, "").partition(".")
    if not (expires.isascii() and expires.isdigit() and len(expires) <= 12):
        return False
    return _equal(signature, _signature(expires)) and int(expires) > time.time()


def _signature(expires: str) -> str:
    config = current_app.config
    message = f"demo-session\n{expires}\n{config['DEMO_PASSCODE']}"
    return hmac.new(
        config["CARE_LOOP_API_KEY"].encode(), message.encode(), hashlib.sha256
    ).hexdigest()


def _equal(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode("utf-8", "replace"), expected.encode("utf-8"))
