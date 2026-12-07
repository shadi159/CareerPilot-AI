
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, undefer

from app.models import Resume, User
from app.schemas import ResumeBase


MAX_RESUMES_PER_USER = 10


class ResumeLimitExceededError(Exception):
    """Raised when a user reaches the resume limit."""

    pass


class ResumeOwnerNotFoundError(Exception):
    """Raised when the resume owner is missing or inactive."""

    pass


def count_user_resumes(
    db: Session,
    user_id: UUID,
) -> int:
    """Count the resumes owned by a user."""

    statement = (
        select(func.count())
        .select_from(Resume)
        .where(Resume.user_id == user_id)
    )

    return db.execute(statement).scalar_one()


def create_resume(
    db: Session,
    user_id: UUID,
    metadata: ResumeBase,
    file_content: bytes,
) -> Resume:
    """Store a validated resume in PostgreSQL."""

    if len(file_content) != metadata.file_size:
        raise ValueError("File content size does not match metadata")

    try:
        statement = (
            select(User.id)
            .where(
                User.id == user_id,
                User.is_active.is_(True),
            )
            .with_for_update()
        )

        owner_id = db.scalar(statement)

        if owner_id is None:
            raise ResumeOwnerNotFoundError()

        if count_user_resumes(db, user_id) >= MAX_RESUMES_PER_USER:
            raise ResumeLimitExceededError()

        resume = Resume(
            user_id=user_id,
            original_filename=metadata.original_filename,
            file_content=file_content,
            file_extension=metadata.file_extension,
            mime_type=metadata.mime_type,
            file_size=metadata.file_size,
        )

        db.add(resume)
        db.flush()

        db.refresh(
            resume,
            attribute_names=["created_at", "updated_at"],
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    return resume


def get_user_resumes(
    db: Session,
    user_id: UUID,
) -> list[Resume]:
    """Return resume metadata for a specific user."""

    statement = (
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(
            Resume.created_at.desc(),
            Resume.id.desc(),
        )
    )

    return list(db.scalars(statement).all())


def get_resume_by_id(
    db: Session,
    resume_id: UUID,
    user_id: UUID,
) -> Resume | None:
    """Return a resume only if it belongs to the user."""

    statement = select(Resume).where(
        Resume.id == resume_id,
        Resume.user_id == user_id,
    )

    return db.scalar(statement)


def get_resume_for_download(
    db: Session,
    resume_id: UUID,
    user_id: UUID,
) -> Resume | None:
    """Return an owned resume including its binary content."""

    statement = (
        select(Resume)
        .options(undefer(Resume.file_content))
        .where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )

    return db.scalar(statement)



def delete_resume(
    db: Session,
    resume_id: UUID,
    user_id: UUID,
) -> bool:
    """Delete a resume owned by the user."""

    statement = (
        delete(Resume)
        .where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
        .returning(Resume.id)
    )

    try:
        deleted_id = db.execute(statement).scalar_one_or_none()

        db.commit()

    except Exception:
        db.rollback()
        raise

    return deleted_id is not None

