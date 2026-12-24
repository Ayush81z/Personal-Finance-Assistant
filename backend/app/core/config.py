from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralised application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Fiscally", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    app_env: Literal["development", "testing", "production"] = Field(
        default="development",
        alias="APP_ENV",
    )
    debug: bool = Field(default=False, alias="DEBUG")
    api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")

    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    db_pool_size: int = Field(default=5, ge=1, le=50, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=5, ge=0, le=50, alias="DB_MAX_OVERFLOW")
    db_connect_timeout_seconds: int = Field(
        default=5,
        ge=1,
        le=60,
        alias="DB_CONNECT_TIMEOUT_SECONDS",
    )
    db_ssl_mode: str = Field(default="require", alias="DB_SSL_MODE")

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        alias="CORS_ORIGINS",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )

    # Authentication & JWT Settings
    jwt_secret_key: str | None = Field(default=None, alias="JWT_SECRET_KEY")
    jwt_algorithm: Literal["HS256"] = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_issuer: str = Field(default="fiscally-api", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="fiscally-client", alias="JWT_AUDIENCE")
    access_token_expire_minutes: int = Field(
        default=15, ge=1, le=120, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    refresh_token_expire_days: int = Field(
        default=7, ge=1, le=90, alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    auth_cookie_secure: bool = Field(default=False, alias="AUTH_COOKIE_SECURE")

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalise_database_url(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            if stripped.startswith("postgres://"):
                return f"postgresql+psycopg://{stripped[len('postgres://') :]}"
            if stripped.startswith("postgresql://"):
                return f"postgresql+psycopg://{stripped[len('postgresql://') :]}"
            return stripped
        return value

    @field_validator("jwt_secret_key", mode="before")
    @classmethod
    def _empty_jwt_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("api_prefix")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_PREFIX must start with '/'")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("cors_origins")
    @classmethod
    def _validate_cors_origins(cls, value: list[str]) -> list[str]:
        if any(origin.strip() == "*" for origin in value):
            raise ValueError("Wildcard '*' CORS origin is not allowed with credentialed requests")
        return [origin.rstrip("/") for origin in value if origin.strip()]

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.app_env == "production":
            if not self.jwt_secret_key or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires JWT_SECRET_KEY with at least 32 characters.")
            if not self.auth_cookie_secure:
                raise ValueError("Production requires AUTH_COOKIE_SECURE=true.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
