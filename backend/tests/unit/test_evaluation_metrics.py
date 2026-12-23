import pymupdf

from app.core.constants import PDF_PAGE_SEPARATOR
from evaluation.ground_truth_schema import DocumentGroundTruth
from evaluation.metrics import evaluate_pdf, _error_rate


def pdf(texts):
    with pymupdf.open() as doc:
        for text in texts:
            page=doc.new_page()
            if text:
                page.insert_text((50, 50), text)
        return doc.tobytes()


def truth(texts, **kwargs):
    return DocumentGroundTruth.model_validate({
        "document_id": "pdf_0001", "expected_text": PDF_PAGE_SEPARATOR.join(texts),
        "pages": [{"page_number": i, "expected_text": t} for i, t in enumerate(texts, 1)],
        "expected_outcome": {"status": "success"}, **kwargs,
    })


def test_perfect_matches():
    t=truth(("Python", "React"), required_phrases=[{"text":"Python","category":"skill"},
        {"text":"React","category":"skill","page_number":2}])
    metrics=evaluate_pdf(pdf(("Python","React")), t)
    assert metrics.status_matches and metrics.warning_matches and metrics.page_count_matches
    assert metrics.character_error_rate==metrics.word_error_rate==0
    assert metrics.required_phrase_recall==1


def test_missing_matching_keyword_is_not_false_positive():
    t=truth(("Java", "Software Engineer"), required_phrases=[
        {"text":"Java","category":"skill"},
        {"text":"Software Engineer","category":"skill","matching_mode":"normalized"}])
    metrics=evaluate_pdf(pdf(("JavaScript Software","Engineer")), t)
    assert metrics.required_phrase_recall==0
    assert metrics.character_error_rate>0


def test_error_rate_empty_reference():
    assert _error_rate("", "")==0
    assert _error_rate("", "unexpected") is None


def test_failure_case():
    t=truth((), expected_text=None, expected_outcome={"status":"failure","error_code":"TEXT_EXTRACTION_FAILED"})
    m=evaluate_pdf(b"not a PDF", t)
    assert m.status_matches and m.error_code_matches and m.character_error_rate is None


def test_empty_page_warning():
    t=truth(("Python",""), expected_outcome={"status":"success_with_warnings","warnings":[{"code":"empty_page","page_number":2}]})
    m=evaluate_pdf(pdf(("Python","")),t)
    assert m.status_matches and m.warning_matches


def test_reading_order_alternatives():
    t=truth(("Python React",), reading_order=[
        {"block_id":"block_0001","page_number":1,"block_type":"paragraph","expected_text":"Python","start_offset":0,"end_offset":6},
        {"block_id":"block_0002","page_number":1,"block_type":"paragraph","expected_text":"React","start_offset":7,"end_offset":12},
    ],alternative_reading_orders=[{"block_ids":["block_0002","block_0001"]}])
    assert evaluate_pdf(pdf(("React Python",)),t).reading_order_matches
    assert not evaluate_pdf(pdf(("React Java",)),t).reading_order_matches
