import pytest

from app.ml.text_preprocessor import normalize_text


def test_unicode_and_whitespace_are_reversible():
    original = "  Ｐｙｔｈｏｎ\t\nCafe\u0301 Straße "
    normalized=normalize_text(original)
    assert normalized.text=="python café strasse"
    start,end=normalized.original_span(0,6)
    assert original[start:end]=="Ｐｙｔｈｏｎ"
    start=normalized.text.index("café")
    a,b=normalized.original_span(start,start+4)
    assert original[a:b]=="Cafe\u0301"
    start=normalized.text.index("ss")
    a,b=normalized.original_span(start,start+2)
    assert original[a:b]=="ß"


def test_hebrew_mixed_preserves_logical_order():
    original="כישורים: Python, C++"
    result=normalize_text(original,source_offset=10)
    assert result.text=="כישורים: python, c++"
    start=result.text.index("python")
    assert result.original_span(start,start+6)==(19,25)


@pytest.mark.parametrize("text",["", "  \t\n", "\x00\u200f"])
def test_empty_normalized_text(text):
    result=normalize_text(text)
    assert result.text=="" and not result.source_spans


def test_invalid_offsets():
    result=normalize_text("Python")
    with pytest.raises(ValueError):
        result.original_span(1,1)
    with pytest.raises(ValueError):
        result.original_span(-1,3)
    with pytest.raises(ValueError):
        normalize_text("a",source_offset=-1)
