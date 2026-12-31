"""The hosted demo's passcode: what it opens, and what stays shut."""

import pytest

from app import create_app, demo_access
from app.config import load_settings
from app.db import get_engine, init_engine
from app.demo_access import COOKIE, DEMO_ENDPOINTS, SIGN_IN_ENDPOINTS
from app.security import WEBHOOK_ENDPOINT
from app.services.seed_service import PATIENT_ID
from tests.helpers import assert_error, voice_calls
from tests.test_security import API_KEY, _url, bearer

PASSCODE = "a-passcode-for-tests-only"
ACCESS = "/api/v1/demo-access"
PROFILE = f"/api/v1/patients/{PATIENT_ID}"


@pytest.fixture
def shared(monkeypatch, request):
    monkeypatch.setenv("CARE_LOOP_API_KEY", API_KEY)
    monkeypatch.setenv("DEMO_PASSCODE", PASSCODE)
    return request.getfixturevalue("app")


@pytest.fixture
def visitor(shared):
    """A browser on the hosted https address."""

    class Browser:
        client = shared.test_client()

        def open(self, path, **options):
            return self.client.open(path, base_url="https://demo.example", **options)

        def sign_in(self, passcode=PASSCODE):
            return self.open(ACCESS, method="POST", json={"passcode": passcode})

    return Browser()


def test_the_passcode_opens_the_chart(visitor):
    assert visitor.open(ACCESS).get_json() == {"signed_in": False}
    assert_error(visitor.open(PROFILE), 401, "unauthorized")
    response = visitor.sign_in(f" {PASSCODE} ")
    assert response.status_code == 200
    cookie = response.headers["Set-Cookie"]
    assert all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/api/"))
    assert PASSCODE not in cookie and API_KEY not in cookie
    assert visitor.open(ACCESS).get_json() == {"signed_in": True}
    assert visitor.open(PROFILE).status_code == 200


@pytest.mark.parametrize("passcode", ["", "wrong", "wröng", "\ud800", None, 5, [PASSCODE], API_KEY])
def test_a_wrong_passcode_is_refused(visitor, passcode):
    response = visitor.sign_in(passcode)
    assert_error(response, 401, "unauthorized")
    assert "Set-Cookie" not in response.headers


def test_a_visitor_reaches_only_the_demo_routes(visitor, shared):
    visitor.sign_in()
    endpoints = {rule.endpoint for rule in shared.url_map.iter_rules()}
    assert DEMO_ENDPOINTS | SIGN_IN_ENDPOINTS <= endpoints
    for rule in shared.url_map.iter_rules():
        if rule.endpoint in SIGN_IN_ENDPOINTS | {WEBHOOK_ENDPOINT}:
            continue
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            status = visitor.open(_url(rule), method=method).status_code
            assert (status == 403) == (rule.endpoint not in DEMO_ENDPOINTS), (method, rule.rule)


def test_a_visitor_cannot_call_store_a_number_or_upload(visitor, shared):
    visitor.sign_in()
    for path in ("/api/v1/demo/calls", f"{PROFILE}/bolna/remind", f"{PROFILE}/phone-links", f"{PROFILE}/documents/extract"):
        assert_error(visitor.open(path, method="POST", json={}), 403, "forbidden")
    assert voice_calls(shared) == []


def test_an_edited_or_expired_cookie_is_refused(visitor, monkeypatch):
    visitor.sign_in()
    value = visitor.client.get_cookie(COOKIE, "demo.example", "/api/").value
    expires, signature = value.split(".")
    for forged in (f"{int(expires) + 1}.{signature}", expires, f"{expires}.", "x.y", f"²{expires}.{signature}"):
        headers = {"Cookie": f"{COOKIE}={forged}".encode().decode("latin-1")}
        fresh = visitor.client.application.test_client()
        assert fresh.get(PROFILE, headers=headers).status_code == 401, forged
    monkeypatch.setattr(demo_access.time, "time", lambda: int(expires) + 1)
    assert_error(visitor.open(PROFILE), 401, "unauthorized")


def test_a_new_passcode_ends_old_sessions(visitor, shared):
    visitor.sign_in()
    shared.config["DEMO_PASSCODE"] = "another-passcode-for-tests"
    assert_error(visitor.open(PROFILE), 401, "unauthorized")


def test_another_site_cannot_write_with_the_cookie(visitor):
    visitor.sign_in()
    response = visitor.open(f"{PROFILE}/review", method="POST", headers={"Sec-Fetch-Site": "cross-site"})
    assert_error(response, 403, "forbidden")


def test_the_operator_key_still_reaches_everything(visitor):
    assert visitor.open(PROFILE, method="PATCH", json={}, headers=bearer(API_KEY)).status_code != 403


def test_without_a_passcode_there_is_no_sign_in(app):
    assert not any(rule.endpoint in SIGN_IN_ENDPOINTS for rule in app.url_map.iter_rules())


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"DEMO_PASSCODE": "short"}, "at least 20"),
        ({"CARE_LOOP_API_KEY": ""}, "needs CARE_LOOP_API_KEY"),
        ({"DEMO_PASSCODE": API_KEY}, "must differ"),
        ({"FLASK_ENV": "production", "BOLNA_WEBHOOK_SECRET": "s" * 32}, "CARE_LOOP_ENABLE_DEMO=1"),
        ({"BOLNA_API_KEY": "x"}, "Remove BOLNA_API_KEY"),
        ({"SCHEDULED_CALLS_ENABLED": "1"}, "Remove SCHEDULED_CALLS_ENABLED"),
        ({"NIGHTSCOUT_URL": "https://example.com"}, "Remove NIGHTSCOUT_URL"),
    ],
)
def test_an_unsafe_shared_demo_does_not_start(monkeypatch, settings, message):
    monkeypatch.setenv("CARE_LOOP_API_KEY", API_KEY)
    monkeypatch.setenv("DEMO_PASSCODE", PASSCODE)
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(RuntimeError, match=message):
        load_settings()


def test_the_hosted_settings_start(monkeypatch):
    for name, value in {
        "FLASK_ENV": "production",
        "CARE_LOOP_ENABLE_DEMO": "1",
        "CARE_LOOP_API_KEY": API_KEY,
        "BOLNA_WEBHOOK_SECRET": "webhook-secret-for-tests-0123456789",
        "DEMO_PASSCODE": PASSCODE,
    }.items():
        monkeypatch.setenv(name, value)
    assert create_app().test_client().get(ACCESS).get_json() == {"signed_in": False}


def test_the_transaction_pooler_gets_a_small_pool():
    original = get_engine().url.render_as_string(hide_password=False)
    try:
        pooled = init_engine("postgresql+psycopg://u:p@pooler.example:6543/postgres")
        assert pooled.pool.size() == 2
        assert init_engine("postgresql+psycopg://u:p@db.example:5432/postgres").pool.size() == 5
    finally:
        init_engine(original)
