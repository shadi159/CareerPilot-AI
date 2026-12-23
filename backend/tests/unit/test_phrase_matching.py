"""Deterministic Unicode and technical-term phrase matching regressions."""

import pytest

from evaluation.ground_truth_schema import (
    PhraseMatchingMode,
    RequiredPhrase,
    count_phrase_occurrences,
    count_phrase_occurrences_on_pages,
    prepare_phrase_matching_text,
)


@pytest.mark.parametrize(
    "text, phrase, mode, expected",
    [
        ("JavaScript", "Java", "exact", 0),
        ("JavaScript Java", "Java", "exact", 1),
        ("FastAPI", "API", "exact", 0),
        ("TypeScript", "Type", "exact", 0),
        ("Python Developer", "Python", "exact", 1),
        ("Pythonic", "Python", "exact", 0),
        ("React Native", "React", "exact", 1),
        ("my_python_tool", "python", "exact", 0),
        ("Python3", "Python", "exact", 0),
        ("3Python", "Python", "exact", 0),
        ("C++", "C++", "exact", 1),
        ("C#", "C#", "exact", 1),
        ("Node.js", "Node.js", "exact", 1),
        (".NET", ".NET", "exact", 1),
        ("C++ Developer", "C", "exact", 0),
        ("C# Developer", "C", "exact", 0),
        ("Node.js", "Node", "exact", 0),
        ("ASP.NET", ".NET", "exact", 0),
        ("user@example.com", "example", "exact", 0),
        ("user@example.com", "user@example.com", "exact", 1),
        ("Python.", "Python", "exact", 1),
        ("Python,", "Python", "exact", 1),
        ("(Python)", "Python", "exact", 1),
        ("[Python]", "Python", "exact", 1),
        ("Python;React", "Python", "exact", 1),
        ("Python:React", "Python", "exact", 1),
        ("(.NET)", ".NET", "exact", 1),
        ("C++.", "C++", "exact", 1),
        ("Python-based", "Python", "exact", 1),
        ("Python/React", "React", "exact", 1),
        ("PYTHON", "Python", "case_insensitive", 1),
        ("PYTHON", "Python", "exact", 0),
        ("Ｐｙｔｈｏｎ", "Python", "normalized", 1),
        ("Cafe\u0301", "Café", "normalized", 1),
        ("Straße", "STRASSE", "case_insensitive", 1),
        ("מהנדס תוכנה", "תוכנה", "exact", 1),
        ("בתוכנה", "תוכנה", "exact", 0),
        ("AI 🚀", "AI", "exact", 1),
        ("Cafe\u0301", "Cafe", "exact", 0),
        ("Python١", "Python", "exact", 0),
        ("Python Python Python", "Python", "exact", 3),
        ("Java JavaScript Java", "Java", "exact", 2),
        ("aaaa", "aa", "exact", 0),
        ("Python, Python; Python", "Python", "exact", 3),
        ("", "Python", "exact", 0),
        ("   ", "Python", "normalized", 0),
        ("Python   Developer", "Python Developer", "normalized", 1),
        ("Python\nDeveloper", "Python Developer", "normalized", 1),
        ("Python", "Python Developer", "exact", 0),
        ("JavaScript JavaScript", "Java", "exact", 0),
    ],
)
def test_whole_phrase(text, phrase, mode, expected):
    required = RequiredPhrase(text=phrase, category="skill", matching_mode=mode)
    assert count_phrase_occurrences(text, required) == expected


@pytest.mark.parametrize(
    "text, phrase, mode, expected",
    [
        ("JavaScript", "Java", "exact", 1),
        ("FastAPI", "API", "exact", 1),
        ("aaaa", "aa", "exact", 2),
        ("aaa", "aa", "exact", 1),
        ("C++", "C", "exact", 1),
        ("Node.js", "Node", "exact", 1),
        ("Pythonic", "Python", "exact", 1),
        ("JAVA JavaScript", "java", "case_insensitive", 2),
        ("Python   Developer", "Python Developer", "normalized", 1),
        ("", "Python", "exact", 0),
    ],
)
def test_substring_compatibility(text, phrase, mode, expected):
    required = RequiredPhrase(
        text=phrase, category="skill", matching_mode=mode, matching_scope="substring"
    )
    assert count_phrase_occurrences(text, required) == expected


@pytest.mark.parametrize("scope", ["whole_phrase", "substring"])
@pytest.mark.parametrize("mode", ["exact", "case_insensitive", "normalized"])
def test_counting_across_structured_pages(scope, mode):
    phrase = RequiredPhrase(
        text="Machine Learning", category="skill", matching_mode=mode, matching_scope=scope
    )
    assert count_phrase_occurrences_on_pages(["Machine", "Learning"], phrase) == 0
    assert count_phrase_occurrences_on_pages(["Machine Learning", "", "Machine Learning"], phrase) == 2


def test_preparation_rejects_unsupported_mode():
    with pytest.raises(ValueError, match="Unsupported"):
        prepare_phrase_matching_text("text", "not-a-mode")


def test_invalid_scope_is_defended_even_if_validation_is_bypassed():
    phrase = RequiredPhrase.model_construct(
        text="Python", category="skill", matching_mode=PhraseMatchingMode.EXACT,
        matching_scope="invalid"
    )
    with pytest.raises(ValueError, match="Unsupported"):
        count_phrase_occurrences("Python", phrase)
