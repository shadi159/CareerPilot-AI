
import secrets

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture(scope="session")
def test_engine():
    url = settings.test_database_url

    # Safety checks
    if url.database != "careerpilot_test_db":
        raise RuntimeError("Invalid test database")

    if url.database == settings.POSTGRES_DB:
        raise RuntimeError(
            "Test and development databases must be different"
        )

    engine = create_engine(
        url,
        pool_pre_ping=True
    )

    try:
        with engine.connect() as connection:
            actual_db = connection.execute(
                text("SELECT current_database()")
            ).scalar_one()

            if actual_db != "careerpilot_test_db":
                raise RuntimeError("Unsafe database connection")

        Base.metadata.create_all(bind=engine)

        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    TestingSessionLocal = sessionmaker(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint"
    )

    session = TestingSessionLocal()

    try:
        yield session

    finally:
        session.close()

        if transaction.is_active:
            transaction.rollback()

        connection.close()


@pytest.fixture
def client(db_session, monkeypatch):
    monkeypatch.setattr(
        settings,
        "JWT_SECRET_KEY",
        SecretStr(secrets.token_hex(32))
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(get_db, None)
