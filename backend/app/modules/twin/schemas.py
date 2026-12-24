from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from app.core.pagination import MoneyDecimal
from pydantic import BaseModel, ConfigDict, Field, model_validator

# --- Assets ---


class AssetCreate(BaseModel):
    linked_account_id: UUID | None = None
    asset_name: str = Field(min_length=1, max_length=160)
    asset_type: str = Field(min_length=1, max_length=40)
    acquisition_value: Decimal = Field(ge=0)
    acquisition_date: date | None = None
    ownership_percentage: Decimal = Field(default=Decimal("100.00"), gt=0, le=100)
    valuation_method: str = Field(default="user_estimate", min_length=1, max_length=40)
    initial_estimated_value: Decimal | None = Field(default=None, ge=0)
    initial_valuation_date: date | None = None


class AssetUpdate(BaseModel):
    linked_account_id: UUID | None = None
    asset_name: str | None = Field(default=None, min_length=1, max_length=160)
    asset_type: str | None = Field(default=None, min_length=1, max_length=40)
    acquisition_value: Decimal | None = Field(default=None, ge=0)
    acquisition_date: date | None = None
    ownership_percentage: Decimal | None = Field(default=None, gt=0, le=100)
    valuation_method: str | None = Field(default=None, min_length=1, max_length=40)


class AssetValuationCreate(BaseModel):
    estimated_value: Decimal = Field(ge=0)
    valuation_date: date
    document_id: UUID | None = None


class AssetValuationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_id: UUID
    estimated_value: MoneyDecimal
    valuation_date: date
    provenance: str
    document_id: UUID | None = None
    created_at: datetime


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    linked_account_id: UUID | None = None
    asset_name: str
    asset_type: str
    acquisition_value: MoneyDecimal
    acquisition_date: date | None = None
    ownership_percentage: MoneyDecimal
    valuation_method: str
    status: str
    current_gross_valuation: MoneyDecimal | None = None
    current_effective_value: MoneyDecimal | None = None
    latest_valuation_date: date | None = None
    latest_valuation_provenance: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# --- Liabilities ---


class LiabilityCreate(BaseModel):
    linked_account_id: UUID | None = None
    liability_name: str = Field(min_length=1, max_length=160)
    liability_type: str = Field(min_length=1, max_length=40)
    lender: str = Field(min_length=1, max_length=160)
    original_principal: Decimal = Field(ge=0)
    interest_rate: Decimal = Field(default=Decimal("0.0000"), ge=0, le=100)
    emi_amount: Decimal | None = Field(default=None, ge=0)
    start_date: date | None = None
    maturity_date: date | None = None
    next_payment_date: date | None = None
    initial_outstanding_principal: Decimal | None = Field(default=None, ge=0)
    initial_balance_date: date | None = None

    @model_validator(mode="after")
    def _validate_dates(self) -> "LiabilityCreate":
        if self.start_date and self.maturity_date and self.maturity_date < self.start_date:
            raise ValueError("maturity_date cannot precede start_date.")
        return self


class LiabilityUpdate(BaseModel):
    linked_account_id: UUID | None = None
    liability_name: str | None = Field(default=None, min_length=1, max_length=160)
    liability_type: str | None = Field(default=None, min_length=1, max_length=40)
    lender: str | None = Field(default=None, min_length=1, max_length=160)
    original_principal: Decimal | None = Field(default=None, ge=0)
    interest_rate: Decimal | None = Field(default=None, ge=0, le=100)
    emi_amount: Decimal | None = Field(default=None, ge=0)
    start_date: date | None = None
    maturity_date: date | None = None
    next_payment_date: date | None = None
    status: Literal["active", "closed", "archived"] | None = None


class LiabilityBalanceCreate(BaseModel):
    outstanding_principal: Decimal = Field(ge=0)
    balance_date: date
    document_id: UUID | None = None


class LiabilityBalanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    liability_id: UUID
    outstanding_principal: MoneyDecimal
    balance_date: date
    document_id: UUID | None = None
    provenance: str
    created_at: datetime


class LiabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    linked_account_id: UUID | None = None
    liability_name: str
    liability_type: str
    lender: str
    original_principal: MoneyDecimal
    interest_rate: MoneyDecimal
    emi_amount: MoneyDecimal | None = None
    start_date: date | None = None
    maturity_date: date | None = None
    next_payment_date: date | None = None
    status: str
    current_outstanding_principal: MoneyDecimal | None = None
    latest_balance_date: date | None = None
    latest_balance_provenance: str | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


# --- Financial Goals ---


class GoalCreate(BaseModel):
    goal_name: str = Field(min_length=1, max_length=160)
    target_amount: Decimal = Field(gt=0)
    target_date: date
    priority: Literal["high", "medium", "low"] = "high"


class GoalUpdate(BaseModel):
    goal_name: str | None = Field(default=None, min_length=1, max_length=160)
    target_amount: Decimal | None = Field(default=None, gt=0)
    target_date: date | None = None
    priority: Literal["high", "medium", "low"] | None = None
    status: Literal["active", "completed", "archived"] | None = None


class GoalAllocationCreate(BaseModel):
    account_id: UUID
    allocated_amount: Decimal = Field(gt=0)
    allocation_date: date
    transaction_id: UUID | None = None


class GoalAllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    goal_id: UUID
    account_id: UUID
    allocated_amount: MoneyDecimal
    allocation_date: date
    transaction_id: UUID | None = None
    created_at: datetime


class GoalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    goal_name: str
    target_amount: MoneyDecimal
    target_date: date
    priority: str
    status: str
    funded_amount: MoneyDecimal
    remaining_amount: MoneyDecimal
    completion_percentage: Decimal
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
