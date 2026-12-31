"""Spot emergency symptoms in what a patient reported on a call.

This is a fixed phrase list, not a diagnosis. It only raises a care event to high
priority so a person looks at it first; it never lowers one. It does not try to read
negation, so "no chest pain" is also raised. A missed phrase stays at medium, so the
list must not be treated as complete. A clinician and native Hindi and Kannada
speakers should review it before real use.
"""

import re
import unicodedata

_CANNOT = r"(?:can\s?not|can't|cant|could\s?not|couldn't|couldnt|unable to|not able to)"
_ENGLISH = (
    r"chest (?:is |feels |feeling |was )?(?:\w+ )?"
    r"(?:pains?|tight|tightness|pressure|heavy|heaviness|hurts|hurting|discomfort)",
    r"(?:pain|pressure|tightness|heaviness) (?:in|on|across) (?:\w+ )?chest",
    _CANNOT + r" (?:\w+ ){0,2}breathe?",
    r"(?:trouble|difficulty|difficulties|problems?|struggling|struggles|hard|difficult)"
    r" (?:in |with |to )?breath(?:e|ing)",
    r"short(?:ness)? of breath",
    r"breathless(?:ness)?",
    r"gasping",
    r"heart attack",
    r"stroke",
    r"(?:face|mouth) (?:is |was )?(?:droop\w*|twisted)",
    r"slurr(?:ed|ing) (?:\w+ )?(?:speech|words)",
    r"speech (?:is |was )?slurred",
    r"(?:weakness|numbness|weak|numb) (?:on|in|down) one side",
    r"one side (?:of \w+ (?:body|face) )?(?:is |went |feels )?(?:weak|numb|paralysed|paralyzed)",
    r"sudden(?:ly)? (?:weakness|numbness|confusion|confused|blindness|loss of vision)",
    r"unconscious",
    r"unresponsive",
    r"lost consciousness",
    r"loss of consciousness",
    r"fainted",
    r"passed out",
    r"collapsed",
    r"seizures?",
    r"convulsions?",
    r"(?:vomit\w*|cough\w*|throwing) (?:up )?blood",
    r"(?:severe|heavy|uncontrolled) bleeding",
    r"bleeding (?:heavily|a lot)",
    r"(?:swollen|swelling of (?:\w+ )?) ?(?:throat|tongue)",
    r"(?:throat|tongue) (?:is |was )?swelling",
    r"overdose[d]?",
    r"suicid(?:e|al)",
    r"kill (?:my|him|her|them)sel(?:f|ves)",
    r"end (?:my|his|her|their) life",
)
_ROMANISED = (
    r"(?:seene|sine|chh?ati|chaati) (?:me|mein|main) (?:\w+ )?dard",
    r"sa+ns (?:nahi|nahin|phool\w*)",
    r"sa+ns (?:lene )?(?:me|mein|main) (?:\w+ )?(?:takl(?:e+|i)f|dikkat|pareshani|problem)",
    r"behosh\w*",
    r"lakwa",
    r"khoon ki ulti",
    r"ede ?no+vu",
    r"usira+ta\w* (?:tondare|kashta)",
    r"usira+dalu (?:\w+ )?(?:kashta|aguttilla|agtilla)",
)
# Indic vowel signs are not word characters to ``re``, so these have no word boundary.
_INDIC = (
    r"(?:सीने|छाती) में (?:\S+ )?दर्द",
    r"(?:सांस|साँस) (?:नहीं|फूल)",
    r"(?:सांस|साँस) (?:लेने )?में (?:\S+ )?(?:तकलीफ|दिक्कत|परेशानी)",
    r"बेहोश",
    r"लकवा",
    r"दौरा पड़",
    r"खून की उल्टी",
    r"आत्महत्या",
    r"ಎದೆ ?ನೋವು",
    r"ಉಸಿರಾಟದ (?:ತೊಂದರೆ|ಸಮಸ್ಯೆ)",
    r"ಉಸಿರಾಡಲು (?:\S+ )?(?:ಕಷ್ಟ|ಆಗುತ್ತಿಲ್ಲ|ಆಗ್ತಿಲ್ಲ)",
    r"ಪ್ರಜ್ಞೆ ತಪ್ಪ",
    r"ಪಾರ್ಶ್ವವಾಯು",
    r"ಆತ್ಮಹತ್ಯೆ",
)


def _normalise(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold().replace("\u2019", "'")
    return " ".join(re.sub(r"[-_,.;:!?/()\u0964]", " ", folded).split())


_PATTERN = re.compile(
    r"\b(?:" + "|".join(_ENGLISH + _ROMANISED) + r")\b|"
    + "|".join(unicodedata.normalize("NFKC", item) for item in _INDIC)
)


def mentions_emergency(text: str | None) -> bool:
    return bool(text) and _PATTERN.search(_normalise(text)) is not None
