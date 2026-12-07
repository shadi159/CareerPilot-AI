
from uuid import uuid4
from unittest.mock import patch

import pytest
from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError

from app.models import Resume, User
from app.schemas import ResumeBase
from app.services.resume_service import (
    create_resume,
    delete_resume,
)


@pytest.fixture
def transaction_owner(db_session):
    user = User(
        email=f"{uuid4().hex}@example.com",
        full_name="Transaction Test User",
        password_hash="unused-test-hash",
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()

    return user


@pytest.fixture
def resume_content():
    return b"Transaction test resume content"


@pytest.fixture
def resume_metadata(resume_content):
    return ResumeBase(
        original_filename="resume.pdf",
        file_extension="pdf",
        mime_type="application/pdf",
        file_size=len(resume_content),
    )


@pytest.fixture
def stored_resume(
    db_session,
    transaction_owner,
    resume_metadata,
    resume_content,
):
    return create_resume(
        db=db_session,
        user_id=transaction_owner.id,
        metadata=resume_metadata,
        file_content=resume_content,
    )


def count_resumes(db_session, user_id):
    statement = (
        select(func.count())
        .select_from(Resume)
        .where(Resume.user_id == user_id)
    )

    return db_session.scalar(statement)




# Create Resume Rollback Tests


@pytest.mark.parametrize(
    "failure_point",
    ["flush", "refresh", "commit"],
)
def test_create_resume_rolls_back_on_failure(
    db_session,
    transaction_owner,
    resume_metadata,
    resume_content,
    failure_point,
):
    owner_id = transaction_owner.id

    assert count_resumes(
        db_session,
        owner_id,
    ) == 0

    original_method = getattr(
        db_session,
        failure_point,
    )

    def simulate_failure(*args, **kwargs):
        if failure_point == "flush":
            original_method(*args, **kwargs)

        raise SQLAlchemyError(
            f"Simulated {failure_point} failure"
        )

    with patch.object(
        db_session,
        "rollback",
        wraps=db_session.rollback,
    ) as rollback_mock:

        with patch.object(
            db_session,
            failure_point,
            side_effect=simulate_failure,
        ):
            with pytest.raises(
                SQLAlchemyError,
                match=f"Simulated {failure_point} failure",
            ):
                create_resume(
                    db=db_session,
                    user_id=owner_id,
                    metadata=resume_metadata,
                    file_content=resume_content,
                )

        rollback_mock.assert_called_once()

    assert count_resumes(
        db_session,
        owner_id,
    ) == 0

    assert db_session.get(
        User,
        owner_id,
    ) is not None



# Delete Resume Rollback Tests


@pytest.mark.parametrize(
    "failure_point",
    ["execute", "commit"],
)
def test_delete_resume_rolls_back_on_failure(
    db_session,
    transaction_owner,
    stored_resume,
    resume_content,
    failure_point,
):
    owner_id = transaction_owner.id
    resume_id = stored_resume.id

    assert count_resumes(
        db_session,
        owner_id,
    ) == 1

    original_method = getattr(
        db_session,
        failure_point,
    )

    def simulate_failure(*args, **kwargs):
        if failure_point == "execute":
            original_method(*args, **kwargs)

        raise SQLAlchemyError(
            f"Simulated {failure_point} failure"
        )

    with patch.object(
        db_session,
        "rollback",
        wraps=db_session.rollback,
    ) as rollback_mock:

        with patch.object(
            db_session,
            failure_point,
            side_effect=simulate_failure,
        ):
            with pytest.raises(
                SQLAlchemyError,
                match=f"Simulated {failure_point} failure",
            ):
                delete_resume(
                    db=db_session,
                    resume_id=resume_id,
                    user_id=owner_id,
                )

        rollback_mock.assert_called_once()

    db_session.expire_all()

    restored_resume = db_session.get(
        Resume,
        resume_id,
    )

    assert restored_resume is not None
    assert restored_resume.user_id == owner_id
    assert restored_resume.file_content == resume_content

    assert count_resumes(
        db_session,
        owner_id,
    ) == 1



# Session Recovery Tests


def test_session_recovers_after_resume_rollback(
    db_session,
    transaction_owner,
    resume_metadata,
    resume_content,
):
    owner_id = transaction_owner.id

    with patch.object(
        db_session,
        "commit",
        side_effect=SQLAlchemyError(
            "Simulated commit failure"
        ),
    ):
        with pytest.raises(
            SQLAlchemyError,
            match="Simulated commit failure",
        ):
            create_resume(
                db=db_session,
                user_id=owner_id,
                metadata=resume_metadata,
                file_content=resume_content,
            )

    assert count_resumes(
        db_session,
        owner_id,
    ) == 0

    # Retry without the simulated failure.
    resume = create_resume(
        db=db_session,
        user_id=owner_id,
        metadata=resume_metadata,
        file_content=resume_content,
    )

    resume_id = resume.id

    assert count_resumes(
        db_session,
        owner_id,
    ) == 1

    db_session.expire_all()

    stored = db_session.get(
        Resume,
        resume_id,
    )

    assert stored is not None
    assert stored.file_content == resume_content

    deleted = delete_resume(
        db=db_session,
        resume_id=resume_id,
        user_id=owner_id,
    )

    assert deleted is True

    assert count_resumes(
        db_session,
        owner_id,
    ) == 0
