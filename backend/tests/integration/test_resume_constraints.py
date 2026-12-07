
from uuid import uuid4

import pytest
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models import Resume, User


MAX_FILE_SIZE = 10 * 1024 * 1024


@pytest.fixture
def resume_owner(db_session):
    user = User(
        email=f"{uuid4().hex}@example.com",
        full_name="Database Test User",
        password_hash="unused-test-hash",
        is_active=True,
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def valid_resume_data(resume_owner):
    content = b"Test resume binary content"

    return {
        "id": uuid4(),
        "user_id": resume_owner.id,
        "original_filename": "resume.pdf",
        "file_content": content,
        "file_extension": "pdf",
        "mime_type": "application/pdf",
        "file_size": len(content),
    }


def assert_constraint_violation(
    db_session,
    resume_data,
    expected_sqlstate,
    expected_constraint=None,
    expected_column=None,
):
    with pytest.raises(IntegrityError) as exc_info:
        with db_session.begin_nested():
            resume = Resume(**resume_data)

            db_session.add(resume)
            db_session.flush()

    error = exc_info.value.orig

    assert error.sqlstate == expected_sqlstate

    if expected_constraint is not None:
        assert (
            error.diag.constraint_name
            == expected_constraint
        )

    if expected_column is not None:
        assert (
            error.diag.column_name
            == expected_column
        )


# Check Constraint Tests


def test_database_accepts_valid_resume(
    db_session,
    valid_resume_data,
):
    resume = Resume(**valid_resume_data)

    db_session.add(resume)
    db_session.flush()

    db_session.expire_all()

    stored_resume = db_session.get(
        Resume,
        valid_resume_data["id"],
    )

    assert stored_resume is not None

    assert stored_resume.file_content == (
        valid_resume_data["file_content"]
    )

    assert stored_resume.file_size == (
        valid_resume_data["file_size"]
    )


@pytest.mark.parametrize(
    "extension",
    ["exe", "txt", "PDF", ""],
)
def test_database_rejects_invalid_extension(
    db_session,
    valid_resume_data,
    extension,
):
    valid_resume_data["file_extension"] = extension

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23514",
        expected_constraint=(
            "ck_resumes_file_extension"
        ),
    )




@pytest.mark.parametrize(
    "file_size",
    [0, -1, MAX_FILE_SIZE + 1],
)
def test_database_rejects_invalid_file_size(
    db_session,
    valid_resume_data,
    file_size,
):
    valid_resume_data["file_size"] = file_size

    valid_resume_data["file_content"] = (
        b"x" * max(file_size, 0)
    )

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23514",
        expected_constraint=(
            "ck_resumes_file_size"
            if file_size >= 0
            else None
        ),
    )


@pytest.mark.parametrize(
    "size_difference",
    [-1, 1],
)
def test_database_rejects_content_size_mismatch(
    db_session,
    valid_resume_data,
    size_difference,
):
    valid_resume_data["file_size"] += size_difference

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23514",
        expected_constraint=(
            "ck_resumes_file_content_size"
        ),
    )


# Foreign Key Tests


def test_database_rejects_nonexistent_owner(
    db_session,
    valid_resume_data,
):
    valid_resume_data["user_id"] = uuid4()

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23503",
        expected_constraint="resumes_user_id_fkey",
    )


# Primary Key Tests


def test_database_rejects_duplicate_resume_id(
    db_session,
    valid_resume_data,
):
    resume = Resume(**valid_resume_data)

    db_session.add(resume)
    db_session.flush()

    # Remove the ORM instance from the identity map.
    # The database row remains in the transaction.
    db_session.expunge(resume)

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23505",
        expected_constraint="resumes_pkey",
    )


# NOT NULL Tests


@pytest.mark.parametrize(
    "column",
    [
        "user_id",
        "original_filename",
        "file_content",
        "file_extension",
        "mime_type",
        "file_size",
    ],
)
def test_database_rejects_null_required_field(
    db_session,
    valid_resume_data,
    column,
):
    valid_resume_data[column] = None

    assert_constraint_violation(
        db_session,
        valid_resume_data,
        expected_sqlstate="23502",
        expected_column=column,
    )



# Cascade Delete Tests


def test_database_cascade_deletes_all_user_resumes(
    db_session,
    resume_owner,
    valid_resume_data,
):
    owner_id = resume_owner.id

    for index in range(3):
        data = {
            **valid_resume_data,
            "id": uuid4(),
            "original_filename": (
                f"resume_{index + 1}.pdf"
            ),
        }

        db_session.add(Resume(**data))

    db_session.flush()

    statement = (
        select(func.count())
        .select_from(Resume)
        .where(Resume.user_id == owner_id)
    )

    assert db_session.scalar(statement) == 3

    db_session.delete(resume_owner)
    db_session.flush()

    assert db_session.scalar(statement) == 0



# Transaction Recovery Tests


def test_database_remains_usable_after_violation(
    db_session,
    valid_resume_data,
):
    invalid_data = {
        **valid_resume_data,
        "file_extension": "exe",
    }

    assert_constraint_violation(
        db_session,
        invalid_data,
        expected_sqlstate="23514",
        expected_constraint=(
            "ck_resumes_file_extension"
        ),
    )

    resume = Resume(**valid_resume_data)

    db_session.add(resume)
    db_session.flush()

    db_session.expire_all()

    stored_resume = db_session.get(
        Resume,
        valid_resume_data["id"],
    )

    assert stored_resume is not None

    assert stored_resume.file_extension == "pdf"
