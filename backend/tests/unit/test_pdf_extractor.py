
import pymupdf
import pytest

from app.core.constants import PDF_PAGE_SEPARATOR
from app.core.enums import AnalysisErrorCode

from app.services.extraction import (
    ExtractionResult,
    ExtractedPage,
    extract_pdf_text,
    NoExtractableTextError,
)

from unittest.mock import Mock, call

from app.services.extraction.pdf_extractor import (
    _contains_hebrew,
    _extract_page_text,
)

from unittest.mock import patch

from app.core.constants import (
    MAX_FILE_SIZE,
    MAX_PDF_PAGES,
    MAX_EXTRACTED_TEXT_LENGTH,
)

from app.services.extraction import (
    InvalidDocumentError,
    EncryptedDocumentError,
    ExtractionLimitExceededError,
)

from app.services.extraction.pdf_extractor import (
    _validate_pdf_document,
)

@pytest.fixture
def pdf_factory():
    """Create synthetic PDF documents in memory."""

    def create_pdf(page_texts):
        with pymupdf.open() as document:

            for text in page_texts:
                page = document.new_page()

                if text:
                    page.insert_text(
                        (72, 72),
                        text,
                        fontsize=12,
                    )

            return document.tobytes()

    return create_pdf


class TestSinglePageExtraction:

    def test_returns_extraction_result(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        assert isinstance(result, ExtractionResult)

    def test_document_type(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        assert result.document_type == "pdf"

    @pytest.mark.parametrize(
        "text",
        [
            "Software Engineer",
            "Python Developer",
            "FastAPI and PostgreSQL",
            "Experience: 2023-2026",
            "Email: test@example.com",
        ],
    )
    def test_exact_text_extraction(
        self,
        pdf_factory,
        text,
    ):
        result = extract_pdf_text(
            pdf_factory([text])
        )

        assert result.text == text

    def test_page_count(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        assert result.page_count == 1
        assert len(result.pages) == 1

    def test_page_contract(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        page = result.pages[0]

        assert isinstance(page, ExtractedPage)
        assert page.page_number == 1
        assert page.text == "Python"

    def test_character_count(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Software Engineer"])
        )

        assert result.character_count == 17

    def test_word_count(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Software Engineer"])
        )

        assert result.word_count == 2

    def test_processing_time(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        assert result.processing_time_ms >= 0

    def test_document_has_text(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        assert result.has_text

    def test_single_page_offsets(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"])
        )

        page = result.pages[0]

        assert page.start_offset == 0
        assert page.end_offset == 6

        assert (
            result.text[
                page.start_offset:page.end_offset
            ]
            == page.text
        )


class TestMultiPageExtraction:

    @pytest.mark.parametrize(
        "page_count",
        [2, 3, 5, 10],
    )
    def test_page_count(
        self,
        pdf_factory,
        page_count,
    ):
        result = extract_pdf_text(
            pdf_factory(["Python"] * page_count)
        )

        assert result.page_count == page_count
        assert len(result.pages) == page_count

    def test_combined_text(self, pdf_factory):
        texts = ["Python", "React", "Docker"]

        result = extract_pdf_text(
            pdf_factory(texts)
        )

        assert result.text == PDF_PAGE_SEPARATOR.join(
            texts
        )

    def test_page_order(self, pdf_factory):
        texts = ["Python", "React", "Docker"]

        result = extract_pdf_text(
            pdf_factory(texts)
        )

        assert [page.text for page in result.pages] == texts

    def test_page_numbering(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "React", "Docker"])
        )

        assert tuple(
            page.page_number for page in result.pages
        ) == (1, 2, 3)

    def test_page_offsets(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "React", "Docker"])
        )

        expected_offsets = (
            (0, 6),
            (8, 13),
            (15, 21),
        )

        actual_offsets = tuple(
            (page.start_offset, page.end_offset)
            for page in result.pages
        )

        assert actual_offsets == expected_offsets

    def test_offset_integrity(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "React", "Docker"])
        )

        for page in result.pages:

            assert (
                result.text[
                    page.start_offset:page.end_offset
                ]
                == page.text
            )

    def test_character_count_includes_separators(
        self,
        pdf_factory,
    ):
        result = extract_pdf_text(
            pdf_factory(["Python", "React"])
        )

        assert result.character_count == 13

    def test_word_count(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory([
                "Software Engineer",
                "Python Developer",
            ])
        )

        assert result.word_count == 4

    def test_no_empty_pages(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "React"])
        )

        assert result.empty_page_numbers == ()

    def test_evidence_span_lookup(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "React", "Docker"])
        )

        start = result.text.index("React")
        end = start + len("React")

        page = result.get_page_for_span(start, end)

        assert page is not None
        assert page.page_number == 2
        assert page.text == "React"


