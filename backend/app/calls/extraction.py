"""Read named fields out of a Bolna ``extracted_data`` document.

Bolna returns a disposition either as a plain value or as an object with
``subjective`` / ``objective`` answers inside a category. Both forms are read here,
so every caller sees one flat set of fields.
"""

_FIELD_NAMES = frozenset(
    {
        "medication_status",
        "medication_adherence",
        "medication_id",
        "medication_name",
        "medication",
        "concern",
        "patient_concern",
        "consented",
        "consent_recorded",
        "follow_up",
        "follow_up_required",
        "follow_up_note",
        "follow_up_reason",
        "missed_reason",
        "reported_reason",
        "reason",
        "schedule_time",
        "preferred_language",
        "medications",
        "medication_quote",
        "concern_quote",
    }
)
_SUBJECTIVE_FIELDS = frozenset(
    {
        "concern",
        "patient_concern",
        "missed_reason",
        "reported_reason",
        "reason",
        "follow_up_note",
        "follow_up_reason",
        "medication_quote",
        "concern_quote",
    }
)
_EXTRACTION_MARKERS = frozenset(
    {
        "subjective",
        "objective",
        "reasoning_subjective",
        "reasoning_objective",
        "confidence",
        "confidence_label",
        "status_reason",
        "validation",
    }
)


def collect_fields(extracted: dict) -> dict:
    found: dict = {}
    _walk(extracted, found, 0)
    return found


def is_affirmative(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return isinstance(value, str) and token(value) in {"true", "yes"}


def _walk(node: dict, found: dict, depth: int) -> None:
    if depth > 6:
        return
    for key, value in node.items():
        if not isinstance(key, str):
            continue
        name = key.strip().lower()
        if name in _FIELD_NAMES:
            if name not in found:
                prefer = "subjective" if name in _SUBJECTIVE_FIELDS else "objective"
                found[name] = _unwrap(value, prefer=prefer)
            continue
        if isinstance(value, dict) and not _is_extraction_result(value):
            _walk(value, found, depth + 1)


def _unwrap(value: object, *, prefer: str) -> object:
    if not isinstance(value, dict) or not _is_extraction_result(value):
        return value
    status = value.get("status")
    if isinstance(status, str) and token(status) in {"skipped", "failed"}:
        return None
    order = ("subjective", "objective") if prefer == "subjective" else ("objective", "subjective")
    for key in order:
        item = value.get(key)
        if is_blank(item):
            continue
        return item
    return None


def _is_extraction_result(value: dict) -> bool:
    return bool(_EXTRACTION_MARKERS & value.keys())


def is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, dict):
        return not value or all(is_blank(item) for item in value.values())
    if isinstance(value, list):
        return not value or all(is_blank(item) for item in value)
    return False


def token(value: str) -> str:
    cleaned = value.strip().lower().replace("-", " ").replace("/", " ").replace("_", " ")
    return "_".join(part for part in cleaned.split() if part)
