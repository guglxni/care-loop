"""Limits on who can be dialed and how often.

An outbound call costs money and rings a real phone. Attempts are counted in the
database before the dial, so a failed call still counts, and every process and
restart shares the same count.
"""

import re
from datetime import timedelta

from flask import current_app
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.demo.ravi import STORED_CONTACT
from app.errors import RateLimitError
from app.models import CallAttempt
from app.services.bolna_outbound import FROM_NUMBER
from app.timeutil import utcnow

SYNTHETIC_NUMBER = "+919840011223"
WINDOW = timedelta(hours=1)
_E164 = re.compile(r"\+[1-9][0-9]{1,14}")


def claim_call(session: Session, number: str) -> None:
    """Count this attempt, or refuse it.

    The row is saved before counting. Two callers at the limit may both be refused,
    but they can never both get through.
    """
    now = utcnow()
    attempt = CallAttempt(phone_e164=number, attempted_at=now)
    # Numbers are kept only for as long as the limit needs them.
    session.execute(delete(CallAttempt).where(CallAttempt.attempted_at <= now - WINDOW))
    session.add(attempt)
    session.commit()
    recent = select(func.count()).select_from(CallAttempt).where(
        CallAttempt.attempted_at > now - WINDOW
    )
    refusal = None
    if session.scalar(recent) > current_app.config["OUTBOUND_CALLS_PER_HOUR"]:
        refusal = "The hourly outbound call limit was reached"
    elif (
        session.scalar(recent.where(CallAttempt.phone_e164 == number))
        > current_app.config["OUTBOUND_CALLS_PER_NUMBER_PER_HOUR"]
    ):
        refusal = "This number has reached its hourly call limit"
    if refusal:
        session.delete(attempt)
        session.commit()
        raise RateLimitError(refusal)


def check_destination(raw: object, details: list[str]) -> str | None:
    """Return a dialable E.164 number, or record why it cannot be dialed."""
    number = "".join(raw.split()) if isinstance(raw, str) else ""
    if not _E164.fullmatch(number):
        details.append("to must be an E.164 phone number")
        return None
    if number == SYNTHETIC_NUMBER:
        details.append("to +919840011223 is the synthetic chart number and cannot be dialed")
        return None
    if number == STORED_CONTACT:
        details.append("to +15555501052 is the synthetic stored contact and cannot be dialed")
        return None
    if number == FROM_NUMBER:
        details.append("to is the CareLoop line and cannot be dialed")
        return None
    prefixes = current_app.config["OUTBOUND_ALLOWED_PREFIXES"]
    if not number.startswith(prefixes):
        details.append(f"to must start with one of: {', '.join(prefixes)}")
        return None
    return number