class TestBlankPageHandling:

    @pytest.mark.parametrize(
        "page_texts, expected_empty_pages",
        [
            (["", "Python"], (1,)),
            (["Python", ""], (2,)),
            (["Python", "", "React"], (2,)),
            (["", "Python", "", "React", ""], (1, 3, 5)),
        ],
    )
    def test_blank_page_detection(
        self,
        pdf_factory,
        page_texts,
        expected_empty_pages,
    ):
        result = extract_pdf_text(
            pdf_factory(page_texts)
        )

        assert result.page_count == len(page_texts)

        assert (
            result.empty_page_numbers
            == expected_empty_pages
        )

    def test_blank_page_offsets(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "", "React"])
        )

        blank_page = result.pages[1]

        assert blank_page.text == ""

        assert (
            blank_page.start_offset
            == blank_page.end_offset
        )

    def test_blank_page_separators(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python", "", "React"])
        )

        assert result.text == "Python\n\n\n\nReact"

    def test_blank_page_offset_integrity(
        self,
        pdf_factory,
    ):
        result = extract_pdf_text(
            pdf_factory(["", "Python", "", "React", ""])
        )

        for page in result.pages:

            assert (
                result.text[
                    page.start_offset:page.end_offset
                ]
                == page.text
            )

    @pytest.mark.parametrize(
        "page_count",
        [1, 2, 5],
    )
    def test_textless_document_rejected(
        self,
        pdf_factory,
        page_count,
    ):
        with pytest.raises(
            NoExtractableTextError
        ) as exc_info:

            extract_pdf_text(
                pdf_factory([""] * page_count)
            )

        assert (
            exc_info.value.code
            == AnalysisErrorCode.NO_EXTRACTABLE_TEXT
        )


class TestExtractionConsistency:

    def test_repeated_extraction(self, pdf_factory):
        pdf_bytes = pdf_factory([
            "Python",
            "React",
            "Docker",
        ])

        first = extract_pdf_text(pdf_bytes)
        second = extract_pdf_text(pdf_bytes)

        assert first.text == second.text
        assert first.pages == second.pages
        assert first.page_count == second.page_count

    def test_input_bytes_unchanged(self, pdf_factory):
        pdf_bytes = pdf_factory(["Python"])
        original_bytes = bytes(pdf_bytes)

        extract_pdf_text(pdf_bytes)

        assert pdf_bytes == original_bytes

    def test_independent_documents(self, pdf_factory):
        first = extract_pdf_text(
            pdf_factory(["Python"])
        )

        second = extract_pdf_text(
            pdf_factory(["React", "Docker"])
        )

        assert first.text == "Python"
        assert first.page_count == 1

        assert second.text == "React\n\nDocker"
        assert second.page_count == 2

class TestHebrewDetection:

    @pytest.mark.parametrize(
        "text",
        [
            "שלום",
            "מהנדס תוכנה",
            "Python מפתח",
            "כישורים: React, FastAPI",
            "ש",
            "שָׁלוֹם",
        ],
    )
    def test_hebrew_detected(self, text):
        assert _contains_hebrew(text)

    @pytest.mark.parametrize(
        "text",
        [
            "",
            " ",
            "Python Developer",
            "123456",
            "2023-2026",
            "test@example.com",
            "Bonjour",
            "!@#$%",
        ],
    )
    def test_non_hebrew_text(self, text):
        assert not _contains_hebrew(text)


class TestMultilingualExtractionStrategy:

    @pytest.mark.parametrize(
        "text",
        [
            "מהנדס תוכנה",
            "בעל ניסיון בפיתוח תוכנה",
            "כישורים: Python, React",
            "דואר אלקטרוני: test@example.com",
            "ניסיון: 2023-2026",
        ],
    )
    def test_hebrew_preserves_original_order(self, text):
        page = Mock()

        page.get_text.return_value = text

        result = _extract_page_text(page)

        assert result == text

        page.get_text.assert_called_once_with(
            "text",
            sort=False,
        )

    def test_english_uses_sorted_extraction(self):
        page = Mock()

        page.get_text.side_effect = [
            "Developer Python",
            "Python Developer",
        ]

        result = _extract_page_text(page)

        assert result == "Python Developer"

        assert page.get_text.call_args_list == [
            call("text", sort=False),
            call("text", sort=True),
        ]

    def test_hebrew_word_order_regression(self):
        page = Mock()

        page.get_text.side_effect = [
            "מהנדס תוכנה",
            "תוכנה מהנדס",
        ]

        result = _extract_page_text(page)

        assert result == "מהנדס תוכנה"
        assert page.get_text.call_count == 1

    def test_mixed_text_preservation(self):
        page = Mock()

        text = "כישורים: Python, React, Docker"

        page.get_text.return_value = text

        assert _extract_page_text(page) == text

    def test_hebrew_whitespace_trimming(self):
        page = Mock()

        page.get_text.return_value = "  מהנדס תוכנה \n"

        assert _extract_page_text(page) == "מהנדס תוכנה"

    def test_hebrew_null_character_removal(self):
        page = Mock()

        page.get_text.return_value = "שלום\x00 עולם"

        result = _extract_page_text(page)

        assert result == "שלום עולם"
        assert "\x00" not in result



