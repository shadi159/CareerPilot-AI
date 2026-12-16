
from dataclasses import FrozenInstanceError

import pytest

from app.core.enums import AnalysisErrorCode

from app.services.extraction import (
    ExtractedPage,
    ExtractionResult,
    ExtractionError,
    InvalidDocumentError,
    EncryptedDocumentError,
    NoExtractableTextError,
    ExtractionLimitExceededError,
)


@pytest.fixture
def extraction_result():
    """Create a reusable multi-page extraction result."""

    return ExtractionResult(
        document_type="pdf",
        text="Python\n\nReact\n\n",
        processing_time_ms=10,
        page_count=3,
        pages=(
            ExtractedPage(1, "Python", 0, 6),
            ExtractedPage(2, "React", 8, 13),
            ExtractedPage(3, "", 15, 15),
        ),
    )


class TestExtractedPage:

    def test_character_count(self):
        page = ExtractedPage(1, "Python", 0, 6)

        assert page.character_count == 6

    def test_page_has_text(self):
        page = ExtractedPage(1, "Python", 0, 6)

        assert page.has_text

    def test_empty_page(self):
        page = ExtractedPage(1, "", 0, 0)

        assert not page.has_text
        assert page.character_count == 0

    def test_unicode_character_count(self):
        text = "\u05e9\u05dc\u05d5\u05dd"

        page = ExtractedPage(1, text, 0, 4)

        assert page.character_count == 4
        assert text[page.start_offset:page.end_offset] == text

    def test_page_is_immutable(self):
        page = ExtractedPage(1, "Python", 0, 6)

        with pytest.raises(FrozenInstanceError):
            page.text = "Modified"


class TestExtractionResult:

    def test_document_type(self, extraction_result):
        assert extraction_result.document_type == "pdf"

    def test_page_count(self, extraction_result):
        assert extraction_result.page_count == 3
        assert len(extraction_result.pages) == 3

    def test_character_count(self, extraction_result):
        assert extraction_result.character_count == 15

    def test_word_count(self, extraction_result):
        assert extraction_result.word_count == 2

    def test_document_has_text(self, extraction_result):
        assert extraction_result.has_text

    def test_empty_page_numbers(self, extraction_result):
        assert extraction_result.empty_page_numbers == (3,)

    def test_processing_time(self, extraction_result):
        assert extraction_result.processing_time_ms == 10

    def test_offset_integrity(self, extraction_result):
        for page in extraction_result.pages:
            assert (
                extraction_result.text[
                    page.start_offset:page.end_offset
                ]
                == page.text
            )

    def test_result_is_immutable(self, extraction_result):
        with pytest.raises(FrozenInstanceError):
            extraction_result.text = "Modified"


class TestPageLookup:

    @pytest.mark.parametrize(
        "page_number, expected_text",
        [
            (1, "Python"),
            (2, "React"),
            (3, ""),
        ],
    )
    def test_valid_page_lookup(
        self,
        extraction_result,
        page_number,
        expected_text,
    ):
        page = extraction_result.get_page(page_number)

        assert page is not None
        assert page.text == expected_text

    @pytest.mark.parametrize(
        "page_number",
        [-1, 0, 4, 100],
    )
    def test_invalid_page_lookup(
        self,
        extraction_result,
        page_number,
    ):
        assert extraction_result.get_page(page_number) is None

    @pytest.mark.parametrize(
        "offset, expected_page",
        [
            (0, 1),
            (5, 1),
            (8, 2),
            (12, 2),
        ],
    )
    def test_valid_offset_lookup(
        self,
        extraction_result,
        offset,
        expected_page,
    ):
        page = extraction_result.get_page_for_offset(offset)

        assert page is not None
        assert page.page_number == expected_page

    @pytest.mark.parametrize(
        "offset",
        [-1, 6, 7, 13, 14, 15, 1000],
    )
    def test_invalid_offset_lookup(
        self,
        extraction_result,
        offset,
    ):
        assert (
            extraction_result.get_page_for_offset(offset)
            is None
        )

    @pytest.mark.parametrize(
        "start, end, expected_page",
        [
            (0, 6, 1),
            (1, 4, 1),
            (8, 13, 2),
            (9, 11, 2),
        ],
    )
    def test_valid_span_lookup(
        self,
        extraction_result,
        start,
        end,
        expected_page,
    ):
        page = extraction_result.get_page_for_span(
            start,
            end,
        )

        assert page is not None
        assert page.page_number == expected_page

    @pytest.mark.parametrize(
        "start, end",
        [
            (0, 9),
            (5, 7),
            (6, 8),
            (3, 3),
            (5, 2),
            (-1, 3),
            (8, 16),
            (15, 15),
        ],
    )
    def test_invalid_span_lookup(
        self,
        extraction_result,
        start,
        end,
    ):
        assert (
            extraction_result.get_page_for_span(start, end)
            is None
        )


class TestDocxCompatibility:

    @pytest.fixture
    def docx_result(self):
        return ExtractionResult(
            document_type="docx",
            text="Python Developer",
            processing_time_ms=5,
        )

    def test_optional_page_count(self, docx_result):
        assert docx_result.page_count is None

    def test_optional_pages(self, docx_result):
        assert docx_result.pages == ()

    def test_word_count(self, docx_result):
        assert docx_result.word_count == 2

    def test_page_lookup(self, docx_result):
        assert docx_result.get_page(1) is None

    def test_offset_lookup(self, docx_result):
        assert docx_result.get_page_for_offset(0) is None

    def test_span_lookup(self, docx_result):
        assert docx_result.get_page_for_span(0, 6) is None


class TestExtractionExceptions:

    @pytest.mark.parametrize(
        "exception_type, expected_code",
        [
            (
                InvalidDocumentError,
                AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
            ),
            (
                EncryptedDocumentError,
                AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
            ),
            (
                NoExtractableTextError,
                AnalysisErrorCode.NO_EXTRACTABLE_TEXT,
            ),
            (
                ExtractionLimitExceededError,
                AnalysisErrorCode.TEXT_LIMIT_EXCEEDED,
            ),
        ],
    )
    def test_exception_contract(
        self,
        exception_type,
        expected_code,
    ):
        error = exception_type()

        assert isinstance(error, ExtractionError)
        assert error.code == expected_code
        assert error.message.strip()
