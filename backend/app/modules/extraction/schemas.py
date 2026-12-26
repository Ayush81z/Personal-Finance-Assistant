from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ExtractedRecordDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence_number: int
    record_type: str
    raw_values: dict[str, Any]
    candidate_values: dict[str, Any]
    source_page: int | None = None
    source_row: int | None = None
    source_sheet: str | None = None
    quality_score: float | None = None
    quality_status: str
    missing_fields: list[str]
    warnings: list[str]
    review_required: bool


class ExtractionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    import_batch_id: UUID | None = None
    document_category: str
    file_format: str
    extraction_method: str
    extractor_version: str
    parser_profile: str
    parser_version: str
    extraction_status: str
    document_metadata: dict[str, Any]
    warnings: list[str]
    unmapped_fields: list[str]
    total_records: int
    review_required_count: int
    duration_ms: int
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ExtractionTriggerResponse(BaseModel):
    run: ExtractionRunResponse
    records_preview: list[ExtractedRecordDTO]
