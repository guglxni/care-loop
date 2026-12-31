"""Decide whether a patient has agreed to voice calls, from the calls on the chart.

The newest explicit answer decides. A later No withdraws an earlier Yes. A call that
did not ask, such as a medication call, changes nothing.
"""

from collections.abc import Iterable
from datetime import datetime

from app.calls.extraction import collect_fields, is_affirmative, token


def consent_answer(call_status: str, extracted_data: object) -> bool | None:
    """True for agreed, False for declined, None when this call holds no usable answer.

    Agreement counts only from a completed call. A decline counts from any call,
    including one that ended early.
    """
    if not isinstance(extracted_data, dict):
        return None
    fields = collect_fields(extracted_data)
    answer = fields.get("consented")
    if answer is False or (isinstance(answer, str) and token(answer) in {"no", "false"}):
        return False
    agreed = is_affirmative(answer) or fields.get("consent_recorded") is True
    if agreed and call_status.strip().lower() == "completed":
        return True
    return None


def consent_recorded(calls: Iterable[tuple[datetime, str, object]]) -> bool:
    """Each call is ``(created_at, call_status, extracted_data)``, in any order."""
    answers = [
        (created_at, answer)
        for created_at, call_status, extracted_data in calls
        if (answer := consent_answer(call_status, extracted_data)) is not None
    ]
    if not answers:
        return False
    newest = max(created_at for created_at, _ in answers)
    # Two answers at the same instant: a decline wins.
    return all(answer for created_at, answer in answers if created_at == newest)
