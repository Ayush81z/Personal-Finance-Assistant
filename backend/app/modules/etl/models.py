from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.db.base import MONETARY_NUMERIC, Base, UUIDPrimaryKeyMixin, utc_now
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class EtlRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "etl_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["import_batches.id", "import_batches.user_id"],
            ondelete="CASCADE",
            name="fk_etl_runs_batch_user",
        ),
        CheckConstraint(
            "processing_status IN ('running', 'completed', 'partially_completed', 'review_required', 'failed')",
            name="ck_etl_runs_status",
        ),
        CheckConstraint(
            "reconciliation_status IN ('matched', 'mismatched', 'not_assessable')",
            name="ck_etl_runs_reconciliation_status",
        ),
        CheckConstraint(
            "input_record_count >= 0 AND accepted_count >= 0 AND duplicate_count >= 0 AND review_required_count >= 0 AND rejected_count >= 0",
            name="ck_etl_runs_counts_non_neg",
        ),
        CheckConstraint(
            "input_record_count = accepted_count + duplicate_count + review_required_count + rejected_count",
            name="ck_etl_runs_counts_partition",
        ),
        Index("ix_etl_runs_batch_started", "import_batch_id", "started_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    import_batch_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(32), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False)
    input_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    review_required_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reconciliation_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_assessable"
    )
    reconciliation_results: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    validation_failures: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MonthlyAnalytics(UUIDPrimaryKeyMixin, Base):
    """PySpark-computed monthly income, expenditure, savings, category breakdown, and ML features."""

    __tablename__ = "monthly_analytics"
    __table_args__ = (
        UniqueConstraint("user_id", "month_key", name="uq_monthly_analytics_user_month"),
        Index("ix_monthly_analytics_user_month", "user_id", "month_key"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    month_key: Mapped[str] = mapped_column(String(7), nullable=False)
    total_income: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False, default=0)
    total_expenditure: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False, default=0)
    net_savings: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False, default=0)
    savings_rate: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False, default=0)
    transaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    top_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    category_breakdown: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    ml_features: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
