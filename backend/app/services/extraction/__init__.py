
from app.services.extraction.contracts import (
    DocumentType,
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

from app.services.extraction.pdf_extractor import (
    extract_pdf_text,
)

from app.services.extraction.docx_extractor import extract_docx_text


def extract_document(file_content: bytes, document_type: str) -> ExtractionResult:
    """Dispatch to the supported local text extractor."""
    if document_type == "pdf":
        return extract_pdf_text(file_content)
    if document_type == "docx":
        return extract_docx_text(file_content)
    raise InvalidDocumentError("Unsupported document type.")


__all__ = [
    "DocumentType",
    "ExtractedPage",
    "ExtractionResult",
    "ExtractionWarning",
    "extract_docx_text",
    "extract_document",
    "ExtractionError",
    "InvalidDocumentError",
    "EncryptedDocumentError",
    "NoExtractableTextError",
    "ExtractionLimitExceededError",
    "extract_pdf_text",
]
