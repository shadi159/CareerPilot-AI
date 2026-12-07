
from io import BytesIO
from uuid import UUID, uuid4
from hashlib import sha256
from urllib.parse import quote

import pymupdf
import pytest
from docx import Document
from sqlalchemy import select

from app.models import Resume, User
from app.services.file_validation_service import (
    ALLOWED_MIME_TYPES,
    MAX_FILE_SIZE,
)
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.api import resumes as resumes_api
from app.services.resume_service import (
    ResumeOwnerNotFoundError,
)

RESUMES_URL = "/api/v1/resumes"
AUTH_URL = "/api/v1/auth"

PDF_MIME = ALLOWED_MIME_TYPES["pdf"]
DOCX_MIME = ALLOWED_MIME_TYPES["docx"]

TEST_PASSWORD = "TestPassword123!"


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

    document.add_heading(
        "Software Engineer",
        level=1,
    )
    document.add_paragraph(
        "Python, SQL, FastAPI"
    )

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def create_authenticated_user(client):
    email = f"{uuid4().hex}@example.com"

    register_response = client.post(
        f"{AUTH_URL}/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": TEST_PASSWORD,
        },
    )

    assert register_response.status_code == 201

    login_response = client.post(
        f"{AUTH_URL}/login",
        json={
            "email": email,
            "password": TEST_PASSWORD,
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {
        "id": register_response.json()["id"],
        "email": email,
        "headers": {
            "Authorization": f"Bearer {token}",
        },
    }


@pytest.fixture
def authenticated_user(client):
    return create_authenticated_user(client)


@pytest.fixture
def second_user(client):
    return create_authenticated_user(client)


def upload_resume(
    client,
    headers,
    filename,
    file_content,
    mime_type,
):
    return client.post(
        RESUMES_URL,
        headers=headers,
        files={
            "file": (
                filename,
                file_content,
                mime_type,
            ),
        },
    )



# Upload API Tests


@pytest.mark.parametrize(
    "extension,mime_type,fixture_name",
    [
        ("pdf", PDF_MIME, "pdf_content"),
        ("docx", DOCX_MIME, "docx_content"),
    ],
)
def test_upload_valid_resume(
    client,
    db_session,
    authenticated_user,
    request,
    extension,
    mime_type,
    fixture_name,
):
    file_content = request.getfixturevalue(
        fixture_name
    )

    filename = f"resume.{extension}"

    response = upload_resume(
        client,
        authenticated_user["headers"],
        filename,
        file_content,
        mime_type,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["original_filename"] == filename
    assert data["file_extension"] == extension
    assert data["mime_type"] == mime_type
    assert data["file_size"] == len(file_content)

    assert set(data.keys()) == {
        "id",
        "original_filename",
        "file_extension",
        "mime_type",
        "file_size",
        "created_at",
        "updated_at",
    }

    statement = select(Resume).where(
        Resume.id == data["id"]
    )

    statement = select(Resume).where(
        Resume.id == UUID(data["id"])
    )

    resume = db_session.scalar(statement)

    assert resume is not None

    assert (
        str(resume.user_id)
        == authenticated_user["id"]
    )

    assert resume.file_content == file_content
    assert resume.file_size == len(file_content)


def test_upload_hebrew_filename(
    client,
    authenticated_user,
    pdf_content,
):
    filename = "קורות חיים.pdf"

    response = upload_resume(
        client,
        authenticated_user["headers"],
        filename,
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 201

    assert (
        response.json()["original_filename"]
        == filename
    )


def test_upload_without_token(
    client,
    pdf_content,
):
    response = upload_resume(
        client,
        {},
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 401


def test_upload_invalid_token(
    client,
    pdf_content,
):
    response = upload_resume(
        client,
        {
            "Authorization": "Bearer invalid-token",
        },
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 401


def test_upload_unsupported_extension(
    client,
    authenticated_user,
):
    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.txt",
        b"Resume content",
        "text/plain",
    )

    assert response.status_code == 415

    assert response.json()["detail"] == (
        "Only PDF and DOCX files are supported"
    )


def test_upload_mime_type_mismatch(
    client,
    authenticated_user,
    pdf_content,
):
    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        pdf_content,
        "text/plain",
    )

    assert response.status_code == 415

    assert response.json()["detail"] == (
        "File MIME type does not match its extension"
    )


def test_upload_fake_pdf(
    client,
    authenticated_user,
):
    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        b"This is not a PDF document",
        PDF_MIME,
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "Invalid PDF signature"
    )


def test_upload_empty_file(
    client,
    authenticated_user,
):
    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        b"",
        PDF_MIME,
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "File is empty"
    )


def test_upload_oversized_file(
    client,
    authenticated_user,
):
    file_content = b"x" * (MAX_FILE_SIZE + 1)

    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        file_content,
        PDF_MIME,
    )

    assert response.status_code == 413

    assert response.json()["detail"] == (
        "File size exceeds the 10 MiB limit"
    )


def test_upload_missing_file(
    client,
    authenticated_user,
):
    response = client.post(
        RESUMES_URL,
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["body", "file"]
        and error["type"] == "missing"
        for error in errors
    )


# List API Tests


def test_list_empty_resumes(
    client,
    authenticated_user,
):
    response = client.get(
        RESUMES_URL,
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 200

    assert response.json() == {
        "items": [],
        "total": 0,
    }


def test_list_multiple_resumes(
    client,
    authenticated_user,
    pdf_content,
    docx_content,
):
    headers = authenticated_user["headers"]

    pdf_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    docx_response = upload_resume(
        client,
        headers,
        "resume.docx",
        docx_content,
        DOCX_MIME,
    )

    assert pdf_response.status_code == 201
    assert docx_response.status_code == 201

    response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2

    expected_resumes = {
        pdf_response.json()["id"]: pdf_response.json(),
        docx_response.json()["id"]: docx_response.json(),
    }

    actual_resumes = {
        item["id"]: item
        for item in data["items"]
    }

    assert actual_resumes == expected_resumes

    for item in data["items"]:
        assert "file_content" not in item
        assert "user_id" not in item
        assert "password_hash" not in item


def test_list_excludes_other_users_resumes(
    client,
    authenticated_user,
    second_user,
    pdf_content,
):
    first_upload = upload_resume(
        client,
        authenticated_user["headers"],
        "first_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    second_upload = upload_resume(
        client,
        second_user["headers"],
        "second_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert first_upload.status_code == 201
    assert second_upload.status_code == 201

    first_response = client.get(
        RESUMES_URL,
        headers=authenticated_user["headers"],
    )

    second_response = client.get(
        RESUMES_URL,
        headers=second_user["headers"],
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json() == {
        "items": [first_upload.json()],
        "total": 1,
    }

    assert second_response.json() == {
        "items": [second_upload.json()],
        "total": 1,
    }


def test_list_without_token(client):
    response = client.get(RESUMES_URL)

    assert response.status_code == 401


def test_list_invalid_token(client):
    response = client.get(
        RESUMES_URL,
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401


# Details API Tests


def test_get_resume_details(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    uploaded_resume = upload_response.json()
    resume_id = uploaded_resume["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == uploaded_resume

    data = response.json()

    assert "file_content" not in data
    assert "user_id" not in data
    assert "password_hash" not in data


def test_get_nonexistent_resume(
    client,
    authenticated_user,
):
    resume_id = uuid4()

    response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Resume not found"
    )


def test_get_another_users_resume(
    client,
    authenticated_user,
    second_user,
    pdf_content,
):
    upload_response = upload_resume(
        client,
        authenticated_user["headers"],
        "private_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=second_user["headers"],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Resume not found"
    )

    nonexistent_response = client.get(
        f"{RESUMES_URL}/{uuid4()}",
        headers=second_user["headers"],
    )

    assert nonexistent_response.status_code == 404
    assert response.json() == nonexistent_response.json()


def test_get_resume_invalid_uuid(
    client,
    authenticated_user,
):
    response = client.get(
        f"{RESUMES_URL}/invalid-uuid",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["path", "resume_id"]
        and error["type"] == "uuid_parsing"
        for error in errors
    )

    for error in errors:
        assert "input" not in error
        assert "ctx" not in error


def test_get_resume_without_token(client):
    response = client.get(
        f"{RESUMES_URL}/{uuid4()}",
    )

    assert response.status_code == 401


def test_get_resume_invalid_token(client):
    response = client.get(
        f"{RESUMES_URL}/{uuid4()}",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401



# Download API Tests


@pytest.mark.parametrize(
    "extension,mime_type,fixture_name",
    [
        ("pdf", PDF_MIME, "pdf_content"),
        ("docx", DOCX_MIME, "docx_content"),
    ],
)
def test_download_valid_resume(
    client,
    authenticated_user,
    request,
    extension,
    mime_type,
    fixture_name,
):
    file_content = request.getfixturevalue(
        fixture_name
    )

    headers = authenticated_user["headers"]
    filename = f"resume.{extension}"

    upload_response = upload_resume(
        client,
        headers,
        filename,
        file_content,
        mime_type,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=headers,
    )

    assert response.status_code == 200

    assert response.headers["content-type"] == mime_type

    assert int(
        response.headers["content-length"]
    ) == len(file_content)

    assert response.content == file_content

    assert sha256(response.content).hexdigest() == (
        sha256(file_content).hexdigest()
    )


def test_download_hebrew_filename(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]
    filename = "קורות חיים.pdf"

    upload_response = upload_resume(
        client,
        headers,
        filename,
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=headers,
    )

    assert response.status_code == 200

    encoded_filename = quote(filename, safe="")

    expected_disposition = (
        'attachment; filename="resume.pdf"; '
        f"filename*=UTF-8''{encoded_filename}"
    )

    assert (
        response.headers["content-disposition"]
        == expected_disposition
    )

    assert response.content == pdf_content


def test_download_secure_headers(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "private_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=headers,
    )

    assert response.status_code == 200

    assert response.headers["cache-control"] == (
        "no-store"
    )

    assert response.headers["x-content-type-options"] == (
        "nosniff"
    )

    assert response.headers[
        "content-disposition"
    ].startswith("attachment;")


def test_download_does_not_modify_resume(
    client,
    db_session,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    original_metadata = upload_response.json()
    resume_id = original_metadata["id"]

    for _ in range(2):
        response = client.get(
            f"{RESUMES_URL}/{resume_id}/download",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.content == pdf_content

    details_response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert details_response.status_code == 200
    assert details_response.json() == original_metadata

    db_session.expire_all()

    resume = db_session.get(
        Resume,
        UUID(resume_id),
    )

    assert resume is not None
    assert resume.file_content == pdf_content
    assert resume.file_size == len(pdf_content)

    list_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert list_response.status_code == 200

    assert list_response.json() == {
        "items": [original_metadata],
        "total": 1,
    }



def test_download_nonexistent_resume(
    client,
    authenticated_user,
):
    response = client.get(
        f"{RESUMES_URL}/{uuid4()}/download",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Resume not found"
    )


def test_download_another_users_resume(
    client,
    authenticated_user,
    second_user,
    pdf_content,
):
    upload_response = upload_resume(
        client,
        authenticated_user["headers"],
        "private_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=second_user["headers"],
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Resume not found"
    )

    nonexistent_response = client.get(
        f"{RESUMES_URL}/{uuid4()}/download",
        headers=second_user["headers"],
    )

    assert nonexistent_response.status_code == 404

    assert response.json() == (
        nonexistent_response.json()
    )

    assert "content-disposition" not in response.headers

    owner_response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=authenticated_user["headers"],
    )

    assert owner_response.status_code == 200
    assert owner_response.content == pdf_content


def test_download_invalid_uuid(
    client,
    authenticated_user,
):
    response = client.get(
        f"{RESUMES_URL}/invalid-uuid/download",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["path", "resume_id"]
        and error["type"] == "uuid_parsing"
        for error in errors
    )

    for error in errors:
        assert "input" not in error
        assert "ctx" not in error


def test_download_without_token(client):
    response = client.get(
        f"{RESUMES_URL}/{uuid4()}/download",
    )

    assert response.status_code == 401


def test_download_invalid_token(client):
    response = client.get(
        f"{RESUMES_URL}/{uuid4()}/download",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401



# Delete API Tests


def test_delete_existing_resume(
    client,
    db_session,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    assert db_session.get(
        Resume,
        UUID(resume_id),
    ) is not None

    response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert response.status_code == 204
    assert response.content == b""

    db_session.expire_all()

    assert db_session.get(
        Resume,
        UUID(resume_id),
    ) is None


def test_deleted_resume_unavailable(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    delete_response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    details_response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    download_response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=headers,
    )

    assert details_response.status_code == 404
    assert download_response.status_code == 404

    assert details_response.json() == {
        "detail": "Resume not found"
    }

    assert download_response.json() == {
        "detail": "Resume not found"
    }


def test_delete_removes_resume_from_list(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    before_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert before_response.status_code == 200
    assert before_response.json()["total"] == 1

    delete_response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    after_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert after_response.status_code == 200

    assert after_response.json() == {
        "items": [],
        "total": 0,
    }


def test_delete_preserves_other_resumes(
    client,
    authenticated_user,
    pdf_content,
    docx_content,
):
    headers = authenticated_user["headers"]

    pdf_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    docx_response = upload_resume(
        client,
        headers,
        "resume.docx",
        docx_content,
        DOCX_MIME,
    )

    assert pdf_response.status_code == 201
    assert docx_response.status_code == 201

    pdf_id = pdf_response.json()["id"]
    docx_id = docx_response.json()["id"]

    delete_response = client.delete(
        f"{RESUMES_URL}/{pdf_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    list_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert list_response.status_code == 200

    assert list_response.json() == {
        "items": [docx_response.json()],
        "total": 1,
    }

    download_response = client.get(
        f"{RESUMES_URL}/{docx_id}/download",
        headers=headers,
    )

    assert download_response.status_code == 200
    assert download_response.content == docx_content


def test_delete_same_resume_twice(
    client,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    first_response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    second_response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert first_response.status_code == 204
    assert first_response.content == b""

    assert second_response.status_code == 404

    assert second_response.json() == {
        "detail": "Resume not found"
    }



def test_delete_nonexistent_resume(
    client,
    authenticated_user,
):
    response = client.delete(
        f"{RESUMES_URL}/{uuid4()}",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Resume not found"
    }


def test_delete_another_users_resume(
    client,
    db_session,
    authenticated_user,
    second_user,
    pdf_content,
):
    upload_response = upload_resume(
        client,
        authenticated_user["headers"],
        "private_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    original_metadata = upload_response.json()
    resume_id = original_metadata["id"]

    response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=second_user["headers"],
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Resume not found"
    }

    nonexistent_response = client.delete(
        f"{RESUMES_URL}/{uuid4()}",
        headers=second_user["headers"],
    )

    assert nonexistent_response.status_code == 404
    assert response.json() == nonexistent_response.json()

    db_session.expire_all()

    resume = db_session.get(
        Resume,
        UUID(resume_id),
    )

    assert resume is not None

    assert str(resume.user_id) == (
        authenticated_user["id"]
    )

    assert resume.file_content == pdf_content

    owner_response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=authenticated_user["headers"],
    )

    assert owner_response.status_code == 200
    assert owner_response.json() == original_metadata

    download_response = client.get(
        f"{RESUMES_URL}/{resume_id}/download",
        headers=authenticated_user["headers"],
    )

    assert download_response.status_code == 200
    assert download_response.content == pdf_content


def test_delete_invalid_uuid(
    client,
    authenticated_user,
):
    response = client.delete(
        f"{RESUMES_URL}/invalid-uuid",
        headers=authenticated_user["headers"],
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["path", "resume_id"]
        and error["type"] == "uuid_parsing"
        for error in errors
    )

    for error in errors:
        assert "input" not in error
        assert "ctx" not in error


def test_delete_without_token(
    client,
    authenticated_user,
    pdf_content,
):
    upload_response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
    )

    assert response.status_code == 401

    owner_response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=authenticated_user["headers"],
    )

    assert owner_response.status_code == 200
    assert owner_response.json() == upload_response.json()


def test_delete_invalid_token(
    client,
    authenticated_user,
    pdf_content,
):
    upload_response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401

    owner_response = client.get(
        f"{RESUMES_URL}/{resume_id}",
        headers=authenticated_user["headers"],
    )

    assert owner_response.status_code == 200
    assert owner_response.json() == upload_response.json()


# Resume Limit Tests


def fill_resume_limit(client, user, pdf_content):
    uploaded_resumes = []

    for index in range(10):
        response = upload_resume(
            client,
            user["headers"],
            f"resume_{index + 1}.pdf",
            pdf_content,
            PDF_MIME,
        )

        assert response.status_code == 201

        uploaded_resumes.append(response.json())

    return uploaded_resumes


def test_upload_resume_limit(
    client,
    authenticated_user,
    pdf_content,
):
    uploaded_resumes = fill_resume_limit(
        client,
        authenticated_user,
        pdf_content,
    )

    headers = authenticated_user["headers"]

    response = upload_resume(
        client,
        headers,
        "resume_11.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 409

    assert response.json() == {
        "detail": "Maximum number of resumes reached"
    }

    list_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert list_response.status_code == 200
    assert list_response.json()["total"] == 10

    expected_ids = {
        item["id"]
        for item in uploaded_resumes
    }

    actual_ids = {
        item["id"]
        for item in list_response.json()["items"]
    }

    assert actual_ids == expected_ids


def test_upload_after_deleting_resume(
    client,
    authenticated_user,
    pdf_content,
):
    uploaded_resumes = fill_resume_limit(
        client,
        authenticated_user,
        pdf_content,
    )

    headers = authenticated_user["headers"]

    resume_id = uploaded_resumes[0]["id"]

    delete_response = client.delete(
        f"{RESUMES_URL}/{resume_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    upload_response = upload_resume(
        client,
        headers,
        "replacement.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    list_response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert list_response.status_code == 200
    assert list_response.json()["total"] == 10

    resume_ids = {
        item["id"]
        for item in list_response.json()["items"]
    }

    assert resume_id not in resume_ids

    assert upload_response.json()["id"] in resume_ids


def test_resume_limit_is_per_user(
    client,
    authenticated_user,
    second_user,
    pdf_content,
):
    fill_resume_limit(
        client,
        authenticated_user,
        pdf_content,
    )

    response = upload_resume(
        client,
        second_user["headers"],
        "second_user_resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 201

    first_list = client.get(
        RESUMES_URL,
        headers=authenticated_user["headers"],
    )

    second_list = client.get(
        RESUMES_URL,
        headers=second_user["headers"],
    )

    assert first_list.status_code == 200
    assert second_list.status_code == 200

    assert first_list.json()["total"] == 10

    assert second_list.json() == {
        "items": [response.json()],
        "total": 1,
    }


# Advanced Authorization Tests


@pytest.mark.parametrize(
    "operation",
    [
        "upload",
        "list",
        "details",
        "download",
        "delete",
    ],
)
def test_inactive_user_resume_access(
    client,
    db_session,
    authenticated_user,
    pdf_content,
    operation,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    user = db_session.get(
        User,
        UUID(authenticated_user["id"]),
    )

    assert user is not None

    user.is_active = False
    db_session.commit()

    if operation == "upload":
        response = upload_resume(
            client,
            headers,
            "another_resume.pdf",
            pdf_content,
            PDF_MIME,
        )

    elif operation == "list":
        response = client.get(
            RESUMES_URL,
            headers=headers,
        )

    elif operation == "details":
        response = client.get(
            f"{RESUMES_URL}/{resume_id}",
            headers=headers,
        )

    elif operation == "download":
        response = client.get(
            f"{RESUMES_URL}/{resume_id}/download",
            headers=headers,
        )

    else:
        response = client.delete(
            f"{RESUMES_URL}/{resume_id}",
            headers=headers,
        )

    assert response.status_code == 401

    assert response.headers["www-authenticate"] == (
        "Bearer"
    )

    db_session.expire_all()

    resume = db_session.get(
        Resume,
        UUID(resume_id),
    )

    assert resume is not None
    assert resume.file_content == pdf_content

    user_resumes = db_session.scalars(
        select(Resume).where(
            Resume.user_id == UUID(
                authenticated_user["id"]
            )
        )
    ).all()

    assert len(user_resumes) == 1


def test_deleted_user_resume_access(
    client,
    db_session,
    authenticated_user,
    pdf_content,
):
    headers = authenticated_user["headers"]

    upload_response = upload_resume(
        client,
        headers,
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert upload_response.status_code == 201

    resume_id = upload_response.json()["id"]

    user = db_session.get(
        User,
        UUID(authenticated_user["id"]),
    )

    assert user is not None

    db_session.delete(user)
    db_session.commit()
    db_session.expire_all()

    response = client.get(
        RESUMES_URL,
        headers=headers,
    )

    assert response.status_code == 401

    assert db_session.get(
        Resume,
        UUID(resume_id),
    ) is None


def test_resume_access_expired_token(
    client,
    authenticated_user,
):
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": authenticated_user["id"],
            "iat": now - timedelta(hours=1),
            "exp": now - timedelta(minutes=1),
            "type": "access",
        },
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )

    response = client.get(
        RESUMES_URL,
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401

    assert response.headers["www-authenticate"] == (
        "Bearer"
    )


def test_resume_access_tampered_token(
    client,
    authenticated_user,
):
    original_token = authenticated_user[
        "headers"
    ]["Authorization"].split(" ", 1)[1]

    header, payload, signature = (
        original_token.split(".")
    )

    replacement = (
        "A" if signature[0] != "A" else "B"
    )

    tampered_signature = (
        replacement + signature[1:]
    )

    tampered_token = (
        f"{header}.{payload}.{tampered_signature}"
    )

    response = client.get(
        RESUMES_URL,
        headers={
            "Authorization": f"Bearer {tampered_token}",
        },
    )

    assert response.status_code == 401


# Owner State Change Tests


@pytest.mark.parametrize(
    "owner_state",
    ["inactive", "deleted"],
)
def test_upload_owner_state_changed(
    client,
    db_session,
    authenticated_user,
    pdf_content,
    monkeypatch,
    owner_state,
):
    def simulate_owner_state_change(
        db,
        user_id,
        metadata,
        file_content,
    ):
        user = db.get(User, user_id)

        assert user is not None

        if owner_state == "inactive":
            user.is_active = False
        else:
            db.delete(user)

        db.commit()

        return original_create_resume(
            db=db,
            user_id=user_id,
            metadata=metadata,
            file_content=file_content,
        )

    original_create_resume = resumes_api.create_resume

    monkeypatch.setattr(
        resumes_api,
        "create_resume",
        simulate_owner_state_change,
    )

    response = upload_resume(
        client,
        authenticated_user["headers"],
        "resume.pdf",
        pdf_content,
        PDF_MIME,
    )

    assert response.status_code == 401

    assert response.json() == {
        "detail": "Could not validate credentials"
    }

    assert response.headers["www-authenticate"] == (
        "Bearer"
    )

    resumes = db_session.scalars(
        select(Resume).where(
            Resume.user_id == UUID(
                authenticated_user["id"]
            )
        )
    ).all()

    assert resumes == []
