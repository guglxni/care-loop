"""Check what a call says a person said against the call's transcript.

Bolna sends one line per turn, such as ``user: I forgot it``. Only the person's
own lines count: words the agent spoke are not evidence of what they said.
"""

import re
import unicodedata

VERIFIED = "verified"
NOT_FOUND = "not_found"
NO_TRANSCRIPT = "no_transcript"

_SPEAKER = re.compile(
    r"^\s*(?:\[[^\]]*\]\s*)?(?P<name>user|patient|customer|caller|human|assistant|agent|bot|system)\s*:\s*",
    re.IGNORECASE,
)
_PERSON = frozenset({"user", "patient", "customer", "caller", "human"})


def person_lines(transcript: object) -> list[str]:
    """The person's turns. Empty when there is no transcript or no speaker labels."""
    if not isinstance(transcript, str):
        return []
    turns: list[tuple[bool, str]] = []
    for line in transcript.splitlines():
        match = _SPEAKER.match(line)
        if match:
            turns.append((match["name"].lower() in _PERSON, line[match.end() :].strip()))
        elif turns and line.strip():
            spoken_by_person, text = turns[-1]
            turns[-1] = (spoken_by_person, f"{text} {line.strip()}")
    return [text for spoken_by_person, text in turns if spoken_by_person and text]


def check_quote(quote: str, transcript: object) -> str:
    lines = person_lines(transcript)
    if not lines:
        return NO_TRANSCRIPT
    wanted = _words(quote)
    if not wanted:
        return NOT_FOUND
    return VERIFIED if any(f" {wanted} " in f" {_words(line)} " for line in lines) else NOT_FOUND


def _words(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold().replace("\u2019", "'")
    # Letters, digits, and the combining marks that Hindi and Kannada vowels use.
    kept = (
        char if char == "'" or unicodedata.category(char)[0] in "LMN" else " " for char in folded
    )
    return " ".join("".join(kept).split())
