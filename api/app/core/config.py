from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import EmailStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # -- Database -----------------------------------------------------
    # Pooled connection, used by the app at request time.
    database_url: str = Field(alias="DATABASE_URL")
    # Direct (non-pooled) connection, used only by Alembic for DDL.
    database_migration_url: str = Field(alias="DATABASE_MIGRATION_URL")

    # -- Auth -----------------------------------------------------------
    jwt_secret: str = Field(alias="JWT_SECRET", min_length=32)
    cookie_secure: bool = Field(default=False, alias="COOKIE_SECURE")

    # -- Storage ----------------------------------------------------------
    storage_backend: Literal["local", "s3"] = Field(default="local", alias="STORAGE_BACKEND")
    storage_local_path: Path = Field(default=Path("./var/uploads"), alias="STORAGE_LOCAL_PATH")

    # -- Email ----------------------------------------------------------
    email_provider: Literal["file", "smtp"] = Field(default="file", alias="EMAIL_PROVIDER")
    email_file_path: Path = Field(default=Path("./var/emails"), alias="EMAIL_FILE_PATH")
    smtp_host: str = Field(default="localhost", alias="SMTP_HOST")
    smtp_port: int = Field(default=1025, alias="SMTP_PORT")
    # Unset by default (Mailpit needs neither). Set both to authenticate
    # against a real provider (Gmail, Mailtrap, SES SMTP, etc.).
    smtp_username: str | None = Field(default=None, alias="SMTP_USERNAME")
    smtp_password: str | None = Field(default=None, alias="SMTP_PASSWORD")
    # Implicit TLS (typically port 465) vs. STARTTLS (typically port 587).
    # Most real providers want start_tls=true on 587; Mailpit wants neither.
    smtp_use_tls: bool = Field(default=False, alias="SMTP_USE_TLS")
    smtp_start_tls: bool = Field(default=False, alias="SMTP_START_TLS")
    email_from_address: str = Field(default="no-reply@alma-leads.local", alias="EMAIL_FROM_ADDRESS")
    attorney_notification_email: EmailStr = Field(alias="ATTORNEY_NOTIFICATION_EMAIL")
    # Base URL of the internal Next.js app, used to build the "view lead"
    # link in the attorney notification email.
    frontend_base_url: str = Field(default="http://localhost:3000", alias="FRONTEND_BASE_URL")

    # -- Seed users -------------------------------------------------------
    seed_admin_email: EmailStr = Field(alias="SEED_ADMIN_EMAIL")
    seed_admin_password: str = Field(alias="SEED_ADMIN_PASSWORD", min_length=8)
    seed_attorney_email: EmailStr = Field(alias="SEED_ATTORNEY_EMAIL")
    seed_attorney_password: str = Field(alias="SEED_ATTORNEY_PASSWORD", min_length=8)

    # -- Uploads / rate limiting ------------------------------------------
    max_upload_bytes: int = Field(default=5_242_880, alias="MAX_UPLOAD_BYTES")
    rate_limit_per_hour: int = Field(default=30, alias="RATE_LIMIT_PER_HOUR")

    # -- App ------------------------------------------------------------
    environment: Literal["development", "test", "production"] = Field(
        default="development", alias="ENVIRONMENT"
    )
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
