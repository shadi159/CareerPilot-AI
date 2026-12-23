"""Synthetic DOCX extraction tests requiring no document files."""
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
import pytest

from app.services.extraction.docx_extractor import extract_docx_text
from app.services.extraction import (
    InvalidDocumentError, ExtractionLimitExceededError, NoExtractableTextError,
)


def save(document):
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_body_table_and_multilingual_order():
    doc=Document()
    doc.add_paragraph("מהנדס תוכנה")
    table=doc.add_table(rows=2, cols=2)
    table.cell(0,0).text="Python"
    table.cell(0,1).text="React"
    table.cell(1,0).merge(table.cell(1,1)).text="FastAPI"
    doc.add_paragraph("Projects")
    result=extract_docx_text(save(doc))
    assert result.text=="מהנדס תוכנה\nPython\nReact\nFastAPI\nProjects"
    assert result.document_type=="docx" and result.page_count is None and result.pages==()
    assert result.processing_time_ms>=0


def test_headers_and_footers():
    doc=Document()
    doc.sections[0].header.paragraphs[0].text="Example Candidate"
    doc.sections[0].footer.paragraphs[0].text="Footer"
    doc.add_paragraph("Backend")
    assert extract_docx_text(save(doc)).text=="Example Candidate\nBackend\nFooter"


@pytest.mark.parametrize("data",[None,b"",b"not-docx",b"PK\x03\x04invalid",bytearray(b"abc")])
def test_invalid_docx(data):
    with pytest.raises(InvalidDocumentError):
        extract_docx_text(data)


def test_empty_docx():
    with pytest.raises(NoExtractableTextError):
        extract_docx_text(save(Document()))


def test_file_size():
    with patch("app.services.extraction.docx_extractor.MAX_FILE_SIZE",1):
        with pytest.raises(ExtractionLimitExceededError):
            extract_docx_text(b"xx")


def test_character_limit():
    doc=Document()
    doc.add_paragraph("long text")
    with patch("app.services.extraction.docx_extractor.MAX_EXTRACTED_TEXT_LENGTH",4):
        with pytest.raises(ExtractionLimitExceededError):
            extract_docx_text(save(doc))


def test_archive_limits():
    b=BytesIO()
    with ZipFile(b,"w") as z:
        z.writestr("word/document.xml","x"*100)
    with patch("app.services.file_validation_service.MAX_DOCX_UNCOMPRESSED_SIZE",10):
        with pytest.raises(ExtractionLimitExceededError):
            extract_docx_text(b.getvalue())


def test_dispatch():
    from app.services.extraction import extract_document
    doc=Document()
    doc.add_paragraph("Hello")
    assert extract_document(save(doc),"docx").text=="Hello"
    with pytest.raises(InvalidDocumentError):
        extract_document(b"x","txt")
