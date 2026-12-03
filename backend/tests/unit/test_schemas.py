
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models import User
from app.schemas import (
    UserCreate,
    UserLogin,
    UserResponse
)


def test_user_create_valid_data():
    user = UserCreate(
        email="test@example.com",
        full_name="Test User",
        password="TestPassword123!"
    )

    assert user.email == "test@example.com"
    assert user.full_name == "Test User"


def test_user_create_normalizes_email():
    user = UserCreate(
        email="TEST@EXAMPLE.COM",
        full_name="Test User",
        password="TestPassword123!"
    )

    assert user.email == "test@example.com"


def test_user_create_strips_name():
    user = UserCreate(
        email="test@example.com",
        full_name="  Test User  ",
        password="TestPassword123!"
    )

    assert user.full_name == "Test User"


def test_user_create_invalid_email():
    with pytest.raises(ValidationError):
        UserCreate(
            email="invalid-email",
            full_name="Test User",
            password="TestPassword123!"
        )


def test_user_create_short_password():
    with pytest.raises(ValidationError):
        UserCreate(
            email="test@example.com",
            full_name="Test User",
            password="123"
        )


def test_user_create_long_password():
    with pytest.raises(ValidationError):
        UserCreate(
            email="test@example.com",
            full_name="Test User",
            password="a" * 129
        )


def test_user_create_empty_name():
    with pytest.raises(ValidationError):
        UserCreate(
            email="test@example.com",
            full_name="   ",
            password="TestPassword123!"
        )


def test_user_login_normalizes_email():
    user = UserLogin(
        email="TEST@EXAMPLE.COM",
        password="TestPassword123!"
    )

    assert user.email == "test@example.com"


def test_user_login_empty_password():
    with pytest.raises(ValidationError):
        UserLogin(
            email="test@example.com",
            password=""
        )


def test_user_response_excludes_sensitive_fields():
    now = datetime.now(timezone.utc)

    user = User(
        id=uuid4(),
        email="test@example.com",
        full_name="Test User",
        password_hash="dummy-hash",
        is_active=True,
        created_at=now,
        updated_at=now
    )

    response = UserResponse.model_validate(user)
    data = response.model_dump()

    assert "password" not in data
    assert "password_hash" not in data
    assert data["id"] == user.id
    assert data["email"] == user.email
