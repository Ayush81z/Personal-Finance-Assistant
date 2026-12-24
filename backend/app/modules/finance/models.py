from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from app.db.base import MONETARY_NUMERIC, Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship


class FinancialAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "financial_accounts"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_financial_accounts_id_user"),
        CheckConstraint("currency IN ('INR', 'USD', 'EUR')", name="ck_financial_accounts_currency"),
        CheckConstraint(
            "account_type IN ('checking', 'current', 'savings', 'cash', 'tax_reserve', 'investment', 'credit_card', 'loan')",
            name="ck_financial_accounts_type",
        ),
        CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_financial_accounts_status",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    account_name: Mapped[str] = mapped_column(String(160), nullable=False)
    institution_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)
    masked_account_number: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    balance_snapshots: Mapped[list["AccountBalanceSnapshot"]] = relationship(
        back_populates="account",
        overlaps="account",
    )


class AccountBalanceSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "account_balance_snapshots"
    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_acct_bal_snap_account_user",
        ),
        CheckConstraint(
            "provenance IN ('user_declared', 'imported', 'calculated', 'predicted', 'simulated')",
            name="ck_acct_bal_snap_provenance",
        ),
        Index("ix_acct_bal_snap_account_date", "account_id", "balance_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    account_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    balance: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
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

    account: Mapped[FinancialAccount] = relationship(
        back_populates="balance_snapshots",
        overlaps="balance_snapshots",
    )


class TransactionCategory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "transaction_categories"
    __table_args__ = (
        CheckConstraint(
            "category_type IN ('income', 'essential_expense', 'discretionary_expense', 'recurring_commitment', 'internal_transfer', 'investment_allocation', 'investment_withdrawal', 'credit_card_repayment', 'debt_repayment', 'refund')",
            name="ck_transaction_categories_type",
        ),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category_type: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_category_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transaction_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Transaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_transactions_id_user"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_transactions_user_idempotency"),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_transactions_account_user",
        ),
        CheckConstraint("amount > 0", name="ck_transactions_amount_positive"),
        CheckConstraint("direction IN ('credit', 'debit')", name="ck_transactions_direction"),
        CheckConstraint(
            "transaction_type IN ('income', 'essential_expense', 'discretionary_expense', 'recurring_commitment', 'internal_transfer', 'investment_allocation', 'investment_withdrawal', 'credit_card_repayment', 'debt_repayment', 'refund')",
            name="ck_transactions_type",
        ),
        CheckConstraint(
            "provenance IN ('user_declared', 'imported', 'calculated', 'predicted', 'simulated')",
            name="ck_transactions_provenance",
        ),
        CheckConstraint(
            "verification_status IN ('verified', 'needs_review', 'corrected')",
            name="ck_transactions_verification_status",
        ),
        CheckConstraint(
            "principal_amount IS NULL OR principal_amount >= 0",
            name="ck_transactions_principal_non_neg",
        ),
        CheckConstraint(
            "interest_amount IS NULL OR interest_amount >= 0",
            name="ck_transactions_interest_non_neg",
        ),
        Index("ix_transactions_user_date", "user_id", "transaction_date"),
        Index("ix_transactions_account_date", "account_id", "transaction_date"),
        Index("ix_transactions_user_cat_date", "user_id", "category_id", "transaction_date"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    account_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    category_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("transaction_categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    principal_amount: Mapped[Decimal | None] = mapped_column(MONETARY_NUMERIC, nullable=True)
    interest_amount: Mapped[Decimal | None] = mapped_column(MONETARY_NUMERIC, nullable=True)
    external_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    transfer_group_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("data_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    import_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("import_batches.id", ondelete="SET NULL"),
        nullable=True,
    )
    document_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    transaction_fingerprint: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provenance: Mapped[str] = mapped_column(String(24), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="needs_review"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IncomeSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "income_sources"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_income_sources_id_user"),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_income_sources_account_user",
        ),
        CheckConstraint(
            "income_type IN ('employment', 'freelance', 'business', 'rental', 'investment', 'other')",
            name="ck_income_sources_type",
        ),
        CheckConstraint("expected_gross_amount >= 0", name="ck_income_sources_gross_non_neg"),
        CheckConstraint("expected_net_amount >= 0", name="ck_income_sources_net_non_neg"),
        CheckConstraint("expected_tds >= 0", name="ck_income_sources_tds_non_neg"),
        CheckConstraint(
            "payment_frequency IN ('monthly', 'quarterly', 'irregular', 'annual')",
            name="ck_income_sources_freq",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'archived')", name="ck_income_sources_status"
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    income_type: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_gross_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    expected_net_amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    expected_tds: Mapped[Decimal] = mapped_column(
        MONETARY_NUMERIC, nullable=False, default=Decimal("0.00")
    )
    payment_frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    next_payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RecurringCommitment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recurring_commitments"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_recurring_commitments_id_user"),
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            ondelete="RESTRICT",
            name="fk_recurring_commitments_account_user",
        ),
        CheckConstraint("amount > 0", name="ck_recurring_commitments_amount_pos"),
        CheckConstraint(
            "frequency IN ('monthly', 'quarterly', 'annual')",
            name="ck_recurring_commitments_freq",
        ),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_recurring_commitments_date_range",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'archived')",
            name="ck_recurring_commitments_status",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    account_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    commitment_name: Mapped[str] = mapped_column(String(160), nullable=False)
    commitment_type: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONETARY_NUMERIC, nullable=False)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    next_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
