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
    azure_database_url: str | None = Field(default=None, alias="AZURE_DATABASE_URL")
    supabase_database_url: str | None = Field(default=None, alias="SUPABASE_DATABASE_URL")
    db_pool_size: int = Field(default=5, ge=1, le=50, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=5, ge=0, le=50, alias="DB_MAX_OVERFLOW")
    db_connect_timeout_seconds: int = Field(
        default=5,
        ge=1,
        le=60,
        alias="DB_CONNECT_TIMEOUT_SECONDS",
    )
    db_primary_failure_cooldown_seconds: int = Field(
        default=30,
        ge=0,
        le=3600,
        alias="DB_PRIMARY_FAILURE_COOLDOWN_SECONDS",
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
    applicationinsights_connection_string: str | None = Field(
        default=None, alias="APPLICATIONINSIGHTS_CONNECTION_STRING"
    )

    # Authentication & JWT Settings
    jwt_secret_key: str | None = Field(default=None, alias="JWT_SECRET_KEY")
    jwt_algorithm: Literal["HS256"] = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_issuer: str = Field(default="fiscally-api", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="fiscally-client", alias="JWT_AUDIENCE")
    access_token_expire_minutes: int = Field(
        default=60, ge=1, le=1440, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    refresh_token_expire_days: int = Field(
        default=30, ge=1, le=90, alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    auth_cookie_secure: bool = Field(default=False, alias="AUTH_COOKIE_SECURE")

    # Document Storage & Upload Settings
    storage_provider: Literal["local", "azure_blob"] = Field(
        default="local", alias="STORAGE_PROVIDER"
    )
    local_storage_root: str = Field(default="./storage", alias="LOCAL_STORAGE_ROOT")
    azure_storage_connection_string: str | None = Field(
        default=None, alias="AZURE_STORAGE_CONNECTION_STRING"
    )
    azure_storage_account_url: str | None = Field(
        default=None, alias="AZURE_STORAGE_ACCOUNT_URL"
    )
    azure_storage_account_key: str | None = Field(
        default=None, alias="AZURE_STORAGE_ACCOUNT_KEY"
    )
    azure_storage_container: str = Field(
        default="fiscally-documents", alias="AZURE_STORAGE_CONTAINER"
    )
    azure_storage_prefix: str = Field(default="", alias="AZURE_STORAGE_PREFIX")
    max_upload_size_mb: int = Field(default=20, ge=1, le=100, alias="MAX_UPLOAD_SIZE_MB")
    max_files_per_upload: int = Field(default=5, ge=1, le=20, alias="MAX_FILES_PER_UPLOAD")
    allowed_upload_extensions: list[str] = Field(
        default_factory=lambda: ["pdf", "csv", "xlsx", "png", "jpg", "jpeg"],
        alias="ALLOWED_UPLOAD_EXTENSIONS",
    )

    # Document Extraction & OCR Settings
    ocr_enabled: bool = Field(default=True, alias="OCR_ENABLED")
    tesseract_cmd: str | None = Field(default=None, alias="TESSERACT_CMD")
    ocr_language: str = Field(default="eng", alias="OCR_LANGUAGE")
    ocr_min_confidence: int = Field(default=70, ge=0, le=100, alias="OCR_MIN_CONFIDENCE")
    ocr_render_dpi: int = Field(default=200, ge=72, le=600, alias="OCR_RENDER_DPI")
    max_document_pages: int = Field(default=100, ge=1, le=1000, alias="MAX_DOCUMENT_PAGES")
    max_extracted_rows: int = Field(default=50000, ge=1, le=200000, alias="MAX_EXTRACTED_ROWS")
    max_image_pixels: int = Field(default=25000000, ge=100000, alias="MAX_IMAGE_PIXELS")
    extraction_timeout_seconds: int = Field(
        default=120, ge=5, le=600, alias="EXTRACTION_TIMEOUT_SECONDS"
    )

    # PySpark Analytics ETL Settings
    spark_app_name: str = Field(default="FiscallyAnalyticsETL", alias="SPARK_APP_NAME")
    spark_master: str = Field(default="local[2]", alias="SPARK_MASTER")
    spark_driver_memory: str = Field(default="1g", alias="SPARK_DRIVER_MEMORY")
    spark_shuffle_partitions: int = Field(default=4, ge=1, le=200, alias="SPARK_SHUFFLE_PARTITIONS")
    spark_ui_port: int = Field(default=4040, ge=1024, le=65535, alias="SPARK_UI_PORT")

    # Stage 14 - Groq Generative AI Assistant Settings
    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")
    groq_api_base_url: str = Field(
        default="https://api.groq.com/openai/v1", alias="GROQ_API_BASE_URL"
    )
    groq_model_preferences: list[str] = Field(
        default_factory=lambda: [
            "qwen/qwen3.8-27b",
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ],
        alias="GROQ_MODEL_PREFERENCES",
    )
    groq_model_cache_ttl_seconds: int = Field(
        default=300, ge=0, le=86400, alias="GROQ_MODEL_CACHE_TTL_SECONDS"
    )
    groq_timeout_seconds: float = Field(
        default=30.0, ge=1.0, le=120.0, alias="GROQ_TIMEOUT_SECONDS"
    )
    groq_max_tokens: int = Field(default=1200, ge=64, le=8192, alias="GROQ_MAX_TOKENS")
    groq_temperature: float = Field(default=0.2, ge=0.0, le=2.0, alias="GROQ_TEMPERATURE")
    groq_max_history_messages: int = Field(
        default=20, ge=1, le=100, alias="GROQ_MAX_HISTORY_MESSAGES"
    )
    groq_max_tool_rounds: int = Field(default=4, ge=1, le=10, alias="GROQ_MAX_TOOL_ROUNDS")
    groq_allow_preview_models: bool = Field(
        default=False, alias="GROQ_ALLOW_PREVIEW_MODELS"
    )

    @field_validator(
        "database_url",
        "azure_database_url",
        "supabase_database_url",
        mode="before",
    )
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

    @field_validator(
        "azure_storage_connection_string",
        "azure_storage_account_url",
        "azure_storage_account_key",
        "applicationinsights_connection_string",
        mode="before",
    )
    @classmethod
    def _empty_optional_secret_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("azure_storage_prefix", "azure_storage_container")
    @classmethod
    def _strip_azure_storage_value(cls, value: str) -> str:
        return value.strip().strip("/")

    @field_validator("azure_storage_container")
    @classmethod
    def _validate_azure_storage_container(cls, value: str) -> str:
        if not value:
            raise ValueError("AZURE_STORAGE_CONTAINER must not be empty.")
        return value.lower()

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

    @field_validator("tesseract_cmd", mode="before")
    @classmethod
    def _empty_tesseract_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("allowed_upload_extensions")
    @classmethod
    def _normalise_extensions(cls, value: list[str]) -> list[str]:
        return [ext.strip().lower().lstrip(".") for ext in value if ext.strip()]

    @field_validator("groq_api_key", mode="before")
    @classmethod
    def _empty_groq_key_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("groq_api_base_url")
    @classmethod
    def _validate_groq_base_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("https://", "http://")):
            raise ValueError("GROQ_API_BASE_URL must be an http(s) URL.")
        return cleaned

    @field_validator("groq_model_preferences")
    @classmethod
    def _normalise_groq_models(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for item in value:
            model = str(item).strip()
            if model and model not in seen:
                seen.append(model)
        return seen

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def primary_database_url(self) -> str | None:
        """Azure PostgreSQL is primary when configured, else legacy DATABASE_URL."""
        return self.azure_database_url or self.database_url

    @property
    def fallback_database_url(self) -> str | None:
        """Supabase PostgreSQL fallback for dual-database mode."""
        if not self.azure_database_url:
            return None
        if self.supabase_database_url and self.supabase_database_url != self.azure_database_url:
            return self.supabase_database_url
        if (
            self.database_url
            and self.database_url != self.azure_database_url
            and not self.supabase_database_url
        ):
            return self.database_url
        return None

    @property
    def migration_database_urls(self) -> list[str]:
        urls: list[str] = []
        for url in (self.primary_database_url, self.fallback_database_url):
            if url and url not in urls:
                urls.append(url)
        return urls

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
