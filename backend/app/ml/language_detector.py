"""Identify document language locally; never infer a candidate's spoken languages."""
from functools import lru_cache
import re

from lingua import Language, LanguageDetectorBuilder

from app.core.enums import DetectedLanguage

_HEBREW = re.compile(r"[\u05d0-\u05ea]")
_LATIN = re.compile(r"[A-Za-z]")
_OTHER_SCRIPT = re.compile(r"[\u0600-\u06ff\u0400-\u04ff\u4e00-\u9fff]")
_CONTACT = re.compile(r"https?://\S+|\b[^\s@]+@[^\s@]+\b", re.IGNORECASE)


@lru_cache(maxsize=1)
def _detector():
    return LanguageDetectorBuilder.from_languages(
        Language.ENGLISH, Language.HEBREW, Language.ARABIC, Language.RUSSIAN,
        Language.FRENCH, Language.GERMAN, Language.SPANISH, Language.ITALIAN,
    ).with_low_accuracy_mode().build()


def detect_language(text: str) -> DetectedLanguage:
    """Classify Hebrew, English, mixed or unknown using script and Lingua.

    Technical terms may be embedded in Hebrew CVs. Contact links are not
    language evidence. Unsupported scripts alone are classified as unknown.
    """
    cleaned = _CONTACT.sub(" ", text)
    hebrew = len(_HEBREW.findall(cleaned))
    latin = len(_LATIN.findall(cleaned))
    other = len(_OTHER_SCRIPT.findall(cleaned))
    if hebrew >= 2 and latin >= 2:
        return DetectedLanguage.MIXED
    if hebrew >= 2:
        return DetectedLanguage.HEBREW
    if latin < 2 or other > latin:
        return DetectedLanguage.UNKNOWN
    # Robust for longer Latin passages; short labels and technology terms
    # with recognizable English script are accepted unless a competing
    # language is established confidently.
    detector = _detector()
    scores = detector.compute_language_confidence_values(cleaned)
    if scores and scores[0].language != Language.ENGLISH and scores[0].value >= 0.85:
        return DetectedLanguage.UNKNOWN
    return DetectedLanguage.ENGLISH
