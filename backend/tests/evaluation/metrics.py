"""Language-neutral extraction metrics; reference text is never modified."""
from dataclasses import dataclass

from rapidfuzz.distance import Levenshtein

from app.services.extraction import ExtractionError, ExtractionResult, extract_pdf_text
from .ground_truth_schema import (
    DocumentGroundTruth, ExpectedExtractionStatus, count_phrase_occurrences,
    count_phrase_occurrences_on_pages,
)


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    status_matches: bool
    error_code_matches: bool
    warning_matches: bool
    character_error_rate: float | None
    word_error_rate: float | None
    required_phrase_recall: float | None
    reading_order_matches: bool | None
    page_count_matches: bool | None
    processing_time_ms: int | None


def _error_rate(reference, extracted) -> float | None:
    if len(reference) == 0:
        return 0.0 if len(extracted) == 0 else None
    return Levenshtein.distance(reference, extracted) / len(reference)


def _phrase_recall(truth: DocumentGroundTruth, result: ExtractionResult) -> float | None:
    if not truth.required_phrases:
        return None
    expected = found = 0
    for phrase in truth.required_phrases:
        if phrase.page_number is not None:
            page = result.get_page(phrase.page_number)
            count = count_phrase_occurrences(page.text, phrase) if page else 0
        elif result.pages:
            count = count_phrase_occurrences_on_pages((p.text for p in result.pages), phrase)
        else:
            count = count_phrase_occurrences(result.text, phrase)
        expected += phrase.min_occurrences
        found += min(phrase.min_occurrences, count)
    return found / expected


def _reading_order(truth: DocumentGroundTruth, result: ExtractionResult) -> bool | None:
    if not truth.reading_order:
        return None
    positions = []
    used = set()
    for block in truth.reading_order:
        page = result.get_page(block.page_number)
        if not page:
            return False
        # Match exact text spans without counting one occurrence for two blocks.
        offset = page.text.find(block.expected_text)
        while offset != -1 and (block.page_number, offset) in used:
            offset = page.text.find(block.expected_text, offset + 1)
        if offset == -1:
            return False
        used.add((block.page_number, offset))
        positions.append((page.start_offset + offset, block.block_id))
    actual = tuple(b for _, b in sorted(positions))
    allowed = {tuple(b.block_id for b in truth.reading_order)}
    allowed.update(order.block_ids for order in truth.alternative_reading_orders)
    return actual in allowed


def evaluate_pdf(content: bytes, truth: DocumentGroundTruth) -> EvaluationMetrics:
    try:
        result = extract_pdf_text(content)
    except ExtractionError as exc:
        expected = truth.expected_outcome
        return EvaluationMetrics(
            expected.status == ExpectedExtractionStatus.FAILURE,
            expected.error_code == exc.code, not expected.warnings,
            None, None, None, None, None, None,
        )
    # The baseline extractor has no structured warnings yet, so infer only
    # directly observable empty pages and replacement characters.
    warnings = {("empty_page", number) for number in result.empty_page_numbers}
    warnings.update(("replacement_characters", p.page_number) for p in result.pages if "\ufffd" in p.text)
    warnings.update((w.code, w.page_number) for w in getattr(result, "warnings", ()))
    expected = truth.expected_outcome
    expected_status=(ExpectedExtractionStatus.SUCCESS_WITH_WARNINGS if warnings
                     else ExpectedExtractionStatus.SUCCESS)
    reference = truth.expected_text
    return EvaluationMetrics(
        expected.status == expected_status,
        expected.error_code is None,
        warnings == {(w.code.value, w.page_number) for w in expected.warnings},
        _error_rate(reference, result.text) if reference is not None else None,
        _error_rate(reference.split(), result.text.split()) if reference is not None else None,
        _phrase_recall(truth,result),
        _reading_order(truth,result),
        truth.page_count == result.page_count if truth.pages else None,
        result.processing_time_ms,
    )
