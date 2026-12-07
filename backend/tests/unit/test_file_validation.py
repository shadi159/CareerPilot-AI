
from io import BytesIO
from zipfile import ZipFile

import pymupdf
import pytest
from docx import Document

from app.services import file_validation_service as validation
from app.services.file_validation_service import (
    ALLOWED_MIME_TYPES,
    MAX_FILE_SIZE,
    FileTooLargeError,
    FileValidationError,
    UnsupportedFileTypeError,
    sanitize_filename,
    validate_file_size,
    validate_resume_file,
)
from unittest.mock import MagicMock
from types import SimpleNamespace

PDF_MIME = ALLOWED_MIME_TYPES["pdf"]
DOCX_MIME = ALLOWED_MIME_TYPES["docx"]


@pytest.fixture
def pdf_content():
    with pymupdf.open() as document:
        page = document.new_page()

        page.insert_text(
            (72, 72),
            "Software Engineer Resume",
        )

        return document.tobytes()


@pytest.fixture
def docx_content():
    document = Document()

    document.add_heading("Software Engineer", level=1)
    document.add_paragraph("Python, SQL, FastAPI")

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


# Valid Documents


def test_valid_pdf(pdf_content):
    metadata = validate_resume_file(
        "resume.pdf",
        PDF_MIME,
        pdf_content,
    )

    assert metadata.original_filename == "resume.pdf"
    assert metadata.file_extension == "pdf"
    assert metadata.mime_type == PDF_MIME
    assert metadata.file_size == len(pdf_content)


def test_valid_docx(docx_content):
    metadata = validate_resume_file(
        "resume.docx",
        DOCX_MIME,
        docx_content,
    )

    assert metadata.original_filename == "resume.docx"
    assert metadata.file_extension == "docx"
    assert metadata.mime_type == DOCX_MIME
    assert metadata.file_size == len(docx_content)


def test_uppercase_extension(pdf_content):
    metadata = validate_resume_file(
        "Resume.PDF",
        PDF_MIME,
        pdf_content,
    )

    assert metadata.file_extension == "pdf"
    assert metadata.original_filename == "Resume.PDF"


def test_generic_mime_type(pdf_content):
    metadata = validate_resume_file(
        "resume.pdf",
        "application/octet-stream",
        pdf_content,
    )

    assert metadata.mime_type == PDF_MIME


def test_hebrew_filename(pdf_content):
    filename = "קורות חיים.pdf"

    metadata = validate_resume_file(
        filename,
        PDF_MIME,
        pdf_content,
    )

    assert metadata.original_filename == filename


# Filename Validation


def test_unix_path_sanitization():
    assert sanitize_filename(
        "../../resume.pdf"
    ) == "resume.pdf"


def test_windows_path_sanitization():
    assert sanitize_filename(
        r"C:\Users\Test\resume.pdf"
    ) == "resume.pdf"


@pytest.mark.parametrize(
    "filename",
    [None, "", ".."],
)
def test_invalid_filename(filename):
    with pytest.raises(FileValidationError):
        sanitize_filename(filename)


def test_filename_too_long():
    filename = "a" * 256 + ".pdf"

    with pytest.raises(FileValidationError):
        sanitize_filename(filename)


def test_filename_control_characters():
    with pytest.raises(FileValidationError):
        sanitize_filename("resume\x00.pdf")


# File Size Validation


def test_empty_file():
    with pytest.raises(
        FileValidationError,
        match="File is empty",
    ):
        validate_file_size(b"")


def test_minimum_file_size():
    validate_file_size(b"a")


def test_maximum_file_size():
    validate_file_size(b"a" * MAX_FILE_SIZE)


def test_file_too_large():
    with pytest.raises(FileTooLargeError):
        validate_file_size(
            b"a" * (MAX_FILE_SIZE + 1)
        )


# Extension and MIME Validation


def test_unsupported_extension():
    with pytest.raises(UnsupportedFileTypeError):
        validate_resume_file(
            "resume.exe",
            "application/octet-stream",
            b"test content",
        )


def test_missing_extension():
    with pytest.raises(UnsupportedFileTypeError):
        validate_resume_file(
            "resume",
            PDF_MIME,
            b"test content",
        )


def test_mime_type_mismatch(pdf_content):
    with pytest.raises(UnsupportedFileTypeError):
        validate_resume_file(
            "resume.pdf",
            DOCX_MIME,
            pdf_content,
        )


# PDF Validation


def test_fake_pdf():
    with pytest.raises(
        FileValidationError,
        match="Invalid PDF signature",
    ):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            b"not a pdf document",
        )


def test_corrupted_pdf():
    with pytest.raises(FileValidationError):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            b"%PDF-1.7\nInvalid document",
        )


def test_password_protected_pdf():
    with pymupdf.open() as document:
        document.new_page()

        content = document.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw="OwnerPassword123!",
            user_pw="UserPassword123!",
        )

    with pytest.raises(
        FileValidationError,
        match="Password-protected",
    ):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            content,
        )


