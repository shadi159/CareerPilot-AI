import pytest
from app.core.enums import DetectedLanguage
from app.ml.language_detector import detect_language


@pytest.mark.parametrize("text,expected",[
    ("Software engineer with experience in developing web services",DetectedLanguage.ENGLISH),
    ("מהנדס תוכנה בעל ניסיון בפיתוח מערכות",DetectedLanguage.HEBREW),
    ("מהנדס תוכנה Python React",DetectedLanguage.MIXED),
    ("מהנדס תוכנה email@example.com https://example.com",DetectedLanguage.HEBREW),
    ("",DetectedLanguage.UNKNOWN),
    ("12345 !@#$%",DetectedLanguage.UNKNOWN),
    ("هذا نص باللغة العربية وهو مثال",DetectedLanguage.UNKNOWN),
    ("Bonjour, je suis un ingénieur logiciel avec beaucoup d'expérience",DetectedLanguage.UNKNOWN),
])
def test_language(text,expected):
    assert detect_language(text)==expected
