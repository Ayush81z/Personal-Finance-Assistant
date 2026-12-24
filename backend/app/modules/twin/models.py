from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.db.base import (
    MONETARY_NUMERIC,
    PERCENT_NUMERIC,
    RATE_NUMERIC,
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
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column


class Asset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_assets_id_user"),
        ForeignKeyConstraint(
            ["linked_account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="SET NULL",
            name="fk_assets_linked_account_user",
        ),
        CheckConstraint("acquisition_value >= 0", name="ck_assets_acq_value_non_neg"),
        CheckConstraint(
            "ownership_percentage > 0 AND ownership_percentage <= 100",
            name="ck_assets_ownership_pct",
        ),
        CheckConstraint("status IN ('active', 'archived')", name="ck_assets_status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    linked_account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    asset_name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False)
    acquisition_value: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    acquisition_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    ownership_percentage: Mapped[Decimal] = mapped_column(
        PERCENT_NUMERIC, nullable=False, default=Decimal("100.00")
    )
    valuation_method: Mapped[str] = mapped_column(
        String(40), nullable=False, default="user_estimate"
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AssetValuation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "asset_valuations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["asset_id", "user_id"],
            ["assets.id", "assets.user_id"],
            ondelete="RESTRICT",
            name="fk_asset_valuations_asset_user",
        ),
        CheckConstraint("estimated_value >= 0", name="ck_asset_valuations_value_non_neg"),
        CheckConstraint(
            "provenance IN ('user_declared', 'imported', 'calculated', 'predicted', 'simulated')",
            name="ck_asset_valuations_provenance",
        ),
        Index("ix_asset_valuations_asset_date", "asset_id", "valuation_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    asset_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    estimated_value: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    provenance: Mapped[str] = mapped_column(String(24), nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class Liability(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "liabilities"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_liabilities_id_user"),
        ForeignKeyConstraint(
            ["linked_account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="SET NULL",
            name="fk_liabilities_linked_account_user",
        ),
        CheckConstraint("original_principal >= 0", name="ck_liabilities_principal_non_neg"),
        CheckConstraint(
            "interest_rate >= 0 AND interest_rate <= 100",
            name="ck_liabilities_interest_rate",
        ),
        CheckConstraint("emi_amount IS NULL OR emi_amount >= 0", name="ck_liabilities_emi_non_neg"),
        CheckConstraint(
            "maturity_date IS NULL OR start_date IS NULL OR maturity_date >= start_date",
            name="ck_liabilities_date_range",
        ),
        CheckConstraint("status IN ('active', 'closed', 'archived')", name="ck_liabilities_status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    linked_account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    liability_name: Mapped[str] = mapped_column(String(160), nullable=False)
    liability_type: Mapped[str] = mapped_column(String(40), nullable=False)
    lender: Mapped[str] = mapped_column(String(160), nullable=False)
    original_principal: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(
        RATE_NUMERIC, nullable=False, default=Decimal("0.0000")
    )
    emi_amount: Mapped[Decimal | None] = mapped_column(MONETARY_NUMERIC, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    maturity_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LiabilityBalanceSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "liability_balance_snapshots"
    __table_args__ = (
        ForeignKeyConstraint(
            ["liability_id", "user_id"],
            ["liabilities.id", "liabilities.user_id"],
            ondelete="RESTRICT",
            name="fk_liab_bal_snap_liab_user",
        ),
        CheckConstraint("outstanding_principal >= 0", name="ck_liab_bal_snap_non_neg"),
        CheckConstraint(
            "provenance IN ('user_declared', 'imported', 'calculated', 'predicted', 'simulated')",
            name="ck_liab_bal_snap_provenance",
        ),
        Index("ix_liab_bal_snap_liab_date", "liability_id", "balance_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    liability_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    outstanding_principal: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    balance_date: Mapped[date] = mapped_column(Date, nullable=False)
    document_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    provenance: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class FinancialGoal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "financial_goals"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_financial_goals_id_user"),
        CheckConstraint("target_amount > 0", name="ck_financial_goals_target_pos"),
        CheckConstraint(
            "priority IN ('high', 'medium', 'low')", name="ck_financial_goals_priority"
        ),
        CheckConstraint(
            "status IN ('active', 'completed', 'archived')",
            name="ck_financial_goals_status",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    goal_name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="high")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GoalAllocation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "goal_allocations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["goal_id", "user_id"],
            ["financial_goals.id", "financial_goals.user_id"],
            ondelete="RESTRICT",
            name="fk_goal_allocations_goal_user",
        ),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_goal_allocations_account_user",
        ),
        CheckConstraint("allocated_amount > 0", name="ck_goal_allocations_amount_pos"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    goal_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    account_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    allocation_date: Mapped[date] = mapped_column(Date, nullable=False)
    transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
