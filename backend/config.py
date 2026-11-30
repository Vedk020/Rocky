"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _normalize_database_url(raw_url: str) -> str:
    """Normalize Postgres URLs from hosting providers for SQLAlchemy + psycopg v3."""
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


@dataclass(frozen=True)
class Settings:
    """Backend configuration settings."""

    app_name: str = "Chusss Chess API"
    database_url: str = _normalize_database_url(
        os.getenv("DATABASE_URL", "sqlite:///./chusss.db")
    )
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "change-me-in-production-secret-key")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
    default_time_control_seconds: int = int(os.getenv("DEFAULT_TIME_CONTROL_SECONDS", "600"))
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "*").split(",")
        if origin.strip()
    )


settings = Settings()
