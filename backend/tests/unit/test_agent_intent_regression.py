import pytest

from app.agents.router import rules


@pytest.mark.parametrize(
    "message,expected",
    [
        ("Find jobs matching my skills", "matches"),
        ("Find jobs matched to my skills", "matches"),
        ("Find jobs that match my skills", "matches"),
        ("אני רוצה לעדכן את קורות החיים", "profile"),
        ("עדכן את קורות החיים שלי", "profile"),
        ("עדכון קורות חיים", "profile"),
        ("Upload my CV", "profile"),
        ("אילו משרות מתאימות לי?", "matches"),
        ("Find Python jobs", "jobs"),
        ("Recommend Python courses", "learning"),
        ("שלום", "help"),
        ("Hello", "help"),
    ],
)
def test_bilingual_intent_regression(message, expected):
    assert rules(message).intent == expected
