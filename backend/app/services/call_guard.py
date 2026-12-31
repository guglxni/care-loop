"""Limits on who can be dialed and how often.

An outbound call costs money and rings a real phone. Attempts are counted
before the dial, so a failed call still counts. Counters live in this process:
several workers each keep their own.
"""

import re
import threading
import time
from collections import deque

from flask import Flask, current_app

from app.errors import RateLimitError
from app.demo.ravi import STORED_CONTACT
from app.services.bolna_outbound import FROM_NUMBER

SYNTHETIC_NUMBER = "+919840011223"
WINDOW_SECONDS = 3600
_E164 = re.compile(r"\+[1-9][0-9]{1,14}")


class CallLimiter:
    def __init__(self, total: int, per_number: int) -> None:
        self._total = total
        self._per_number = per_number
        self._attempts: deque[tuple[float, str]] = deque()
        self._lock = threading.Lock()

    def claim(self, number: str) -> None:
        now = time.monotonic()
        with self._lock:
            while self._attempts and now - self._attempts[0][0] >= WINDOW_SECONDS:
                self._attempts.popleft()
            if len(self._attempts) >= self._total:
                raise RateLimitError("The hourly outbound call limit was reached")
            if sum(1 for _at, used in self._attempts if used == number) >= self._per_number:
                raise RateLimitError("This number has reached its hourly call limit")
            self._attempts.append((now, number))


def init_call_guard(app: Flask) -> None:
    app.extensions["call_limiter"] = CallLimiter(
        app.config["OUTBOUND_CALLS_PER_HOUR"],
        app.config["OUTBOUND_CALLS_PER_NUMBER_PER_HOUR"],
    )


def claim_call(number: str) -> None:
    current_app.extensions["call_limiter"].claim(number)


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