class TestRealMultilingualPDF:

    @pytest.fixture(scope="class")
    @classmethod
    def multilingual_result(cls):
        # Build a synthetic, non-personal PDF on every fresh clone.
        # MuPDF's HTML renderer uses its bundled fallback fonts and supports
        # directional runs; no local Word document or font asset is committed.
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_htmlbox(
                pymupdf.Rect(40, 40, 555, 760),
                """
                <div dir="rtl" style="font-family:sans-serif">
                מהנדס תוכנה<br>
                בעל ניסיון בפיתוח מערכות תוכנה<br>
                כישורים טכנולוגיים<br>
                כישורים: Python, React, FastAPI<br>
                ניסיון: 2023-2026<br>
                השכלה: תואר ראשון בהנדסת תוכנה
                </div>
                <div dir="ltr">
                Software Engineer<br>
                Python Developer<br>
                PostgreSQL and Docker<br>
                test@example.com
                </div>
                """,
            )
            content = document.tobytes()
        return extract_pdf_text(content)

    @pytest.mark.parametrize(
        "expected_text",
        [
            "מהנדס תוכנה",
            "בעל ניסיון בפיתוח מערכות תוכנה",
            "כישורים טכנולוגיים",
            "כישורים: Python, React, FastAPI",
            "ניסיון",
            "השכלה: תואר ראשון בהנדסת תוכנה",
            "Software Engineer",
            "Python Developer",
            "PostgreSQL and Docker",
            "test@example.com",
            "2023-2026",
        ],
    )
    def test_expected_text_preserved(
        self,
        multilingual_result,
        expected_text,
    ):
        assert expected_text in multilingual_result.text

    def test_page_count(self, multilingual_result):
        assert multilingual_result.page_count == 1

    def test_no_replacement_characters(
        self,
        multilingual_result,
    ):
        assert "\ufffd" not in multilingual_result.text

    def test_no_null_characters(
        self,
        multilingual_result,
    ):
        assert "\x00" not in multilingual_result.text

    def test_offset_integrity(self, multilingual_result):
        for page in multilingual_result.pages:
            assert (
                multilingual_result.text[
                    page.start_offset:page.end_offset
                ]
                == page.text
            )

    def test_hebrew_evidence_span(
        self,
        multilingual_result,
    ):
        expected = "מהנדס תוכנה"

        start = multilingual_result.text.index(expected)
        end = start + len(expected)

        page = multilingual_result.get_page_for_span(
            start,
            end,
        )

        assert page is not None
        assert page.page_number == 1
        assert multilingual_result.text[start:end] == expected

    def test_mixed_language_line_order(
        self,
        multilingual_result,
    ):
        lines = [
            line.strip()
            for line in multilingual_result.text.splitlines()
            if line.strip()
        ]

        assert lines.index("מהנדס תוכנה") < lines.index(
            "כישורים: Python, React, FastAPI"
        )

        assert lines.index(
            "כישורים: Python, React, FastAPI"
        ) < lines.index("Software Engineer")


class TestInvalidPDFInput:

    @pytest.mark.parametrize(
        "content",
        [
            None,
            "",
            "Not bytes",
            bytearray(b"%PDF-"),
            123,
            b"",
            b"Invalid PDF",
            b"%PDF-1.7\nCorrupted document",
        ],
    )
    def test_invalid_input_rejected(self, content):
        with pytest.raises(InvalidDocumentError) as exc_info:
            extract_pdf_text(content)

        assert (
            exc_info.value.code
            == AnalysisErrorCode.TEXT_EXTRACTION_FAILED
        )

    def test_non_pdf_document_rejected(self):
        document = Mock()
        document.is_pdf = False

        with pytest.raises(InvalidDocumentError):
            _validate_pdf_document(document)

    def test_repaired_document_rejected(self):
        document = Mock()
        document.is_pdf = True
        document.needs_pass = False
        document.is_encrypted = False
        document.is_repaired = True

        with pytest.raises(InvalidDocumentError):
            _validate_pdf_document(document)

    def test_zero_page_document_rejected(self):
        with pymupdf.open() as document:
            with pytest.raises(InvalidDocumentError):
                _validate_pdf_document(document)


