
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

import pymupdf
from docx import Document

from app.schemas import ResumeBase


from app.core.constants import MAX_FILE_SIZE
MAX_DOCX_UNCOMPRESSED_SIZE = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 1000

ALLOWED_MIME_TYPES = {
    "pdf": "application/pdf",
    "docx": (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    ),
}


class FileValidationError(Exception):
    """Raised when an uploaded file is invalid."""

    pass


class FileTooLargeError(FileValidationError):
    """Raised when a file exceeds the size limit."""

    pass


class UnsupportedFileTypeError(FileValidationError):
    """Raised when a file type is not supported."""

    pass


def sanitize_filename(filename: str | None) -> str:
    """Return a safe filename for display and download."""

    if not filename:
        raise FileValidationError("Filename is required")

    filename = filename.replace("\\", "/")
    filename = PurePosixPath(filename).name.strip()

    if not filename or filename in {".", ".."}:
        raise FileValidationError("Invalid filename")

    if len(filename) > 255:
        raise FileValidationError("Filename is too long")

    if any(
        ord(char) < 32 or ord(char) == 127
        for char in filename
    ):
        raise FileValidationError(
            "Filename contains invalid characters"
        )

    return filename


def validate_file_size(file_content: bytes) -> None:
    """Validate the uploaded file size."""

    if not file_content:
        raise FileValidationError("File is empty")

    if len(file_content) > MAX_FILE_SIZE:
        raise FileTooLargeError(
            "File size exceeds the 10 MiB limit"
        )


def validate_pdf(file_content: bytes) -> None:
    """Validate PDF signature and document structure."""

    if not file_content.startswith(b"%PDF-"):
        raise FileValidationError("Invalid PDF signature")

    try:
        with pymupdf.open(
            stream=file_content,
            filetype="pdf",
        ) as document:

            if not document.is_pdf:
                raise FileValidationError(
                    "Invalid PDF document"
                )

            if document.needs_pass or document.is_encrypted:
                raise FileValidationError(
                    "Password-protected PDFs are not supported"
                )

            if document.is_repaired:
                raise FileValidationError(
                    "Corrupted PDF document"
                )

            if document.page_count == 0:
                raise FileValidationError(
                    "PDF document has no pages"
                )

    except FileValidationError:
        raise

    except Exception as exc:
        raise FileValidationError(
            "Invalid or corrupted PDF document"
        ) from exc


def validate_docx(file_content: bytes) -> None:
    """Validate DOCX archive and document structure."""

    if not file_content.startswith(b"PK\x03\x04"):
        raise FileValidationError("Invalid DOCX signature")

    try:
        with ZipFile(BytesIO(file_content)) as archive:
            entries = archive.infolist()

            if len(entries) > MAX_DOCX_ENTRIES:
                raise FileValidationError(
                    "DOCX contains too many archive entries"
                )

            total_size = sum(
                entry.file_size for entry in entries
            )

            if total_size > MAX_DOCX_UNCOMPRESSED_SIZE:
                raise FileValidationError(
                    "DOCX uncompressed size exceeds the limit"
                )

            names = archive.namelist()

            if len(names) != len(set(names)):
                raise FileValidationError(
                    "DOCX contains duplicate archive entries"
                )

            if any(
                entry.flag_bits & 0x1
                for entry in entries
            ):
                raise FileValidationError(
                    "Encrypted DOCX files are not supported"
                )

            required_entries = {
                "[Content_Types].xml",
                "_rels/.rels",
                "word/document.xml",
            }

            if not required_entries.issubset(names):
                raise FileValidationError(
                    "Invalid DOCX document structure"
                )

            if any(
                name.lower().endswith("vbaproject.bin")
                for name in names
            ):
                raise FileValidationError(
                    "Macro-enabled documents are not supported"
                )

            if archive.testzip() is not None:
                raise FileValidationError(
                    "Corrupted DOCX archive"
                )

        Document(BytesIO(file_content))

    except FileValidationError:
        raise

    except Exception as exc:
        raise FileValidationError(
            "Invalid or corrupted DOCX document"
        ) from exc


def validate_resume_file(
    filename: str | None,
    content_type: str | None,
    file_content: bytes,
) -> ResumeBase:
    """Validate an uploaded resume and return its metadata."""

    safe_filename = sanitize_filename(filename)

    extension = (
        PurePosixPath(safe_filename)
        .suffix.lower()
        .lstrip(".")
    )

    if extension not in ALLOWED_MIME_TYPES:
        raise UnsupportedFileTypeError(
            "Only PDF and DOCX files are supported"
        )

    validate_file_size(file_content)

    expected_mime_type = ALLOWED_MIME_TYPES[extension]

    normalized_content_type = (
        (content_type or "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if normalized_content_type not in {
        "",
        "application/octet-stream",
        expected_mime_type,
    }:
        raise UnsupportedFileTypeError(
            "File MIME type does not match its extension"
        )

    if extension == "pdf":
        validate_pdf(file_content)

    elif extension == "docx":
        validate_docx(file_content)

    return ResumeBase(
        original_filename=safe_filename,
        file_extension=extension,
        mime_type=expected_mime_type,
        file_size=len(file_content),
    )
