
from collections import Counter
from time import perf_counter

import pymupdf
import re

from app.core.constants import (
    MAX_FILE_SIZE,
    MAX_PDF_PAGES,
    MAX_EXTRACTED_TEXT_LENGTH,
    PDF_PAGE_SEPARATOR,
)

from app.services.extraction.contracts import (
    ExtractedPage,
    ExtractionResult,
    ExtractionWarning,
)

from app.services.extraction.exceptions import (
    ExtractionError,
    InvalidDocumentError,
    EncryptedDocumentError,
    NoExtractableTextError,
    ExtractionLimitExceededError,
)

from app.services.extraction.pdf_layout import (
    TextBlock, reconstruct_columns, text_quality_warnings,
)

HEBREW_LETTER_PATTERN = re.compile(
    r"[\u05D0-\u05EA]"
)


def _contains_hebrew(text: str) -> bool:
    """Check whether text contains Hebrew letters."""

    return HEBREW_LETTER_PATTERN.search(text) is not None


def _extract_page_text(page: pymupdf.Page) -> str:
    """Extract text using a script-aware strategy."""

    original_text = page.get_text(
        "text",
        sort=False,
    )

    if not original_text.strip():
        return ""

    if _contains_hebrew(original_text):
        selected_text = original_text

    else:
        selected_text = page.get_text(
            "text",
            sort=True,
        )

    return selected_text.replace("\x00", "").strip()

def _validate_pdf_input(file_content: bytes) -> None:
    """Validate PDF input before opening the document."""

    if not isinstance(file_content, bytes):
        raise InvalidDocumentError(
            "PDF content must be provided as bytes."
        )

    if not file_content:
        raise InvalidDocumentError(
            "PDF content is empty."
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise ExtractionLimitExceededError(
            "The PDF exceeds the maximum file size."
        )

    if not file_content.startswith(b"%PDF-"):
        raise InvalidDocumentError(
            "The document does not have a valid PDF signature."
        )


def _validate_pdf_document(
    document: pymupdf.Document,
) -> None:
    """Validate the opened PDF document."""

    if not document.is_pdf:
        raise InvalidDocumentError()

    if document.needs_pass or document.is_encrypted:
        raise EncryptedDocumentError()

    if document.is_repaired:
        raise InvalidDocumentError(
            "Damaged PDF documents are not supported."
        )

    if document.page_count == 0:
        raise InvalidDocumentError(
            "The PDF contains no pages."
        )

    if document.page_count > MAX_PDF_PAGES:
        raise ExtractionLimitExceededError(
            "The PDF exceeds the maximum page count."
        )


def extract_pdf_text(
    file_content: bytes,
) -> ExtractionResult:
    """Extract text and page metadata from PDF bytes."""

    started_at = perf_counter()

    _validate_pdf_input(file_content)

    extracted_pages: list[ExtractedPage] = []
    text_parts: list[str] = []

    current_offset = 0
    warnings: list[ExtractionWarning] = []

    try:
        with pymupdf.open(
            stream=file_content,
            filetype="pdf",
        ) as document:

            _validate_pdf_document(document)

            page_count = document.page_count

            for page_index in range(page_count):

                page = document.load_page(page_index)

                page_text = _extract_page_text(page)
                # A MuPDF block can combine the same row from two columns.
                # Use its constituent text lines as the geometric units.
                blocks = []
                for block in page.get_text(
                    "dict", sort=False, flags=(
                        pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
                    )
                )["blocks"]:
                    if block["type"] != 0:
                        continue
                    for line in block["lines"]:
                        line_text = "".join(span["text"] for span in line["spans"])
                        if line_text.strip():
                            blocks.append(TextBlock(*line["bbox"], line_text))
                candidate, layout_warnings = reconstruct_columns(blocks, page.rect.width)
                # A geometry-based order is accepted only when it preserves
                # the same non-whitespace characters as the baseline.
                if candidate is not None:
                    if Counter("".join(candidate.split())) == Counter("".join(page_text.split())):
                        page_text = candidate
                    else:
                        layout_warnings = ("complex_layout", "ambiguous_reading_order")
                if page.rotation:
                    layout_warnings += ("rotated_text",)
                for code in dict.fromkeys(layout_warnings + text_quality_warnings(page_text)):
                    warnings.append(ExtractionWarning(code, page_index + 1))

                if page_index > 0:
                    current_offset += len(
                        PDF_PAGE_SEPARATOR
                    )

                start_offset = current_offset

                end_offset = (
                    start_offset + len(page_text)
                )

                if end_offset > MAX_EXTRACTED_TEXT_LENGTH:
                    raise ExtractionLimitExceededError(
                        "The extracted text exceeds "
                        "the maximum character limit."
                    )

                extracted_pages.append(
                    ExtractedPage(
                        page_number=page_index + 1,
                        text=page_text,
                        start_offset=start_offset,
                        end_offset=end_offset,
                    )
                )

                text_parts.append(page_text)

                current_offset = end_offset

    except ExtractionError:
        raise

    except Exception:
        raise InvalidDocumentError(
            "Failed to extract text from the PDF."
        ) from None

    full_text = PDF_PAGE_SEPARATOR.join(text_parts)

    if not full_text.strip():
        raise NoExtractableTextError()

    processing_time_ms = int(
        (perf_counter() - started_at) * 1000
    )

    return ExtractionResult(
        document_type="pdf",
        text=full_text,
        processing_time_ms=processing_time_ms,
        page_count=page_count,
        pages=tuple(extracted_pages),
        warnings=tuple(warnings),
    )