class TestPDFResourceLimits:

    def test_oversized_file_rejected(self):
        content = (
            b"%PDF-"
            + b"x" * (MAX_FILE_SIZE - 4)
        )

        assert len(content) == MAX_FILE_SIZE + 1

        with pytest.raises(
            ExtractionLimitExceededError
        ) as exc_info:
            extract_pdf_text(content)

        assert (
            exc_info.value.code
            == AnalysisErrorCode.TEXT_LIMIT_EXCEEDED
        )

    def test_exact_page_limit_accepted(self, pdf_factory):
        result = extract_pdf_text(
            pdf_factory(["Python"] * MAX_PDF_PAGES)
        )

        assert result.page_count == MAX_PDF_PAGES

    def test_page_limit_exceeded(self, pdf_factory):
        content = pdf_factory(
            ["Python"] * (MAX_PDF_PAGES + 1)
        )

        with pytest.raises(ExtractionLimitExceededError):
            extract_pdf_text(content)

    def test_exact_text_limit_accepted(self, pdf_factory):
        with patch(
            "app.services.extraction.pdf_extractor._extract_page_text",
            return_value="x" * MAX_EXTRACTED_TEXT_LENGTH,
        ):
            result = extract_pdf_text(
                pdf_factory(["Python"])
            )

        assert (
            result.character_count
            == MAX_EXTRACTED_TEXT_LENGTH
        )

    def test_text_limit_exceeded(self, pdf_factory):
        with patch(
            "app.services.extraction.pdf_extractor._extract_page_text",
            return_value="x" * (MAX_EXTRACTED_TEXT_LENGTH + 1),
        ):
            with pytest.raises(ExtractionLimitExceededError):
                extract_pdf_text(
                    pdf_factory(["Python"])
                )

    def test_multi_page_exact_text_limit(self, pdf_factory):
        first_length = MAX_EXTRACTED_TEXT_LENGTH // 2

        second_length = (
            MAX_EXTRACTED_TEXT_LENGTH
            - first_length
            - len(PDF_PAGE_SEPARATOR)
        )

        with patch(
            "app.services.extraction.pdf_extractor._extract_page_text",
            side_effect=[
                "x" * first_length,
                "y" * second_length,
            ],
        ):
            result = extract_pdf_text(
                pdf_factory(["Python", "React"])
            )

        assert (
            result.character_count
            == MAX_EXTRACTED_TEXT_LENGTH
        )

        assert (
            result.pages[-1].end_offset
            == MAX_EXTRACTED_TEXT_LENGTH
        )

    def test_separators_included_in_limit(self, pdf_factory):
        first_length = MAX_EXTRACTED_TEXT_LENGTH // 2

        with patch(
            "app.services.extraction.pdf_extractor._extract_page_text",
            side_effect=[
                "x" * first_length,
                "y" * (
                    MAX_EXTRACTED_TEXT_LENGTH - first_length
                ),
            ],
        ):
            with pytest.raises(ExtractionLimitExceededError):
                extract_pdf_text(
                    pdf_factory(["Python", "React"])
                )


class TestPDFSecurity:

    def test_encrypted_pdf_rejected(self):
        with pymupdf.open() as document:
            page = document.new_page()

            page.insert_text(
                (72, 72),
                "Synthetic confidential document",
            )

            content = document.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="synthetic-owner-password",
                user_pw="synthetic-user-password",
            )

        with pytest.raises(
            EncryptedDocumentError
        ) as exc_info:
            extract_pdf_text(content)

        assert (
            exc_info.value.code
            == AnalysisErrorCode.TEXT_EXTRACTION_FAILED
        )

    def test_unexpected_parser_failure(self, pdf_factory):
        content = pdf_factory(["Python"])

        with patch(
            "app.services.extraction.pdf_extractor._extract_page_text",
            side_effect=RuntimeError(
                "SENSITIVE_SYNTHETIC_DATA"
            ),
        ):
            with pytest.raises(InvalidDocumentError) as exc_info:
                extract_pdf_text(content)

        assert (
            exc_info.value.code
            == AnalysisErrorCode.TEXT_EXTRACTION_FAILED
        )

        assert (
            "SENSITIVE_SYNTHETIC_DATA"
            not in exc_info.value.message
        )

        assert exc_info.value.__suppress_context__

    def test_null_character_removal(self):
        page = Mock()
        page.get_text.return_value = "Python\x00Developer"

        assert _extract_page_text(page) == "PythonDeveloper"

    def test_blank_page_optimization(self):
        page = Mock()
        page.get_text.return_value = " \n\t "

        assert _extract_page_text(page) == ""

        page.get_text.assert_called_once_with(
            "text",
            sort=False,
        )
