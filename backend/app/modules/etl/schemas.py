from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pyspark.sql.types import (
    BooleanType,
    DateType,
    DecimalType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

MONEY_DECIMAL_TYPE = DecimalType(19, 2)

EXTRACTION_INPUT_SCHEMA = StructType(
    [
        StructField("source_record_id", StringType(), False),
        StructField("extraction_run_id", StringType(), False),
        StructField("document_id", StringType(), False),
        StructField("import_batch_id", StringType(), False),
        StructField("sequence_number", IntegerType(), False),
        StructField("record_type", StringType(), False),
        StructField("source_page", IntegerType(), True),
        StructField("source_row", IntegerType(), True),
        StructField("source_sheet", StringType(), True),
        StructField("raw_json", StringType(), False),
        StructField("candidate_json", StringType(), False),
        StructField("extraction_review_required", BooleanType(), False),
        StructField("extraction_warnings_json", StringType(), False),
        StructField("account_id", StringType(), True),
        StructField("statement_start_date", StringType(), True),
        StructField("statement_end_date", StringType(), True),
    ]
)

EXISTING_TXN_SCHEMA = StructType(
    [
        StructField("existing_txn_id", StringType(), False),
        StructField("existing_account_id", StringType(), False),
        StructField("existing_txn_date", DateType(), False),
        StructField("existing_direction", StringType(), False),
        StructField("existing_amount", MONEY_DECIMAL_TYPE, False),
        StructField("existing_reference", StringType(), True),
    ]
)

PRIOR_STAGED_SCHEMA = StructType(
    [
        StructField("prior_import_id", StringType(), False),
        StructField("prior_source_record_id", StringType(), True),
        StructField("prior_fingerprint", StringType(), False),
    ]
)


class EtlRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    import_batch_id: UUID
    pipeline_version: str
    processing_status: str
    input_record_count: int
    accepted_count: int
    duplicate_count: int
    review_required_count: int
    rejected_count: int
    reconciliation_status: str
    reconciliation_results: dict[str, Any]
    validation_failures: list[dict[str, Any]]
    duration_ms: int
    error_summary: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class EtlTriggerResponse(BaseModel):
    etl_run: EtlRunResponse
    import_batch_status: str
