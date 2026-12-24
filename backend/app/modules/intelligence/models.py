from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.db.base import (
    MONETARY_NUMERIC,
    PERCENT_NUMERIC,
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)
from sqlalchemy import (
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
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class FinancialSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "financial_snapshots"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_financial_snapshots_id_user"),
        CheckConstraint(
            "data_coverage >= 0 AND data_coverage <= 100",
            name="ck_financial_snapshots_coverage",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    financial_period: Mapped[str] = mapped_column(String(32), nullable=False)
    total_assets: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    total_liabilities: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    net_worth: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    available_cash: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    recorded_income: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    recorded_expenditure: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(40), nullable=False)
    data_coverage: Mapped[Decimal] = mapped_column(PERCENT_NUMERIC, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class TaxAssessment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tax_assessments"
    __table_args__ = (
        CheckConstraint("tax_regime IN ('new', 'old')", name="ck_tax_assessments_regime"),
        CheckConstraint(
            "gross_income >= 0 AND eligible_deductions >= 0 AND taxable_income >= 0 AND estimated_tax >= 0 AND recorded_tds >= 0 AND advance_tax_paid >= 0",
            name="ck_tax_assessments_amounts_non_neg",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    tax_regime: Mapped[str] = mapped_column(String(16), nullable=False)
    gross_income: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    eligible_deductions: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    taxable_income: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    estimated_tax: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    recorded_tds: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    advance_tax_paid: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    rule_version: Mapped[str] = mapped_column(String(48), nullable=False)
    calculation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class TaxReserve(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tax_reserves"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_tax_reserves_id_user"),
        CheckConstraint("target_amount >= 0", name="ck_tax_reserves_target_non_neg"),
        CheckConstraint("status IN ('active', 'met', 'archived')", name="ck_tax_reserves_status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")


class TaxReserveAllocation(UUIDPrimaryKeyMixin, Base):
    """Funded tax reserve amounts are derived from allocations rather than an editable balance."""

    __tablename__ = "tax_reserve_allocations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tax_reserve_id", "user_id"],
            ["tax_reserves.id", "tax_reserves.user_id"],
            ondelete="RESTRICT",
            name="fk_tax_reserve_alloc_reserve_user",
        ),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_tax_reserve_alloc_account_user",
        ),
        CheckConstraint("allocated_amount > 0", name="ck_tax_reserve_alloc_pos"),
    )

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    tax_reserve_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    account_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    allocation_date: Mapped[date] = mapped_column(Date, nullable=False)
    transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ForecastRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (CheckConstraint("forecast_horizon > 0", name="ck_forecast_runs_horizon_pos"),)

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    forecast_type: Mapped[str] = mapped_column(String(40), nullable=False)
    forecast_horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version: Mapped[str] = mapped_column(String(48), nullable=False)
    input_snapshot_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("financial_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    execution_status: Mapped[str] = mapped_column(String(24), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ForecastValue(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "forecast_values"
    __table_args__ = (
        CheckConstraint("lower_bound <= upper_bound", name="ck_forecast_values_bounds"),
    )

    forecast_run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("forecast_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    predicted_value: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    lower_bound: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    upper_bound: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)


class FinancialScenario(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "financial_scenarios"

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    scenario_name: Mapped[str] = mapped_column(String(160), nullable=False)
    baseline_snapshot_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("financial_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    assumptions: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")


class ScenarioStrategy(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "scenario_strategies"

    scenario_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("financial_scenarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    strategy_name: Mapped[str] = mapped_column(String(120), nullable=False)
    proposed_changes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    projected_outcomes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    constraints: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    feasibility_status: Mapped[str] = mapped_column(String(24), nullable=False)


class ActionPlan(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "action_plans"

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    strategy_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("scenario_strategies.id", ondelete="SET NULL"),
        nullable=True,
    )
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    expected_outcome: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    approval_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_approval"
    )
    execution_status: Mapped[str] = mapped_column(String(24), nullable=False, default="proposed")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class ActionTask(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "action_tasks"
    __table_args__ = (
        CheckConstraint(
            "target_amount IS NULL OR target_amount >= 0", name="ck_action_tasks_target_non_neg"
        ),
        Index("ix_action_tasks_plan_status", "action_plan_id", "completion_status"),
    )

    action_plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("action_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_description: Mapped[str] = mapped_column(Text, nullable=False)
    target_amount: Mapped[Decimal | None] = mapped_column(MONETARY_NUMERIC, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified"
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ActionEvidence(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "action_evidence"
    __table_args__ = (
        CheckConstraint(
            "transaction_id IS NOT NULL OR document_id IS NOT NULL",
            name="ck_action_evidence_requires_reference",
        ),
    )

    action_task_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("action_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    document_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
