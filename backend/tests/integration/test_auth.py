
from sqlalchemy import select

from app.models import User


REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"

TEST_USER = {
    "email": "integration@example.com",
    "full_name": "Integration User",
    "password": "TestPassword123!"
}


def register_user(client):
    response = client.post(
        REGISTER_URL,
        json=TEST_USER
    )

    assert response.status_code == 201

    return response.json()


def login_user(client):
    response = client.post(
        LOGIN_URL,
        json={
            "email": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )

    assert response.status_code == 200

    return response.json()["access_token"]


def test_register_success(client):
    data = register_user(client)

    assert data["email"] == TEST_USER["email"]
    assert data["full_name"] == TEST_USER["full_name"]
    assert data["is_active"] is True
    assert "id" in data
    assert "password" not in data
    assert "password_hash" not in data


def test_register_stores_hashed_password(
    client,
    db_session
):
    register_user(client)

    user = db_session.scalar(
        select(User).where(
            User.email == TEST_USER["email"]
        )
    )

    assert user is not None
    assert user.password_hash != TEST_USER["password"]
    assert user.password_hash.startswith("$argon2id$")


def test_register_duplicate_email(client):
    register_user(client)

    response = client.post(
        REGISTER_URL,
        json=TEST_USER
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Email is already registered"
    )


def test_register_invalid_email(client):
    response = client.post(
        REGISTER_URL,
        json={
            **TEST_USER,
            "email": "invalid-email"
        }
    )

    assert response.status_code == 422


def test_register_short_password(client):
    response = client.post(
        REGISTER_URL,
        json={
            **TEST_USER,
            "password": "123"
        }
    )

    assert response.status_code == 422

    for error in response.json()["detail"]:
        assert "input" not in error
        assert "ctx" not in error


def test_login_success(client):
    register_user(client)

    response = client.post(
        LOGIN_URL,
        json={
            "email": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client):
    register_user(client)

    response = client.post(
        LOGIN_URL,
        json={
            "email": TEST_USER["email"],
            "password": "WrongPassword"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid email or password"
    )


def test_login_unknown_user(client):
    response = client.post(
        LOGIN_URL,
        json={
            "email": "unknown@example.com",
            "password": TEST_USER["password"]
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid email or password"
    )


def test_login_normalized_email(client):
    register_user(client)

    response = client.post(
        LOGIN_URL,
        json={
            "email": TEST_USER["email"].upper(),
            "password": TEST_USER["password"]
        }
    )

    assert response.status_code == 200


def test_login_inactive_user(client, db_session):
    register_user(client)

    user = db_session.scalar(
        select(User).where(
            User.email == TEST_USER["email"]
        )
    )

    user.is_active = False
    db_session.commit()

    response = client.post(
        LOGIN_URL,
        json={
            "email": TEST_USER["email"],
            "password": TEST_USER["password"]
        }
    )

    assert response.status_code == 401


def test_get_me_success(client):
    registered_user = register_user(client)
    token = login_user(client)

    response = client.get(
        ME_URL,
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == registered_user["id"]
    assert data["email"] == TEST_USER["email"]
    assert "password" not in data
    assert "password_hash" not in data


def test_get_me_without_token(client):
    response = client.get(ME_URL)

    assert response.status_code == 401


def test_get_me_invalid_token(client):
    response = client.get(
        ME_URL,
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401


def test_get_me_inactive_user(client, db_session):
    register_user(client)
    token = login_user(client)

    user = db_session.scalar(
        select(User).where(
            User.email == TEST_USER["email"]
        )
    )

    user.is_active = False
    db_session.commit()

    response = client.get(
        ME_URL,
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_get_me_deleted_user(client, db_session):
    register_user(client)
    token = login_user(client)

    user = db_session.scalar(
        select(User).where(
            User.email == TEST_USER["email"]
        )
    )

    db_session.delete(user)
    db_session.commit()

    response = client.get(
        ME_URL,
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401
