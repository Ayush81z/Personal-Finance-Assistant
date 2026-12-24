import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_settings_defaults_without_database_url() -> None:
    settings = Settings(DATABASE_URL="")
    assert settings.app_name == "Fiscally"
    assert settings.app_version == "0.1.0"
    assert settings.api_prefix == "/api/v1"
    assert settings.database_url is None
    assert settings.cors_origins == ["http://localhost:5173"]


def test_settings_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(CORS_ORIGINS=["*"])


def test_settings_rejects_invalid_api_prefix() -> None:
    with pytest.raises(ValidationError):
        Settings(API_PREFIX="api/v1")


def test_settings_normalises_postgres_schemes_to_psycopg3() -> None:
    s1 = Settings(DATABASE_URL="postgresql://user:pass@localhost:5432/db")
    s2 = Settings(DATABASE_URL="postgres://user:pass@localhost:5432/db")
    assert s1.database_url == "postgresql+psycopg://user:pass@localhost:5432/db"
    assert s2.database_url == "postgresql+psycopg://user:pass@localhost:5432/db"
