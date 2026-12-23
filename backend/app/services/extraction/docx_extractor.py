"""Bounded, local extraction of DOCX body, table, header and footer text."""
from io import BytesIO
from time import perf_counter

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.core.constants import MAX_FILE_SIZE, MAX_EXTRACTED_TEXT_LENGTH
from app.services.file_validation_service import validate_docx, FileValidationError
from .contracts import ExtractionResult
from .exceptions import (
    ExtractionLimitExceededError, InvalidDocumentError, NoExtractableTextError,
)


def _iter_text(container):
    """Yield paragraphs and table cells in their actual document order."""
    for item in container.iter_inner_content():
        if isinstance(item, Paragraph):
            text = item.text.replace("\x00", "").strip()
            if text:
                yield text
        elif isinstance(item, Table):
            seen_cells = set()
            for row in item.rows:
                for cell in row.cells:
                    # Merged cells can appear repeatedly in row.cells.
                    if cell._tc in seen_cells:
                        continue
                    seen_cells.add(cell._tc)
                    yield from _iter_text(cell)


def _header_footer_sections(document, which):
    seen_parts = set()
    for section in document.sections:
        for attr in (which, f"first_page_{which}", f"even_page_{which}"):
            item = getattr(section, attr)
            if item.is_linked_to_previous:
                continue
            part = item.part
            if part in seen_parts:
                continue
            seen_parts.add(part)
            yield from _iter_text(item)


def extract_docx_text(file_content: bytes) -> ExtractionResult:
    """Extract text from DOCX bytes without files or external services.

    DOCX does not expose stable rendered page boundaries, so page metadata
    is intentionally unavailable (not approximated).
    """
    started = perf_counter()
    if not isinstance(file_content, bytes) or not file_content:
        raise InvalidDocumentError("DOCX content must be non-empty bytes.")
    if len(file_content) > MAX_FILE_SIZE:
        raise ExtractionLimitExceededError("The DOCX exceeds the maximum file size.")
    try:
        validate_docx(file_content)
        document = Document(BytesIO(file_content))
        parts = []
        length = 0
        for texts in (_header_footer_sections(document, "header"), _iter_text(document),
                      _header_footer_sections(document, "footer")):
            for text in texts:
                length += len(text) + bool(parts)
                if length > MAX_EXTRACTED_TEXT_LENGTH:
                    raise ExtractionLimitExceededError("The extracted text exceeds the maximum character limit.")
                parts.append(text)
    except FileValidationError as exc:
        if "limit" in str(exc) or "too many" in str(exc):
            raise ExtractionLimitExceededError("DOCX archive resource limit exceeded.") from None
        raise InvalidDocumentError("Invalid or unreadable DOCX document.") from None
    except ExtractionLimitExceededError:
        raise
    except Exception:
        raise InvalidDocumentError("Failed to extract text from the DOCX.") from None
    text = "\n".join(parts)
    if not text.strip():
        raise NoExtractableTextError()
    return ExtractionResult(
        document_type="docx", text=text,
        processing_time_ms=int((perf_counter()-started)*1000),
    )
