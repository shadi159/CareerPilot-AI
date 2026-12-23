
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


TEST_PASSWORD = "TestPassword123!"


def test_password_hash_is_not_plain_text():
    hashed = hash_password(TEST_PASSWORD)

    assert hashed != TEST_PASSWORD
    assert hashed.startswith("$argon2id$")
    assert len(hashed) <= 255


def test_verify_correct_password():
    hashed = hash_password(TEST_PASSWORD)

    assert verify_password(TEST_PASSWORD, hashed) is True


def test_verify_wrong_password():
    hashed = hash_password(TEST_PASSWORD)

    assert verify_password("WrongPassword", hashed) is False


def test_password_hash_uses_random_salt():
    first_hash = hash_password(TEST_PASSWORD)
    second_hash = hash_password(TEST_PASSWORD)

    assert first_hash != second_hash


def test_create_access_token():
    token = create_access_token(uuid4())

    assert isinstance(token, str)
    assert len(token.split(".")) == 3


def test_decode_valid_access_token():
    user_id = uuid4()
    token = create_access_token(user_id)

    assert decode_access_token(token) == user_id


@pytest.mark.parametrize(
    "token",
    ["invalid-token", "", "abc.def.ghi"]
)
def test_decode_invalid_access_token(token):
    assert decode_access_token(token) is None


def test_decode_tampered_access_token():
    token = create_access_token(uuid4())

    header, payload, signature = token.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    signature = replacement + signature[1:]

    tampered_token = ".".join(
        [header, payload, signature]
    )

    assert decode_access_token(tampered_token) is None


def test_decode_expired_access_token():
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(uuid4()),
        "iat": now - timedelta(minutes=2),
        "exp": now - timedelta(minutes=1),
        "type": "access"
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM
    )

    assert decode_access_token(token) is None


def test_reject_wrong_token_type():
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "type": "refresh"
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM
    )

    assert decode_access_token(token) is None

def test_reject_oversized_token():
    assert decode_access_token("x"*8193) is None
