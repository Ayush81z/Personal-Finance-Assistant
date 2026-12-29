from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

RecordLinkTypeLiteral = Literal[
    "transaction",
    "income_source",
    "commitment",
    "asset",
    "liability",
    "goal",
]


# --- Documents ---


class DocumentUpdate(BaseModel):
    original_filename: str | None = Field(default=None, min_length=1, max_length=255)
    document_type: str | None = Field(default=None, min_length=1, max_length=48)
    period_start: date | None = None
    period_end: date | None = None
    verification_status: Literal["needs_review", "verified", "corrected"] | None = None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    original_filename: str
    document_type: str
    mime_type: str | None = None
    file_extension: str | None = None
    file_size: int
    file_checksum: str | None = None
    storage_provider: str = "local"
    storage_reference: str | None = None
    financial_period: str | None = None
    data_source_id: UUID | None = None
    account_id: UUID | None = None
    period_start: date | None = None
    period_end: date | None = None
    processing_status: str = "pending_extraction"
    verification_status: str
    uploaded_at: datetime
    archived_at: datetime | None = None


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    import_batch_id: UUID | None = None
    original_filename: str
    file_size: int
    document_category: str
    mime_type: str | None = None
    file_extension: str | None = None
    file_checksum: str
    processing_status: str
    verification_status: str
    uploaded_at: datetime
    is_duplicate: bool = False


class DocumentStatusResponse(BaseModel):
    document_id: UUID
    processing_status: str
    verification_status: str
    is_archived: bool
    latest_import_batch_id: UUID | None = None
    latest_import_status: str | None = None
    uploaded_at: datetime


class DocumentLinkCreate(BaseModel):
    record_type: RecordLinkTypeLiteral
    record_id: UUID


class DocumentLinkResponse(BaseModel):
    id: UUID
    document_id: UUID
    record_type: RecordLinkTypeLiteral
    record_id: UUID
    created_at: datetime


# --- Data Sources & Imports ---


class DataSourceCreate(BaseModel):
    source_name: str = Field(min_length=1, max_length=160)
    source_type: str = Field(min_length=1, max_length=40)
    linked_account_id: UUID | None = None


class DataSourceUpdate(BaseModel):
    source_name: str | None = Field(default=None, min_length=1, max_length=160)
    source_type: str | None = Field(default=None, min_length=1, max_length=40)
    linked_account_id: UUID | None = None


class DataSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    source_name: str
    source_type: str
    linked_account_id: UUID | None = None
    status: str
    created_at: datetime
    updated_at: datetime


class ImportBatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    source_id: UUID | None = None
    document_id: UUID | None = None
    import_type: str = "document_upload"
    processing_status: str
    airflow_dag_run_id: str | None = None
    dispatch_status: str = "pending_dispatch"
    total_records: int
    accepted_records: int
    duplicate_records: int
    rejected_records: int
    review_required_records: int
    started_at: datetime
    completed_at: datetime | None = None
    error_summary: str | None = None


class ImportRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_id: UUID
    source_row_number: int
    raw_payload: dict[str, Any]
    transformed_payload: dict[str, Any] | None = None
    record_fingerprint: str
    validation_status: str
    validation_errors: dict[str, Any] | None = None
    matched_transaction_id: UUID | None = None
    created_at: datetime
