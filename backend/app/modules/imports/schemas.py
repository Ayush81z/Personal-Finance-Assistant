from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ImportRecordReviewItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_id: UUID
    source_row_number: int
    raw_payload: dict[str, Any]
    transformed_payload: dict[str, Any] | None
    user_corrections: dict[str, Any] | None
    effective_payload: dict[str, Any]
    record_fingerprint: str
    validation_status: str
    validation_errors: dict[str, Any] | None
    matched_transaction_id: UUID | None
    assigned_account_id: UUID | None
    assigned_category_id: UUID | None
    review_decision: str
    duplicate_resolution: str | None
    loaded_record_type: str | None
    loaded_record_id: UUID | None
    review_notes: str | None
    reconciliation_matches: list[dict[str, Any]] = Field(default_factory=list)


class ImportBatchReviewDetail(BaseModel):
    id: UUID
    user_id: UUID
    document_id: UUID | None
    document_type: str | None
    original_filename: str | None
    processing_status: str
    review_version: int
    total_records: int
    accepted_records: int
    duplicate_records: int
    rejected_records: int
    review_required_records: int
    reconciliation_status: str
    reconciliation_results: dict[str, Any]
    approved_at: datetime | None
    reversed_at: datetime | None
    records: list[ImportRecordReviewItem]


class ImportRecordCorrectionRequest(BaseModel):
    transaction_date: date | None = None
    description: str | None = Field(default=None, max_length=255)
    amount: Decimal | None = Field(default=None, gt=0)
    direction: Literal["credit", "debit"] | None = None
    transaction_type: str | None = None
    account_id: UUID | None = None
    category_id: UUID | None = None
    principal_amount: Decimal | None = Field(default=None, ge=0)
    interest_amount: Decimal | None = Field(default=None, ge=0)
    external_reference: str | None = Field(default=None, max_length=160)
    target_asset_id: UUID | None = None
    target_liability_id: UUID | None = None
    target_income_source_id: UUID | None = None
    record_kind: str | None = None
    review_notes: str | None = Field(default=None, max_length=1000)


class ImportDuplicateResolutionRequest(BaseModel):
    resolution: Literal["keep_separate", "link_existing", "skip_duplicate", "merge_transfer"]
    matched_transaction_id: UUID | None = None
    target_account_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=1000)


class ImportRecordDecisionRequest(BaseModel):
    decision: Literal["approved", "excluded", "pending"]
    notes: str | None = Field(default=None, max_length=1000)


class BulkImportDecisionRequest(BaseModel):
    decision: Literal["approved", "excluded"]
    record_ids: list[UUID] | None = None
    only_eligible: bool = True
    notes: str | None = Field(default=None, max_length=1000)


class ImportPreviewItem(BaseModel):
    import_record_id: UUID
    source_row_number: int
    action: str
    target_type: str
    description: str | None
    amount: str | None
    direction: str | None
    account_id: UUID | None
    matched_transaction_id: UUID | None = None
    notes: str | None = None


class ImportPreviewResponse(BaseModel):
    import_batch_id: UUID
    review_version: int
    document_type: str | None
    can_approve: bool
    blocking_reasons: list[str]
    selected_for_import: list[ImportPreviewItem]
    excluded_or_skipped: list[ImportPreviewItem]
    matched_existing: list[ImportPreviewItem]
    unresolved_records: list[ImportPreviewItem]
    expected_financial_impact: dict[str, Any]
    remaining_reconciliation_differences: dict[str, Any]


class ImportApprovalRequest(BaseModel):
    expected_review_version: int = Field(ge=1)
    idempotency_key: str | None = Field(default=None, max_length=128)


class ImportApprovalResponse(BaseModel):
    import_batch_id: UUID
    audit_id: UUID
    processing_status: str
    review_version: int
    created_records_count: int
    linked_evidence_count: int
    expected_impact: dict[str, Any]
    actual_impact: dict[str, Any]
    verification_status: str
    verification_report: dict[str, Any]
    approved_at: datetime


class ImportReversalRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class ImportReversalResponse(BaseModel):
    import_batch_id: UUID
    audit_id: UUID
    processing_status: str
    reversed_records_count: int
    unlinked_evidence_count: int
    reversed_at: datetime


class ImportAuditEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_batch_id: UUID
    review_version: int
    action: str
    expected_impact: dict[str, Any]
    actual_impact: dict[str, Any]
    verification_status: str
    verification_report: dict[str, Any]
    created_at: datetime


class ImportAppliedRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    import_batch_id: UUID
    import_record_id: UUID
    document_id: UUID | None
    action_type: str
    target_table: str
    target_record_id: UUID
    transfer_group_id: UUID | None
    snapshot_payload: dict[str, Any]
    reversed_at: datetime | None
    created_at: datetime
