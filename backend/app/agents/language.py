
"""Resolve chat response language independently of the UI language."""

import re
from typing import Literal

from app.core.enums import DetectedLanguage
from app.ml.language_detector import detect_language


ChatLanguage = Literal["en", "he"]

_HEBREW = re.compile(r"[\u05d0-\u05ea]")
_ENGLISH_WORD = re.compile(r"[A-Za-z]+")
_CONTACT = re.compile(
    r"https?://\S+|\b[^\s@]+@[^\s@]+\b",
    re.IGNORECASE,
)

_ENGLISH_INTENT = {
    "hi", "hello", "hey", "help", "thanks",
    "find", "search", "show", "recommend",
    "jobs", "job", "roles", "positions",
    "learn", "courses", "course",
    "update", "upload", "analyze", "review",
}


def resolve_chat_language(
    message: str,
    fallback: ChatLanguage = "en",
) -> ChatLanguage:
    """Detect the message language or retain the UI fallback."""

    cleaned = _CONTACT.sub(" ", message).strip()

    if not cleaned:
        return fallback

    english_words = _ENGLISH_WORD.findall(cleaned)

    english_intent = any(
        word.casefold() in _ENGLISH_INTENT
        for word in english_words
    )

    if (
        english_intent
        and not _HEBREW.search(cleaned)
        and cleaned.isascii()
    ):
        return "en"


    detected = detect_language(cleaned)

    if detected == DetectedLanguage.HEBREW:
        return "he"

    if detected == DetectedLanguage.MIXED:
        hebrew_count = len(_HEBREW.findall(cleaned))
        english_words = _ENGLISH_WORD.findall(cleaned)

        english_intent = any(
            word.casefold() in _ENGLISH_INTENT
            for word in english_words
        )

        if hebrew_count >= 2 and not english_intent:
            return "he"

        if english_intent and hebrew_count < sum(
            len(word) for word in english_words
        ):
            return "en"

        return fallback

    if detected == DetectedLanguage.ENGLISH:
        words = _ENGLISH_WORD.findall(cleaned)

        if len(words) >= 2 or any(
            word.casefold() in _ENGLISH_INTENT
            for word in words
        ):
            return "en"

    return fallback
