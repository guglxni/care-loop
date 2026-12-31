"""Access control, request limits, and response headers for every API route.

Every route is denied unless the caller presents a key:

* ``CARE_LOOP_API_KEY`` is the operator key. It reaches every route.
* ``CARE_LOOP_AGENT_KEY`` is for the voice agent's tools. It reaches only
  ``AGENT_ENDPOINTS``, so a leaked agent key cannot place calls, edit the
  profile, link phones, or reset the demo.
* The Bolna webhook is an exception. It checks ``BOLNA_WEBHOOK_SECRET``.
* A hosted demo can also set ``DEMO_PASSCODE``. See ``app/demo_access.py``.

When a key is not configured, only a direct request from this machine is
accepted. A tunnel or reverse proxy also connects from loopback, so its
forwarding headers and public Host are checked as well. Production refuses to
start without its keys.
"""

import hmac
import ipaddress
from urllib.parse import urlsplit

from flask import Flask, current_app, request

from app.demo_access import DEMO_ENDPOINTS, SIGN_IN_ENDPOINTS, has_demo_session
from app.errors import ForbiddenError, UnauthorizedError

MIN_KEY_LENGTH = 32
DEFAULT_BODY_LIMIT = 1_000_000
DOCUMENT_BODY_LIMIT = 8_000_000

WEBHOOK_ENDPOINT = "bolna.webhook"
DOCUMENT_ENDPOINT = "document_routes.post_extract"
AGENT_ENDPOINTS = frozenset(
    {
        "bolna.bolna_context",
        "patients.get_history",
        "readings.post_glucose",
        "readings.post_blood_pressure",
        "medications.get_medications",
        "medications.post_adherence",
        "consultations.upcoming",
        "care_events.get_care_events",
        "care_events.post_care_event",
    }
)

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_FORWARDING_HEADERS = (
    "Forwarded",
    "X-Forwarded-For",
    "X-Forwarded-Host",
    "X-Real-Ip",
    "Cf-Connecting-Ip",
    "Cf-Ray",
)


def register_security(app: Flask) -> None:
    app.config.setdefault("MAX_CONTENT_LENGTH", DEFAULT_BODY_LIMIT)
    if app.config["MAX_CONTENT_LENGTH"] is None:
        app.config["MAX_CONTENT_LENGTH"] = DEFAULT_BODY_LIMIT

    @app.before_request
    def guard_request() -> None:
        # The webhook route verifies its own secret.
        if request.endpoint != WEBHOOK_ENDPOINT and request.endpoint not in SIGN_IN_ENDPOINTS:
            _authorize()
        _reject_cross_site_write()
        if request.endpoint == DOCUMENT_ENDPOINT:
            request.max_content_length = DOCUMENT_BODY_LIMIT

    @app.after_request
    def add_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        # Every response can hold chart data, so no cache may keep one.
        response.headers["Cache-Control"] = "no-store"
        return response


def secrets_match(provided: str, expected: str) -> bool:
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def is_direct_local_request() -> bool:
    """True only for a client on this machine that did not arrive through a proxy."""
    if any(name in request.headers for name in _FORWARDING_HEADERS):
        return False
    return _is_loopback(request.remote_addr) and _is_loopback(_host_name(request.host))


def log_denied(reason: str) -> None:
    """Record a refused request. The key, query string, and body are not logged."""
    current_app.logger.warning(
        "access_denied reason=%s method=%s endpoint=%s remote=%s",
        reason,
        request.method,
        request.endpoint or "unmatched",
        request.remote_addr or "unknown",
    )


def _authorize() -> None:
    api_key = current_app.config.get("CARE_LOOP_API_KEY")
    agent_key = current_app.config.get("CARE_LOOP_AGENT_KEY")
    provided = _provided_key()
    if provided:
        if api_key and secrets_match(provided, api_key):
            return
        if agent_key and secrets_match(provided, agent_key):
            if request.endpoint in AGENT_ENDPOINTS:
                return
            log_denied("agent_scope")
            raise ForbiddenError("This key cannot use this route")
        log_denied("bad_key")
        raise UnauthorizedError("API key does not match")
    if has_demo_session():
        if request.endpoint in DEMO_ENDPOINTS:
            return
        log_denied("demo_scope")
        raise ForbiddenError("This is turned off in the shared demo")
    if (
        not api_key
        and current_app.config.get("FLASK_ENV") != "production"
        and is_direct_local_request()
    ):
        return
    log_denied("missing_key")
    raise UnauthorizedError("An API key is required")


def _provided_key() -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer":
        return token.strip()
    return ""


def _reject_cross_site_write() -> None:
    """The dev proxy adds the key for the browser, so another site must not be able to use it."""
    if request.method in _SAFE_METHODS:
        return
    if request.headers.get("Sec-Fetch-Site", "none") not in {"same-origin", "none"}:
        log_denied("cross_site")
        raise ForbiddenError("Cross-site requests are not accepted")


def _host_name(host: str) -> str | None:
    try:
        return urlsplit(f"//{host}").hostname
    except ValueError:
        return None


def _is_loopback(name: str | None) -> bool:
    if not name:
        return False
    if name == "localhost":
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False
