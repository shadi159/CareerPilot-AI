"""Document-level invariants for extraction evaluation."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.core.constants import MAX_EXTRACTED_TEXT_LENGTH, MAX_PDF_PAGES
from evaluation.ground_truth_schema import (
    DocumentGroundTruth, ExpectedWarning, RequiredPhrase, _is_word_character,
    _count_whole_phrase_occurrences, count_phrase_occurrences,
)

def doc(texts=("Alpha Beta",), **kwargs):
    return {"document_id": "pdf_0001", "expected_text": "\n\n".join(texts),
            "pages": [{"page_number": i, "expected_text": t} for i, t in enumerate(texts, 1)],
            "expected_outcome": {"status": "success"}, **kwargs}

def block(id="block_0001", text="Alpha", start=0, page=1):
    return {"block_id": id, "page_number": page, "block_type": "paragraph",
            "expected_text": text, "start_offset": start, "end_offset": start+len(text)}

def failure(**kwargs):
    return doc((), expected_text=None, expected_outcome={"status":"failure",
        "error_code":"TEXT_EXTRACTION_FAILED"}, **kwargs)

def assert_invalid(data, pattern):
    with pytest.raises(ValidationError, match=pattern):
        DocumentGroundTruth.model_validate(data)

def test_property_and_lookup_contracts():
    data=doc(("Alpha Beta", "", "Gamma"),
        reading_order=[block(),block("block_0002","Beta",6), block("block_0003","Gamma",0,3)],
        alternative_reading_orders=[{"block_ids":["block_0002","block_0001","block_0003"]}],
        required_phrases=[{"text":"Alpha","category":"skill","page_number":1}])
    d=DocumentGroundTruth.model_validate(data)
    assert d.character_count == len(d.expected_text)
    assert d.word_count==3 and d.has_text and d.has_known_text
    assert d.block_count == 3 and d.required_phrase_count == 1 and d.alternative_order_count == 1
    assert d.empty_page_numbers==(2,) and d.is_expected_to_succeed
    assert d.get_block("block_0002").expected_text=="Beta"
    assert d.get_block("abc") is None and d.get_page(99) is None
    assert d.get_page(3).expected_text=="Gamma"
    p=d.required_phrases[0]
    assert p.character_count==5 and p.is_page_specific
    assert not RequiredPhrase(text="Alpha",category="skill").is_page_specific
    assert ExpectedWarning(code="empty_page",page_number=2).is_page_specific
    assert not ExpectedWarning(code="low_text_density").is_page_specific

def test_unknown_text_properties_and_restrictions():
    d=DocumentGroundTruth.model_validate(failure())
    assert d.character_count is None and d.word_count is None and not d.has_known_text
    assert not d.has_text and not d.is_expected_to_succeed
    assert_invalid(failure(required_phrases=[{"text":"Python","category":"skill"}]),"known document reference text")

@pytest.mark.parametrize("data,reason", [
    (doc(pages=[{"page_number":2,"expected_text":"Alpha Beta"}]), "numbered consecutively"),
    (doc(expected_text=None), "Document expected text must be provided"),
    (doc(expected_text="Mismatch"), "concatenated page texts"),
    (doc(reading_order=[block(),block()]), "block IDs must be unique"),
    (doc(reading_order=[block(page=2)]), "unknown page"),
    (doc(reading_order=[block(text="Beta",start=100)]), "page boundaries"),
    (doc(reading_order=[block(text="Bravo")]), "page text span"),
    (doc(reading_order=[block(),block("block_0002","lpha",1)]), "not overlap"),
    (doc(reading_order=[block()],alternative_reading_orders=[{"block_ids":["block_0002"]}]), "exactly the primary"),
    (doc(reading_order=[block(),block("block_0002","Beta",6)],alternative_reading_orders=[{"block_ids":["block_0001"]}]), "exactly the primary"),
    (doc(reading_order=[block()],alternative_reading_orders=[{"block_ids":["block_0001"]}]), "distinct"),
    (doc(required_phrases=[{"text":"Alpha","category":"skill","page_number":2}]), "unknown page"),
    (doc((),expected_text=None), "known reference text"),
    (doc((" ",)), "non-empty reference text"),
    (doc(tuple("a" for _ in range(MAX_PDF_PAGES+1))), "page limit"),
    (doc(("a"*(MAX_EXTRACTED_TEXT_LENGTH+1),)), "text length limit"),
])
def test_document_invariants(data,reason):
    assert_invalid(deepcopy(data),reason)

def test_internal_defensive_empty_guards():
    assert not _is_word_character("")
    assert _count_whole_phrase_occurrences("anything","")==0
    p=RequiredPhrase.model_construct(text="",category="skill")
    assert count_phrase_occurrences("anything",p)==0
