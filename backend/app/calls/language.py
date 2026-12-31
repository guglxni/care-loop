"""The language a person chose on a call, as the code the chart stores."""

from app.calls.extraction import token

_CODES = {
    "english": "en",
    "en": "en",
    "hindi": "hi",
    "hi": "hi",
    "kannada": "kn",
    "kn": "kn",
}


def language_code(answer: object) -> str | None:
    """None for Not_Discussed, a skipped question, or a language calls cannot use."""
    return _CODES.get(token(answer)) if isinstance(answer, str) else None
