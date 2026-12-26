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

    # Document Storage & Upload Settings
    storage_provider: Literal["local", "azure_blob"] = Field(
        default="local", alias="STORAGE_PROVIDER"
    )
    local_storage_root: str = Field(default="./storage", alias="LOCAL_STORAGE_ROOT")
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

    # PySpark ETL Settings
    spark_app_name: str = Field(default="FiscallyETL", alias="SPARK_APP_NAME")
    spark_master: str = Field(default="local[2]", alias="SPARK_MASTER")
    spark_driver_memory: str = Field(default="1g", alias="SPARK_DRIVER_MEMORY")
    spark_shuffle_partitions: int = Field(default=4, ge=1, le=200, alias="SPARK_SHUFFLE_PARTITIONS")
    etl_reconciliation_tolerance: str = Field(default="0.01", alias="ETL_RECONCILIATION_TOLERANCE")
    spark_event_log_enabled: bool = Field(default=True, alias="SPARK_EVENT_LOG_ENABLED")
    spark_event_log_dir: str = Field(
        default="./storage/spark-events", alias="SPARK_EVENT_LOG_DIR"
    )
    etl_artifacts_root: str = Field(
        default="./storage/etl-artifacts", alias="ETL_ARTIFACTS_ROOT"
    )

    # Apache Airflow Orchestration Settings
    airflow_enabled: bool = Field(default=False, alias="AIRFLOW_ENABLED")
    airflow_api_base_url: str = Field(
        default="http://localhost:8080/api/v2", alias="AIRFLOW_API_BASE_URL"
    )
    airflow_api_username: str = Field(default="airflow", alias="AIRFLOW_API_USERNAME")
    airflow_api_password: str = Field(default="airflow", alias="AIRFLOW_API_PASSWORD")
    airflow_ingestion_dag_id: str = Field(
        default="financial_document_ingestion", alias="AIRFLOW_INGESTION_DAG_ID"
    )
    airflow_recovery_schedule: str = Field(
        default="*/5 * * * *", alias="AIRFLOW_RECOVERY_SCHEDULE"
    )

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

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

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
