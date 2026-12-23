
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User
from app.schemas import UserCreate
import secrets
from uuid import UUID

class EmailAlreadyExistsError(Exception):
    """Raised when an email is already registered."""
    pass


DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_hex(32)
)

def get_user_by_email(
    db: Session,
    email: str
) -> User | None:
    """Find a user by email address."""

    statement = select(User).where(
        User.email == email.lower()
    )

    return db.scalar(statement)


def create_user(
    db: Session,
    user_data: UserCreate
) -> User:
    """Create and persist a new user."""

    existing_user = get_user_by_email(
        db,
        user_data.email
    )

    if existing_user is not None:
        raise EmailAlreadyExistsError()

    user = User(
        email=user_data.email,
        full_name=user_data.full_name,
        password_hash=hash_password(
            user_data.password
        )
    )

    try:
        db.add(user)
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if (
            getattr(exc.orig, "sqlstate", None) == "23505"
            and getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None
            ) == "ix_users_email"
        ):
            raise EmailAlreadyExistsError() from exc

        raise

    db.refresh(user)

    return user



def authenticate_user(
    db: Session,
    email: str,
    password: str
) -> User | None:
    """Authenticate a user using email and password."""

    user = get_user_by_email(db, email)

    if user is None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        return None

    if user.google_subject is not None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        return None

    if not verify_password(password, user.password_hash):
        return None

    if not user.is_active:
        return None

    return user


def get_user_by_id(
    db: Session,
    user_id: UUID
) -> User | None:
    """Find a user by their unique ID."""

    return db.get(User, user_id)