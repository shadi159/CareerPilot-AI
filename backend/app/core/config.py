
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from urllib.parse import urlsplit
import re

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "CareerPilot AI"
    APP_VERSION: str = "0.1.0"

    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_TEST_DB: str = "careerpilot_test_db"

    JWT_SECRET_KEY: SecretStr = Field(min_length=32)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        gt=0
    )

    CELERY_BROKER_URL: str = "redis://127.0.0.1:6379/0"
    LOCAL_CHAT_MODEL_ENABLED: bool = False
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_ALLOWED_ORIGIN: str = "http://localhost:8080"
    GOOGLE_COOKIE_SECURE: bool = False
    AUTOMATION_TOKEN: SecretStr | None = Field(default=None, min_length=32, max_length=256)
    MAKE_WEBHOOK_URL: SecretStr | None = None
    MAKE_WEBHOOK_KEY: SecretStr | None = None
    JOB_BOARDS_CONFIG: Path = ROOT_DIR / "backend" / "job_boards.example.json"

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @model_validator(mode="after")
    def validate_google_setup(self):
        if self.GOOGLE_CLIENT_ID:
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com",self.GOOGLE_CLIENT_ID):
                raise ValueError("Google web client ID is invalid")
            origin=urlsplit(self.GOOGLE_ALLOWED_ORIGIN)
            if (not origin.hostname or origin.username or origin.password or origin.path or
                origin.query or origin.fragment or origin.scheme not in {"http","https"}):
                raise ValueError("Google sign-in origin must be an exact web origin")
            if origin.scheme=="http" and origin.hostname not in {"localhost","127.0.0.1","::1"}:
                raise ValueError("Google sign-in requires HTTPS except on loopback")
            if origin.scheme=="https" and not self.GOOGLE_COOKIE_SECURE:
                raise ValueError("Secure nonce cookie required for HTTPS")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB
        )


    @property
    def test_database_url(self) -> URL:
        return self.database_url.set(
            database=self.POSTGRES_TEST_DB
        )


settings = Settings()
