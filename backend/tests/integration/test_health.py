
from unittest.mock import patch

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings


def test_root_endpoint(client):
    response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "message": "Welcome to CareerPilot AI",
        "version": settings.APP_VERSION,
    }


def test_application_health(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "service": "CareerPilot AI Backend",
    }


def test_database_health_connected(client):
    response = client.get(
        "/api/v1/health/database"
    )

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }


def test_database_health_connection_failure(
    client,
    db_session,
):
    with patch.object(
        db_session,
        "execute",
        side_effect=SQLAlchemyError(
            "Simulated database connection failure"
        ),
    ):
        response = client.get(
            "/api/v1/health/database"
        )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Database connection failed"
    }

    assert (
        "Simulated database connection failure"
        not in response.text
    )
