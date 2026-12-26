from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class ImportAppliedRecord(UUIDPrimaryKeyMixin, Base):
    """Audit trail of every financial record or evidence link created by an approved import."""

    __tablename__ = "import_applied_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["import_batches.id", "import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_import_applied_batch_user",
        ),
        CheckConstraint(
            "action_type IN ('created', 'linked_evidence')",
            name="ck_import_applied_action_type",
        ),
        Index("ix_import_applied_batch_active", "import_batch_id", "reversed_at"),
        Index("ix_import_applied_target", "target_table", "target_record_id"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    import_batch_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    import_record_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("import_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_type: Mapped[str] = mapped_column(String(24), nullable=False)
    target_table: Mapped[str] = mapped_column(String(64), nullable=False)
    target_record_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    transfer_group_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    snapshot_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ImportApprovalAudit(UUIDPrimaryKeyMixin, Base):
    """Immutable audit log of import previews, approvals, outcome verifications, and reversals."""

    __tablename__ = "import_approval_audits"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_import_approval_user_idem"),
        ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["import_batches.id", "import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_import_approval_batch_user",
        ),
        CheckConstraint("action IN ('approved', 'reversed')", name="ck_import_approval_action"),
        CheckConstraint(
            "verification_status IN ('verified', 'discrepancy_detected', 'not_applicable')",
            name="ck_import_approval_verification_status",
        ),
        Index("ix_import_approval_batch_created", "import_batch_id", "created_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    import_batch_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    preview_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    expected_impact: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    actual_impact: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_report: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
