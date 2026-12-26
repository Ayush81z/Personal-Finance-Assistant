from datetime import date, datetime
from typing import Any
from uuid import UUID

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class Document(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_documents_id_user"),
        ForeignKeyConstraint(
            ["data_source_id", "user_id"],
            ["data_sources.id", "data_sources.user_id"],
            ondelete="SET NULL",
            name="fk_documents_source_user",
        ),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="SET NULL",
            name="fk_documents_account_user",
        ),
        CheckConstraint("file_size >= 0", name="ck_documents_file_size_non_neg"),
        CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_documents_period_range",
        ),
        CheckConstraint(
            "verification_status IN ('verified', 'needs_review', 'missing')",
            name="ck_documents_verification_status",
        ),
        CheckConstraint(
            "processing_status IN ('uploaded', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'review_required', 'ready_for_import', 'importing', 'completed', 'failed', 'archived')",
            name="ck_documents_processing_status",
        ),
        Index("ix_documents_user_type", "user_id", "document_type"),
        Index(
            "uq_documents_user_active_checksum",
            "user_id",
            "file_checksum",
            unique=True,
            postgresql_where=text("archived_at IS NULL AND file_checksum IS NOT NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(48), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    file_extension: Mapped[str | None] = mapped_column(String(16), nullable=True)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    file_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    storage_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="local")
    storage_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    financial_period: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_source_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_extraction"
    )
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="needs_review"
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DataSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "data_sources"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_data_sources_id_user"),
        ForeignKeyConstraint(
            ["linked_account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="SET NULL",
            name="fk_data_sources_account_user",
        ),
        CheckConstraint("status IN ('active', 'archived')", name="ck_data_sources_status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    linked_account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")


class ImportBatch(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "import_batches"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_import_batches_id_user"),
        ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["data_sources.id", "data_sources.user_id"],
            ondelete="RESTRICT",
            name="fk_import_batches_source_user",
        ),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="SET NULL",
            name="fk_import_batches_document_user",
        ),
        CheckConstraint(
            "processing_status IN ('uploaded', 'queued', 'pending_extraction', 'extracting', 'extracted', 'transforming', 'awaiting_review', 'review_required', 'ready_for_import', 'importing', 'completed', 'partially_completed', 'failed', 'archived', 'reversed')",
            name="ck_import_batches_status",
        ),
        CheckConstraint(
            "dispatch_status IN ('pending_dispatch', 'dispatched', 'dispatch_failed', 'completed')",
            name="ck_import_batches_dispatch_status",
        ),
        CheckConstraint(
            "total_records >= 0 AND accepted_records >= 0 AND duplicate_records >= 0 AND rejected_records >= 0 AND review_required_records >= 0",
            name="ck_import_batches_counts_non_neg",
        ),
        CheckConstraint(
            "total_records = accepted_records + duplicate_records + rejected_records + review_required_records",
            name="ck_import_batches_counts_partition",
        ),
        Index("ix_import_batches_user_status", "user_id", "processing_status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    document_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    import_type: Mapped[str] = mapped_column(String(40), nullable=False, default="document_upload")
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False)
    airflow_dag_run_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    dispatch_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_dispatch"
    )
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    review_required_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reversed_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approval_idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)


class ImportRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "import_records"
    __table_args__ = (
        UniqueConstraint("import_id", "source_row_number", name="uq_import_records_batch_row"),
        CheckConstraint("source_row_number >= 1", name="ck_import_records_row_num_pos"),
        CheckConstraint(
            "validation_status IN ('accepted', 'duplicate', 'rejected', 'review_required')",
            name="ck_import_records_status",
        ),
        CheckConstraint(
            "review_decision IN ('pending', 'approved', 'excluded', 'matched_existing', 'loaded', 'reversed')",
            name="ck_import_records_review_decision",
        ),
        CheckConstraint(
            "duplicate_resolution IS NULL OR duplicate_resolution IN ('keep_separate', 'link_existing', 'skip_duplicate', 'merge_transfer')",
            name="ck_import_records_dup_resolution",
        ),
    )

    import_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("import_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    transformed_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    user_corrections: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    record_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    validation_errors: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    matched_transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_account_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("financial_accounts.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_category_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transaction_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_decision: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending"
    )
    duplicate_resolution: Mapped[str | None] = mapped_column(String(24), nullable=True)
    loaded_record_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    loaded_record_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


# Enforceable composite-FK document association tables (no unconstrained polymorphic IDs)


class DocumentTransactionLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_transaction_links"
    __table_args__ = (
        UniqueConstraint("document_id", "transaction_id", name="uq_doc_txn_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_txn_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["transaction_id", "user_id"],
            ["transactions.id", "transactions.user_id"],
            ondelete="CASCADE",
            name="fk_doc_txn_link_txn_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    transaction_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DocumentIncomeSourceLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_income_source_links"
    __table_args__ = (
        UniqueConstraint("document_id", "income_source_id", name="uq_doc_inc_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_inc_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["income_source_id", "user_id"],
            ["income_sources.id", "income_sources.user_id"],
            ondelete="CASCADE",
            name="fk_doc_inc_link_inc_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    income_source_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DocumentCommitmentLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_commitment_links"
    __table_args__ = (
        UniqueConstraint("document_id", "commitment_id", name="uq_doc_com_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_com_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["commitment_id", "user_id"],
            ["recurring_commitments.id", "recurring_commitments.user_id"],
            ondelete="CASCADE",
            name="fk_doc_com_link_com_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    commitment_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DocumentAssetLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_asset_links"
    __table_args__ = (
        UniqueConstraint("document_id", "asset_id", name="uq_doc_ast_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_ast_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["asset_id", "user_id"],
            ["assets.id", "assets.user_id"],
            ondelete="CASCADE",
            name="fk_doc_ast_link_ast_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DocumentLiabilityLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_liability_links"
    __table_args__ = (
        UniqueConstraint("document_id", "liability_id", name="uq_doc_liab_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_liab_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["liability_id", "user_id"],
            ["liabilities.id", "liabilities.user_id"],
            ondelete="CASCADE",
            name="fk_doc_liab_link_liab_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    liability_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class DocumentGoalLink(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "document_goal_links"
    __table_args__ = (
        UniqueConstraint("document_id", "goal_id", name="uq_doc_goal_link"),
        ForeignKeyConstraint(
            ["document_id", "user_id"],
            ["documents.id", "documents.user_id"],
            ondelete="CASCADE",
            name="fk_doc_goal_link_doc_user",
        ),
        ForeignKeyConstraint(
            ["goal_id", "user_id"],
            ["financial_goals.id", "financial_goals.user_id"],
            ondelete="CASCADE",
            name="fk_doc_goal_link_goal_user",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    goal_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
