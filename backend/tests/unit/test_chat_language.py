
import pytest

from app.agents.language import resolve_chat_language


@pytest.mark.parametrize(
    "message,fallback,expected",
    [
        # English
        ("Find jobs in Haifa", "en", "en"),
        ("Find jobs in Haifa", "he", "en"),
        ("Find Python jobs", "he", "en"),
        ("Hello", "he", "en"),
        ("Help", "he", "en"),

        # Hebrew
        ("חפש משרות בחיפה", "en", "he"),
        ("חפש משרות בחיפה", "he", "he"),
        ("חפש משרות בטאיוואן", "en", "he"),
        ("חפש משרות היברידיות בטייוואן", "en", "he"),
        ("שלום", "en", "he"),

        # Mixed language
        ("חפש משרות Python", "en", "he"),
        ("אני רוצה ללמוד React", "en", "he"),
        ("Find jobs in חיפה", "he", "en"),
        ("Python פייתון", "he", "he"),

        # Ambiguous messages
        ("Python", "he", "he"),
        ("Python", "en", "en"),
        ("React", "he", "he"),
        ("SQL", "en", "en"),

        # Unknown language and empty input
        ("", "he", "he"),
        ("   ", "en", "en"),
        ("12345", "he", "he"),
        ("?!", "en", "en"),
        ("مرحبا كيف حالك", "he", "he"),
        ("https://example.com", "he", "he"),
        ("user@example.com", "en", "en"),

        # Contact information is not language evidence
        ("חפש משרות https://example.com", "en", "he"),
        ("Find jobs user@example.com", "he", "en"),
    ],
)
def test_resolve_chat_language(message, fallback, expected):
    assert resolve_chat_language(message, fallback) == expected
