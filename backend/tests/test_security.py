"""Access control, request limits, and hostile input. Nothing here dials."""

import json
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from app import create_app
from app.config import load_settings, require_tls
from app.db import session_scope
from app.demo.ravi import PATIENT_ID as RAVI_ID
from app.errors import RateLimitError
from app.http_client import open_without_redirects
from app.ingest.documents import extract_fields
from app.ingest.nightscout import NightscoutUnavailable, prepare_entry, site_base
from app.models import CallAttempt, CareEvent
from app.security import AGENT_ENDPOINTS, WEBHOOK_ENDPOINT
from app.services.call_guard import claim_call
from app.services.seed_service import PATIENT_ID
from tests.helpers import assert_error, count_rows, placed_calls, ravi_agrees_to_calls, voice_calls

API_KEY = "operator-key-for-tests-0123456789abcdef"
AGENT_KEY = "agent-key-for-tests-0123456789abcdefghi"
PROFILE = f"/api/v1/patients/{PATIENT_ID}"
WEBHOOK = "/api/v1/bolna/webhook"
TUNNEL = {"Host": "demo.trycloudflare.com", "Cf-Connecting-Ip": "203.0.113.9"}


def bearer(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"}


@pytest.fixture
def keyed(app):
    app.config["CARE_LOOP_API_KEY"] = API_KEY
    app.config["CARE_LOOP_AGENT_KEY"] = AGENT_KEY
    return app


def _url(rule) -> str:
    values = {name: "x" for name in rule.arguments}
    return rule.rule if not values else _fill(rule.rule, values)


def _fill(text: str, values: dict) -> str:
    for name in values:
        text = text.replace(f"<{name}>", "x").replace(f"<path:{name}>", "x")
    return text


def test_every_route_denies_a_missing_or_wrong_key(keyed):
    client = keyed.test_client()
    checked = 0
    for rule in keyed.url_map.iter_rules():
        if rule.endpoint == WEBHOOK_ENDPOINT:
            continue
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            for headers in ({}, bearer("wrong"), bearer("wröng")):
                response = client.open(_url(rule), method=method, headers=headers)
                assert response.status_code == 401, (method, rule.rule)
            checked += 1
    assert checked > 25


def test_operator_key_is_accepted(keyed):
    assert keyed.test_client().get(PROFILE, headers=bearer(API_KEY)).status_code == 200


def test_agent_key_reaches_only_its_tools(keyed):
    client = keyed.test_client()
    endpoints = {rule.endpoint for rule in keyed.url_map.iter_rules()}
    assert AGENT_ENDPOINTS <= endpoints
    for rule in keyed.url_map.iter_rules():
        if rule.endpoint == WEBHOOK_ENDPOINT:
            continue
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            status = client.open(_url(rule), method=method, headers=bearer(AGENT_KEY)).status_code
            assert (status == 403) == (rule.endpoint not in AGENT_ENDPOINTS), rule.rule


@pytest.mark.parametrize(
    "headers",
    [
        TUNNEL,
        {"Cf-Connecting-Ip": "203.0.113.9"},
        {"X-Forwarded-For": "203.0.113.9"},
        {"Host": "attacker.example"},
    ],
)
def test_without_a_key_only_a_direct_local_request_is_accepted(client, headers):
    assert client.get(PROFILE).status_code == 200
    assert_error(client.get(PROFILE, headers=headers), 401, "unauthorized")
    assert_error(client.post(WEBHOOK, json={"id": "x"}, headers=headers), 401, "unauthorized")


def test_without_a_key_another_machine_is_refused(client):
    response = client.get(PROFILE, environ_base={"REMOTE_ADDR": "192.168.1.20"})
    assert_error(response, 401, "unauthorized")


def test_denied_requests_are_logged_without_the_key(keyed, caplog):
    keyed.test_client().get(PROFILE, headers=bearer("leaky-value"))
    assert "access_denied reason=bad_key" in caplog.text
    assert "leaky-value" not in caplog.text


def test_cross_site_writes_are_refused(client):
    path = "/api/v1/demo/ravi/reset"
    for site in ("cross-site", "same-site"):
        assert_error(client.post(path, headers={"Sec-Fetch-Site": site}), 403, "forbidden")
    assert client.post(path, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200


def test_production_requires_its_keys(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(RuntimeError, match="CARE_LOOP_API_KEY"):
        load_settings()
    monkeypatch.setenv("CARE_LOOP_API_KEY", API_KEY)
    with pytest.raises(RuntimeError, match="BOLNA_WEBHOOK_SECRET"):
        load_settings()
    monkeypatch.setenv("BOLNA_WEBHOOK_SECRET", "webhook-secret-for-tests-0123456789")
    production = create_app()
    assert not any(rule.rule.startswith("/api/v1/demo") for rule in production.url_map.iter_rules())


def test_weak_or_shared_keys_are_refused(monkeypatch):
    monkeypatch.setenv("CARE_LOOP_API_KEY", "short")
    with pytest.raises(RuntimeError, match="at least 32"):
        load_settings()
    monkeypatch.setenv("CARE_LOOP_API_KEY", API_KEY)
    monkeypatch.setenv("CARE_LOOP_AGENT_KEY", API_KEY)
    with pytest.raises(RuntimeError, match="must differ"):
        load_settings()


def test_remote_postgres_uses_tls(monkeypatch):
    monkeypatch.delenv("PGSSLMODE", raising=False)
    remote = "postgresql+psycopg://user:p%40ss@db.example.com:5432/app"
    assert require_tls(remote) == remote + "?sslmode=require"
    assert require_tls(remote + "?sslmode=verify-full") == remote + "?sslmode=verify-full"
    local = "postgresql+psycopg://postgres:postgres@127.0.0.1:54322/postgres"
    assert require_tls(local) == local


def test_responses_carry_security_headers(client):
    for path in (PROFILE, "/missing"):
        headers = client.get(path).headers
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Cache-Control"] == "no-store"
        assert "default-src 'none'" in headers["Content-Security-Policy"]


def test_large_bodies_are_refused(client):
    big = json.dumps({"id": "big", "summary": "x" * 1_100_000})
    response = client.post(WEBHOOK, data=big, content_type="application/json")
    assert_error(response, 413, "payload_too_large")
    document = {"document_type": "lab_report", "filename": "a.txt", "file_base64": "QUFB" * 400_000}
    path = f"{PROFILE}/documents/extract"
    # Over the default limit and under the document limit: it fails its own check instead.
    assert_error(client.post(path, json=document), 400, "validation_error")


def test_outbound_calls_are_limited(client, monkeypatch):
    ravi_agrees_to_calls(client)
    monkeypatch.setattr(
        "app.services.outbound_call.start_outbound_call", lambda **_: f"exec-{time.monotonic_ns()}"
    )
    body = {"to": "+15555550123", "scenario": "weekly"}
    statuses = [client.post("/api/v1/demo/calls", json=body).status_code for _ in range(6)]
    assert statuses == [201] * 5 + [429]
    assert len(placed_calls(client.application)) == 5


def test_limit_covers_all_numbers_and_survives_a_restart(app, monkeypatch):
    monkeypatch.setitem(app.config, "OUTBOUND_CALLS_PER_HOUR", 2)
    for number, allowed in (("+15555550001", True), ("+15555550002", True), ("+15555550003", False)):
        # A new session each time: the count is in the database, not in this process.
        with app.app_context(), session_scope() as session:
            if allowed:
                claim_call(session, number)
            else:
                with pytest.raises(RateLimitError):
                    claim_call(session, number)
    assert count_rows(app, CallAttempt) == 2


@pytest.mark.parametrize("number", ["+8821612345678", "+1٥٥٥٥٥٥٠١٢٣"])
def test_unlisted_countries_and_non_ascii_digits_are_not_dialed(client, number):
    for path in ("/api/v1/demo/calls", f"/api/v1/patients/{RAVI_ID}/bolna/remind"):
        assert_error(client.post(path, json={"to": number}), 400, "validation_error")
    assert_error(
        client.post(f"{PROFILE}/phone-links", json={"phone_e164": "+1٥٥٥٥", "label": "x"}),
        400,
        "validation_error",
    )


def test_unexpected_call_error_text_is_not_returned(client, monkeypatch):
    ravi_agrees_to_calls(client)
    def explode(**_kwargs):
        raise ValueError("internal detail")

    monkeypatch.setattr("app.services.outbound_call.start_outbound_call", explode)
    response = client.post("/api/v1/demo/calls", json={"to": "+15555550123", "scenario": "weekly"})
    assert_error(response, 502, "upstream_error")
    assert b"internal detail" not in response.data


def test_completed_webhook_after_progress_updates_is_recorded_once(client, app):
    base = {"id": "call-7", "patient_id": str(PATIENT_ID)}
    before = count_rows(app, CareEvent)
    done = {**base, "status": "completed", "extracted_data": {"concern": "Dizzy since morning"}}
    for payload in ({**base, "status": "ringing"}, {**base, "status": "completed"}, done):
        assert client.post(WEBHOOK, json=payload).get_json()["duplicate"] is False
    assert client.post(WEBHOOK, json=done).get_json() == {"duplicate": True}
    assert count_rows(app, CareEvent) == before + 1
    # A late progress update does not reopen the call.
    client.post(WEBHOOK, json={**base, "status": "in-progress"})
    stored = voice_calls(app)
    assert len(stored) == 1
    assert stored[0]["call_status"] == "completed"


@pytest.mark.parametrize(
    "change", [{"value": 10**400}, {"measured_at": "0001-01-01T00:00:00+14:00"}]
)
def test_extreme_reading_values_are_validation_errors(client, change):
    body = {
        "value": 110,
        "unit": "mg/dL",
        "measurement_context": "fasting",
        "measured_at": "2026-11-01T07:00:00Z",
        "source": "manual",
        **change,
    }
    assert_error(client.post(f"{PROFILE}/readings/glucose", json=body), 400, "validation_error")


def test_oversized_csv_cell_is_a_validation_error(client):
    text = "systolic,diastolic,measured_at\n" + "1" * 200_000 + ",80,2026-11-01T07:00:00Z\n"
    response = client.post(
        f"{PROFILE}/ingest/blood-pressure", json={"channel": "csv", "csv_text": text}
    )
    assert_error(response, 400, "validation_error")


def test_profile_fields_are_bounded(client):
    for body in (
        {"allergies": ["x"] * 51},
        {"emergency_contact": {"note": "x" * 3000}},
        {"contact_number": "+91<script>"},
    ):
        assert_error(client.patch(PROFILE, json=body), 400, "validation_error")


@pytest.mark.parametrize(
    "text",
    [
        "Medication: A 5 mg x" + " " * 190_000 + "y",
        "Medication: A 5 mg x" + " " * 190_000 + "\x0by z",
        "a" * 80 + " " * 190_000,
        "a a " * 47_000,
        "a:" + "1" * 190_000,
        "Medication: a\n" * 13_000,
        "Medication: " + "a " * 90_000,
    ],
)
def test_document_patterns_stay_fast_on_hostile_text(text):
    started = time.perf_counter()
    extract_fields(text)
    assert time.perf_counter() - started < 3


def test_nightscout_rejects_plain_http_and_sensor_error_codes():
    with pytest.raises(NightscoutUnavailable):
        site_base("http://nightscout.example")
    assert site_base("http://127.0.0.1:1337") == "http://127.0.0.1:1337"
    entry = {"type": "sgv", "dateString": "2026-11-01T07:00:00Z"}
    assert prepare_entry({**entry, "sgv": 110}, site_unit=None, synthetic=False) is not None
    for bad in (5, 99999, "1e999999999"):
        assert prepare_entry({**entry, "sgv": bad}, site_unit=None, synthetic=False) is None


def test_credentials_do_not_follow_a_redirect():
    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/stolen")
            self.end_headers()

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}/start", headers={"api-secret": "token"}
        )
        with pytest.raises(urllib.error.HTTPError):
            open_without_redirects(request, timeout=5)
    finally:
        server.shutdown()
        server.server_close()
    assert seen == ["/start"]


def test_seeded_link_moves_to_a_configured_participant_number(client, monkeypatch):
    client.get("/api/v1/demo/ravi")
    monkeypatch.setenv("DEMO_PARTICIPANT_PHONE", "+15555550177")
    assert client.get("/api/v1/demo/ravi").status_code == 200
    links = client.get(f"/api/v1/patients/{RAVI_ID}/phone-links").get_json()["phone_links"]
    assert [row["phone_e164"] for row in links] == ["+15555550177"]
