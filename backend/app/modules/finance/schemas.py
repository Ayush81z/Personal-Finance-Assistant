from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.core.pagination import MoneyDecimal
from pydantic import BaseModel, ConfigDict, Field, model_validator

AccountTypeLiteral = Literal[
    "checking",
    "current",
    "savings",
    "cash",
    "tax_reserve",
    "investment",
    "credit_card",
    "loan",
]

TransactionTypeLiteral = Literal[
    "income",
    "essential_expense",
    "discretionary_expense",
    "recurring_commitment",
    "internal_transfer",
    "investment_allocation",
    "investment_withdrawal",
    "credit_card_repayment",
    "debt_repayment",
    "refund",
]

VerificationStatusLiteral = Literal["needs_review", "verified", "corrected"]


# --- Accounts ---


class AccountCreate(BaseModel):
    account_name: str = Field(min_length=1, max_length=160)
    institution_name: str = Field(min_length=1, max_length=160)
    account_type: AccountTypeLiteral
    masked_account_number: str = Field(min_length=2, max_length=32)
    currency: Literal["INR", "USD", "EUR"] = "INR"
    opening_balance: Decimal | None = None
    opening_balance_date: date | None = None


class AccountUpdate(BaseModel):
    account_name: str | None = Field(default=None, min_length=1, max_length=160)
    institution_name: str | None = Field(default=None, min_length=1, max_length=160)
    account_type: AccountTypeLiteral | None = None
    masked_account_number: str | None = Field(default=None, min_length=2, max_length=32)


class BalanceSnapshotCreate(BaseModel):
    balance: Decimal
    balance_date: date
    document_id: UUID | None = None


class BalanceSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    account_id: UUID
    balance: MoneyDecimal
    balance_date: date
    document_id: UUID | None = None
    provenance: str
    created_at: datetime


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    account_name: str
    institution_name: str
    account_type: str
    masked_account_number: str
    currency: str
    status: str
    recorded_balance: MoneyDecimal | None = None
    recorded_balance_date: date | None = None
    recorded_balance_provenance: str | None = None
    calculated_balance: MoneyDecimal | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# --- Categories ---


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category_type: TransactionTypeLiteral
    parent_category_id: UUID | None = None


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category_type: TransactionTypeLiteral | None = None
    parent_category_id: UUID | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID | None = None
    name: str
    category_type: str
    parent_category_id: UUID | None = None
    is_system: bool = False
    archived_at: datetime | None = None


# --- Transactions & Transfers ---


class TransactionCreate(BaseModel):
    account_id: UUID
    category_id: UUID | None = None
    transaction_date: date
    description: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
    direction: Literal["credit", "debit"]
    transaction_type: TransactionTypeLiteral
    principal_amount: Decimal | None = Field(default=None, ge=0)
    interest_amount: Decimal | None = Field(default=None, ge=0)
    external_reference: str | None = Field(default=None, max_length=160)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _validate_debt_components(self) -> "TransactionCreate":
        if (self.principal_amount is not None or self.interest_amount is not None) and (
            (self.principal_amount or Decimal("0")) + (self.interest_amount or Decimal("0"))
            > self.amount
        ):
            raise ValueError("principal_amount + interest_amount cannot exceed transaction amount.")
        return self


class TransactionUpdate(BaseModel):
    category_id: UUID | None = None
    transaction_date: date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    amount: Decimal | None = Field(default=None, gt=0)
    direction: Literal["credit", "debit"] | None = None
    transaction_type: TransactionTypeLiteral | None = None
    principal_amount: Decimal | None = Field(default=None, ge=0)
    interest_amount: Decimal | None = Field(default=None, ge=0)
    verification_status: VerificationStatusLiteral | None = None
    notes: str | None = None


