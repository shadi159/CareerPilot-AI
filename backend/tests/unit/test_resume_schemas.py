
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import Resume
from app.schemas import (
    ResumeBase,
    ResumeResponse,
    ResumeListResponse,
)


MAX_FILE_SIZE = 10 * 1024 * 1024

PDF_MIME_TYPE = "application/pdf"

DOCX_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument"
    ".wordprocessingml.document"
)


@pytest.fixture
def valid_metadata():
    return {
        "original_filename": "resume.pdf",
        "file_extension": "pdf",
        "mime_type": PDF_MIME_TYPE,
        "file_size": 1024,
    }


@pytest.fixture
def resume_model():
    now = datetime.now(timezone.utc)

    return Resume(
        id=uuid4(),
        user_id=uuid4(),
        original_filename="resume.pdf",
        file_content=b"test resume content",
        file_extension="pdf",
        mime_type=PDF_MIME_TYPE,
        file_size=len(b"test resume content"),
        created_at=now,
        updated_at=now,
    )


def test_valid_pdf_metadata(valid_metadata):
    resume = ResumeBase(**valid_metadata)

    assert resume.original_filename == "resume.pdf"
    assert resume.file_extension == "pdf"
    assert resume.mime_type == PDF_MIME_TYPE
    assert resume.file_size == 1024


def test_valid_docx_metadata():
    resume = ResumeBase(
        original_filename="resume.docx",
        file_extension="docx",
        mime_type=DOCX_MIME_TYPE,
        file_size=2048,
    )

    assert resume.file_extension == "docx"
    assert resume.mime_type == DOCX_MIME_TYPE
    assert resume.file_size == 2048


@pytest.mark.parametrize(
    "filename",
    ["", "a" * 256],
)
def test_invalid_filename(valid_metadata, filename):
    valid_metadata["original_filename"] = filename

    with pytest.raises(ValidationError):
        ResumeBase(**valid_metadata)


def test_invalid_extension(valid_metadata):
    valid_metadata["file_extension"] = "exe"

    with pytest.raises(ValidationError):
        ResumeBase(**valid_metadata)


def test_invalid_mime_type(valid_metadata):
    valid_metadata["mime_type"] = "text/plain"

    with pytest.raises(ValidationError):
        ResumeBase(**valid_metadata)


@pytest.mark.parametrize(
    "file_size",
    [0, -1, MAX_FILE_SIZE + 1],
)
def test_invalid_file_size(valid_metadata, file_size):
    valid_metadata["file_size"] = file_size

    with pytest.raises(ValidationError):
        ResumeBase(**valid_metadata)


@pytest.mark.parametrize(
    "file_size",
    [1, MAX_FILE_SIZE],
)
def test_valid_file_size_boundary(
    valid_metadata,
    file_size,
):
    valid_metadata["file_size"] = file_size

    resume = ResumeBase(**valid_metadata)

    assert resume.file_size == file_size


def test_resume_response_from_orm(resume_model):
    response = ResumeResponse.model_validate(
        resume_model
    )

    assert response.id == resume_model.id
    assert (
        response.original_filename
        == resume_model.original_filename
    )
    assert response.file_size == resume_model.file_size
    assert response.created_at == resume_model.created_at
    assert response.updated_at == resume_model.updated_at


def test_resume_response_excludes_sensitive_fields(
    resume_model,
):
    response = ResumeResponse.model_validate(
        resume_model
    )

    data = response.model_dump()

    assert "file_content" not in data
    assert "user_id" not in data
    assert "password_hash" not in data

    assert set(data.keys()) == {
        "id",
        "original_filename",
        "file_extension",
        "mime_type",
        "file_size",
        "created_at",
        "updated_at",
    }


def test_empty_resume_list():
    response = ResumeListResponse(
        items=[],
        total=0,
    )

    assert response.items == []
    assert response.total == 0


def test_populated_resume_list(resume_model):
    resume = ResumeResponse.model_validate(
        resume_model
    )

    response = ResumeListResponse(
        items=[resume],
        total=1,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert response.items[0].id == resume_model.id


def test_negative_resume_list_total():
    with pytest.raises(ValidationError):
        ResumeListResponse(
            items=[],
            total=-1,
        )