# DOCX Validation


def test_fake_docx():
    with pytest.raises(
        FileValidationError,
        match="Invalid DOCX signature",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            b"not a docx document",
        )


def test_corrupted_docx():
    with pytest.raises(FileValidationError):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            b"PK\x03\x04invalid archive",
        )


def test_zip_is_not_docx():
    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr("test.txt", "Test content")

    with pytest.raises(
        FileValidationError,
        match="Invalid DOCX document structure",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            buffer.getvalue(),
        )


def test_pdf_renamed_as_docx(pdf_content):
    with pytest.raises(FileValidationError):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            pdf_content,
        )


def test_docx_archive_entry_limit(
    docx_content,
    monkeypatch,
):
    monkeypatch.setattr(
        validation,
        "MAX_DOCX_ENTRIES",
        1,
    )

    with pytest.raises(
        FileValidationError,
        match="too many archive entries",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            docx_content,
        )


def test_docx_uncompressed_size_limit(
    docx_content,
    monkeypatch,
):
    monkeypatch.setattr(
        validation,
        "MAX_DOCX_UNCOMPRESSED_SIZE",
        1,
    )

    with pytest.raises(
        FileValidationError,
        match="uncompressed size exceeds",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            docx_content,
        )


def test_macro_enabled_docx(docx_content):
    buffer = BytesIO()

    with ZipFile(BytesIO(docx_content)) as source:
        with ZipFile(buffer, "w") as target:
            for entry in source.infolist():
                target.writestr(
                    entry,
                    source.read(entry),
                )

            target.writestr(
                "word/vbaProject.bin",
                b"dummy macro content",
            )

    with pytest.raises(
        FileValidationError,
        match="Macro-enabled",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            buffer.getvalue(),
        )


# Additional PDF Validation Tests


def test_pdf_invalid_document_type(
    monkeypatch,
    pdf_content,
):
    document = MagicMock()
    document.is_pdf = False

    context = MagicMock()
    context.__enter__.return_value = document

    monkeypatch.setattr(
        validation.pymupdf,
        "open",
        lambda *args, **kwargs: context,
    )

    with pytest.raises(
        FileValidationError,
        match="Invalid PDF document",
    ):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            pdf_content,
        )


def test_pdf_repaired_document(
    monkeypatch,
    pdf_content,
):
    document = MagicMock()
    document.is_pdf = True
    document.needs_pass = False
    document.is_encrypted = False
    document.is_repaired = True

    context = MagicMock()
    context.__enter__.return_value = document

    monkeypatch.setattr(
        validation.pymupdf,
        "open",
        lambda *args, **kwargs: context,
    )

    with pytest.raises(
        FileValidationError,
        match="Corrupted PDF document",
    ):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            pdf_content,
        )


def test_pdf_without_pages(
    monkeypatch,
    pdf_content,
):
    document = MagicMock()
    document.is_pdf = True
    document.needs_pass = False
    document.is_encrypted = False
    document.is_repaired = False
    document.page_count = 0

    context = MagicMock()
    context.__enter__.return_value = document

    monkeypatch.setattr(
        validation.pymupdf,
        "open",
        lambda *args, **kwargs: context,
    )

    with pytest.raises(
        FileValidationError,
        match="PDF document has no pages",
    ):
        validate_resume_file(
            "resume.pdf",
            PDF_MIME,
            pdf_content,
        )


# Additional DOCX Validation Tests


def test_docx_duplicate_entries(docx_content):
    buffer = BytesIO(docx_content)

    with ZipFile(buffer, mode="a") as archive:
        original_content = archive.read(
            "word/document.xml"
        )

        with pytest.warns(
            UserWarning,
            match="Duplicate name",
        ):
            archive.writestr(
                "word/document.xml",
                original_content,
            )

    with pytest.raises(
        FileValidationError,
        match="DOCX contains duplicate archive entries",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            buffer.getvalue(),
        )


def test_docx_encrypted_entries(
    monkeypatch,
    docx_content,
):
    archive = MagicMock()

    archive.infolist.return_value = [
        SimpleNamespace(
            file_size=100,
            flag_bits=0x1,
        )
    ]

    archive.namelist.return_value = [
        "word/document.xml"
    ]

    context = MagicMock()
    context.__enter__.return_value = archive

    monkeypatch.setattr(
        validation,
        "ZipFile",
        lambda *args, **kwargs: context,
    )

    with pytest.raises(
        FileValidationError,
        match="Encrypted DOCX files are not supported",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            docx_content,
        )


def test_docx_failed_integrity_check(
    monkeypatch,
    docx_content,
):
    monkeypatch.setattr(
        validation.ZipFile,
        "testzip",
        lambda self: "word/document.xml",
    )

    with pytest.raises(
        FileValidationError,
        match="Corrupted DOCX archive",
    ):
        validate_resume_file(
            "resume.docx",
            DOCX_MIME,
            docx_content,
        )