class TransferCreate(BaseModel):
    source_account_id: UUID
    destination_account_id: UUID
    transfer_date: date
    amount: Decimal = Field(gt=0)
    description: str = Field(default="Internal Account Transfer", min_length=1, max_length=255)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _validate_distinct_accounts(self) -> "TransferCreate":
        if self.source_account_id == self.destination_account_id:
            raise ValueError("Source and destination accounts must differ.")
        return self


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    account_id: UUID
    category_id: UUID | None = None
    transaction_date: date
    description: str
    amount: MoneyDecimal
    direction: str
    transaction_type: str
    principal_amount: MoneyDecimal | None = None
    interest_amount: MoneyDecimal | None = None
    external_reference: str | None = None
    transfer_group_id: UUID | None = None
    source_id: UUID | None = None
    import_id: UUID | None = None
    document_id: UUID | None = None
    provenance: str
    verification_status: str
    notes: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TransferResponse(BaseModel):
    transfer_group_id: UUID
    debit_transaction: TransactionResponse
    credit_transaction: TransactionResponse


class TransactionSummaryResponse(BaseModel):
    received_income: MoneyDecimal
    consumption_expenditure: MoneyDecimal
    interest_expenditure: MoneyDecimal
    investment_contributions: MoneyDecimal
    investment_withdrawals: MoneyDecimal
    credit_card_repayments: MoneyDecimal
    debt_principal_repayments: MoneyDecimal
    internal_transfers: MoneyDecimal
    refunds: MoneyDecimal
    net_cash_movement: MoneyDecimal
    transaction_count: int


# --- Income Sources ---


class IncomeSourceCreate(BaseModel):
    account_id: UUID | None = None
    source_name: str = Field(min_length=1, max_length=160)
    income_type: Literal["employment", "freelance", "business", "rental", "investment", "other"]
    expected_gross_amount: Decimal = Field(ge=0)
    expected_net_amount: Decimal = Field(ge=0)
    expected_tds: Decimal = Field(default=Decimal("0.00"), ge=0)
    payment_frequency: Literal["monthly", "quarterly", "irregular", "annual"]
    next_payment_date: date | None = None


class IncomeSourceUpdate(BaseModel):
    account_id: UUID | None = None
    source_name: str | None = Field(default=None, min_length=1, max_length=160)
    income_type: (
        Literal["employment", "freelance", "business", "rental", "investment", "other"] | None
    ) = None
    expected_gross_amount: Decimal | None = Field(default=None, ge=0)
    expected_net_amount: Decimal | None = Field(default=None, ge=0)
    expected_tds: Decimal | None = Field(default=None, ge=0)
    payment_frequency: Literal["monthly", "quarterly", "irregular", "annual"] | None = None
    next_payment_date: date | None = None
    status: Literal["active", "inactive", "archived"] | None = None


class IncomeSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    account_id: UUID | None = None
    source_name: str
    income_type: str
    expected_gross_amount: MoneyDecimal
    expected_net_amount: MoneyDecimal
    expected_tds: MoneyDecimal
    payment_frequency: str
    next_payment_date: date | None = None
    status: str
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# --- Recurring Commitments ---


class CommitmentCreate(BaseModel):
    account_id: UUID | None = None
    commitment_name: str = Field(min_length=1, max_length=160)
    commitment_type: str = Field(min_length=1, max_length=40)
    amount: Decimal = Field(gt=0)
    frequency: Literal["monthly", "quarterly", "annual"]
    next_due_date: date
    start_date: date | None = None
    end_date: date | None = None
    is_mandatory: bool = True

    @model_validator(mode="after")
    def _validate_dates(self) -> "CommitmentCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot precede start_date.")
        return self


class CommitmentUpdate(BaseModel):
    account_id: UUID | None = None
    commitment_name: str | None = Field(default=None, min_length=1, max_length=160)
    commitment_type: str | None = Field(default=None, min_length=1, max_length=40)
    amount: Decimal | None = Field(default=None, gt=0)
    frequency: Literal["monthly", "quarterly", "annual"] | None = None
    next_due_date: date | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_mandatory: bool | None = None
    status: Literal["active", "inactive", "archived"] | None = None


class CommitmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    account_id: UUID | None = None
    commitment_name: str
    commitment_type: str
    amount: MoneyDecimal
    frequency: str
    next_due_date: date
    start_date: date | None = None
    end_date: date | None = None
    is_mandatory: bool
    status: str
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
