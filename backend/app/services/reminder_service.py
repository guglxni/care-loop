"""Queue one outbound reminder. The synthetic chart number is never dialed.

A destination in patient_phone_links selects that chart for user_data.
The patient id in the URL is used only when the destination is not linked.
"""

import os

from sqlalchemy.orm import Session

from app.errors import ConflictError
from app.phones import resolve_patient_id_by_phone
from app.services.call_guard import check_destination
from app.services.outbound_call import deliver_outbound_call, log_outbound
from app.services.outbound_context import canonical_call_type
from app.validation import raise_if, reject_unknown_fields

REMIND_FIELDS = frozenset({"to", "purpose", "call_type"})


def queue_reminder(session: Session, patient_id: str, payload: dict) -> dict:
    details: list[str] = []
    reject_unknown_fields(payload, REMIND_FIELDS, details)
    recipient = _recipient(payload, details)
    raise_if(details)
    assert recipient is not None

    raw_type = _requested_call_type(payload)
    try:
        call_type = canonical_call_type(raw_type)
    except ConflictError:
        log_outbound(patient_id, raw_type, "failure")
        raise
    return deliver_outbound_call(session, _chart_id(session, patient_id, recipient), call_type, recipient)


def _chart_id(session: Session, patient_id: str, recipient: str) -> str:
    """Use the linked chart when this destination already belongs to one."""
    linked = resolve_patient_id_by_phone(session, recipient)
    if linked is None:
        return patient_id
    return str(linked)


def _requested_call_type(payload: dict) -> object:
    if "call_type" in payload and payload["call_type"] is not None:
        return payload["call_type"]
    if "purpose" in payload and payload["purpose"] is not None:
        return payload["purpose"]
    return "medication_check"


def _recipient(payload: dict, details: list[str]) -> str | None:
    if "to" in payload and payload["to"] is not None:
        raw = payload["to"]
    else:
        raw = os.environ.get("USER_PHONE_NUMBER", "").strip()
        if not raw:
            details.append("to is required when USER_PHONE_NUMBER is unset")
            return None
    return check_destination(raw, details)
