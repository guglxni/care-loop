"""Runtime settings. Secrets and the database URL come from the environment."""

import os
import re

from sqlalchemy.engine import make_url

from app.security import MIN_KEY_LENGTH


def normalize_database_url(url: str) -> str:
    """Use psycopg 3 for postgresql:// URLs. Leave sqlite URLs unchanged."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql+psycopg://" + url[len("postgresql+psycopg2://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def require_tls(url: str) -> str:
    """Ask a remote Postgres for TLS. libpq otherwise falls back to plaintext.

    An explicit sslmode in the URL, or PGSSLMODE, is left alone.
    """
    if not url.startswith("postgresql") or os.environ.get("PGSSLMODE"):
        return url
    parsed = make_url(url)
    host = parsed.host or ""
    if not host or host in {"localhost", "127.0.0.1", "::1"} or "sslmode" in parsed.query:
        return url
    return parsed.update_query_dict({"sslmode": "require"}).render_as_string(hide_password=False)


def load_settings() -> dict:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is required. Copy backend/.env.example to backend/.env "
            "or export DATABASE_URL before starting Flask."
        )
    secret = os.environ.get("BOLNA_WEBHOOK_SECRET", "").strip() or None
    flask_env = os.environ.get("FLASK_ENV", "development").strip() or "development"
    production = flask_env == "production"
    api_key = _key("CARE_LOOP_API_KEY", required=production)
    agent_key = _key("CARE_LOOP_AGENT_KEY", required=False)
    if api_key and api_key == agent_key:
        raise RuntimeError("CARE_LOOP_AGENT_KEY must differ from CARE_LOOP_API_KEY")
    if production and (secret is None or len(secret) < MIN_KEY_LENGTH):
        raise RuntimeError(
            f"BOLNA_WEBHOOK_SECRET must be at least {MIN_KEY_LENGTH} characters in production"
        )
    return {
        "DATABASE_URL": require_tls(normalize_database_url(database_url)),
        "CARE_LOOP_API_KEY": api_key,
        "CARE_LOOP_AGENT_KEY": agent_key,
        "DEMO_ENABLED": not production or os.environ.get("CARE_LOOP_ENABLE_DEMO", "").strip() == "1",
        "OUTBOUND_ALLOWED_PREFIXES": _prefixes(),
        "OUTBOUND_CALLS_PER_HOUR": _positive_int("OUTBOUND_CALLS_PER_HOUR", 20),
        "OUTBOUND_CALLS_PER_NUMBER_PER_HOUR": _positive_int("OUTBOUND_CALLS_PER_NUMBER_PER_HOUR", 5),
        "SCHEDULED_CALLS_ENABLED": os.environ.get("SCHEDULED_CALLS_ENABLED", "").strip() == "1",
        "BOLNA_WEBHOOK_SECRET": secret,
        "FLASK_ENV": flask_env,
    }


def _key(name: str, *, required: bool) -> str | None:
    value = os.environ.get(name, "").strip()
    if not value:
        if required:
            raise RuntimeError(f"{name} is required in production")
        return None
    if len(value) < MIN_KEY_LENGTH:
        raise RuntimeError(f"{name} must be at least {MIN_KEY_LENGTH} characters")
    return value


def _prefixes() -> tuple[str, ...]:
    raw = os.environ.get("OUTBOUND_ALLOWED_PREFIXES", "").strip() or "+91,+1"
    prefixes = tuple(item.strip() for item in raw.split(",") if item.strip())
    if not prefixes or not all(re.fullmatch(r"\+[1-9][0-9]{0,14}", item) for item in prefixes):
        raise RuntimeError("OUTBOUND_ALLOWED_PREFIXES must be a comma-separated list such as +91,+1")
    return prefixes


def _positive_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    if not re.fullmatch(r"[0-9]{1,6}", raw) or int(raw) < 1:
        raise RuntimeError(f"{name} must be a positive whole number")
    return int(raw)
