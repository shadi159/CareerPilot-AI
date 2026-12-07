
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select

from app.core.security import hash_password
from app.models import Resume, User
from app.schemas import ResumeBase, ResumeResponse
from app.services.resume_service import (
    MAX_RESUMES_PER_USER,
    ResumeLimitExceededError,
    ResumeOwnerNotFoundError,
    count_user_resumes,
    create_resume,
    delete_resume,
    get_resume_by_id,
    get_resume_for_download,
    get_user_resumes,
)


TEST_FILE_CONTENT = b"%PDF-1.7\nTest resume binary content\n%%EOF"


@pytest.fixture
def resume_owner(db_session):
    user = User(
        email=f"{uuid4()}@example.com",
        full_name="Resume Test User",
        password_hash=hash_password("TestPassword123!"),
    )

    db_session.add(user)
    db_session.commit()

    return user


@pytest.fixture
def resume_metadata():
    return ResumeBase(
        original_filename="test_resume.pdf",
        file_extension="pdf",
        mime_type="application/pdf",
        file_size=len(TEST_FILE_CONTENT),
    )


@pytest.fixture
def stored_resume(
    db_session,
    resume_owner,
    resume_metadata,
):
    return create_resume(
        db=db_session,
        user_id=resume_owner.id,
        metadata=resume_metadata,
        file_content=TEST_FILE_CONTENT,
    )


def test_create_resume(
    db_session,
    resume_owner,
    stored_resume,
):
    assert stored_resume.id is not None
    assert stored_resume.user_id == resume_owner.id
    assert stored_resume.original_filename == "test_resume.pdf"
    assert stored_resume.file_size == len(TEST_FILE_CONTENT)
    assert stored_resume.created_at is not None
    assert stored_resume.updated_at is not None

    content = db_session.scalar(
        select(Resume.file_content).where(
            Resume.id == stored_resume.id
        )
    )

    assert content == TEST_FILE_CONTENT


def test_count_user_resumes(
    db_session,
    resume_owner,
    stored_resume,
):
    assert count_user_resumes(
        db_session,
        resume_owner.id,
    ) == 1


def test_get_user_resumes(
    db_session,
    resume_owner,
    stored_resume,
):
    resume_id = stored_resume.id
    owner_id = resume_owner.id

    db_session.expunge_all()

    resumes = get_user_resumes(
        db_session,
        owner_id,
    )

    assert len(resumes) == 1
    assert resumes[0].id == resume_id

    assert "file_content" in inspect(resumes[0]).unloaded


def test_get_resume_by_id(
    db_session,
    resume_owner,
    stored_resume,
):
    resume_id = stored_resume.id
    owner_id = resume_owner.id

    db_session.expunge_all()

    resume = get_resume_by_id(
        db_session,
        resume_id,
        owner_id,
    )

    assert resume is not None
    assert resume.id == resume_id
    assert "file_content" in inspect(resume).unloaded

    response = ResumeResponse.model_validate(resume)

    assert response.id == resume_id
    assert "file_content" not in response.model_dump()
    assert "user_id" not in response.model_dump()
    assert "file_content" in inspect(resume).unloaded


def test_get_resume_for_download(
    db_session,
    resume_owner,
    stored_resume,
):
    resume_id = stored_resume.id
    owner_id = resume_owner.id

    db_session.expunge_all()

    resume = get_resume_for_download(
        db_session,
        resume_id,
        owner_id,
    )

    assert resume is not None
    assert "file_content" not in inspect(resume).unloaded
    assert resume.file_content == TEST_FILE_CONTENT


def test_delete_resume(
    db_session,
    resume_owner,
    stored_resume,
):
    resume_id = stored_resume.id
    owner_id = resume_owner.id

    assert delete_resume(
        db_session,
        resume_id,
        owner_id,
    ) is True

    assert get_resume_by_id(
        db_session,
        resume_id,
        owner_id,
    ) is None

    assert count_user_resumes(
        db_session,
        owner_id,
    ) == 0


def test_resume_limit(
    db_session,
    resume_owner,
    resume_metadata,
):
    owner_id = resume_owner.id

    for _ in range(MAX_RESUMES_PER_USER):
        create_resume(
            db_session,
            owner_id,
            resume_metadata,
            TEST_FILE_CONTENT,
        )

    with pytest.raises(ResumeLimitExceededError):
        create_resume(
            db_session,
            owner_id,
            resume_metadata,
            TEST_FILE_CONTENT,
        )

    assert count_user_resumes(
        db_session,
        owner_id,
    ) == MAX_RESUMES_PER_USER


def test_content_size_mismatch(
    db_session,
    resume_owner,
    resume_metadata,
):
    with pytest.raises(ValueError):
        create_resume(
            db_session,
            resume_owner.id,
            resume_metadata,
            b"incorrect content",
        )

    assert count_user_resumes(
        db_session,
        resume_owner.id,
    ) == 0


def test_resume_ownership(
    db_session,
    resume_owner,
    stored_resume,
):
    other_user = User(
        email=f"{uuid4()}@example.com",
        full_name="Other Test User",
        password_hash=hash_password("TestPassword123!"),
    )

    db_session.add(other_user)
    db_session.commit()

    resume_id = stored_resume.id
    other_user_id = other_user.id

    assert get_user_resumes(
        db_session,
        other_user_id,
    ) == []

    assert get_resume_by_id(
        db_session,
        resume_id,
        other_user_id,
    ) is None

    assert get_resume_for_download(
        db_session,
        resume_id,
        other_user_id,
    ) is None

    assert delete_resume(
        db_session,
        resume_id,
        other_user_id,
    ) is False

    assert count_user_resumes(
        db_session,
        resume_owner.id,
    ) == 1


def test_create_resume_missing_owner(
    db_session,
    resume_metadata,
):
    with pytest.raises(ResumeOwnerNotFoundError):
        create_resume(
            db_session,
            uuid4(),
            resume_metadata,
            TEST_FILE_CONTENT,
        )


def test_create_resume_inactive_owner(
    db_session,
    resume_owner,
    resume_metadata,
):
    resume_owner.is_active = False
    db_session.commit()

    with pytest.raises(ResumeOwnerNotFoundError):
        create_resume(
            db_session,
            resume_owner.id,
            resume_metadata,
            TEST_FILE_CONTENT,
        )


def test_cascade_delete(
    db_session,
    resume_owner,
    stored_resume,
):
    resume_id = stored_resume.id
    owner_id = resume_owner.id

    db_session.delete(resume_owner)
    db_session.commit()

    db_session.expunge_all()

    assert db_session.get(User, owner_id) is None
    assert db_session.get(Resume, resume_id) is None

    assert count_user_resumes(
        db_session,
        owner_id,
    ) == 0
