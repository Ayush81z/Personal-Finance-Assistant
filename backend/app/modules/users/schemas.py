from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from app.core.pagination import MoneyDecimal
from pydantic import BaseModel, ConfigDict, Field


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    date_of_birth: date | None = None
    employment_type: str
    tax_residence: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    date_of_birth: date | None = None
    employment_type: (
        Literal[
            "salaried",
            "self_employed",
            "freelance",
            "business_owner",
            "salaried_and_freelance",
        ]
        | None
    ) = None
    tax_residence: str | None = Field(default=None, min_length=2, max_length=80)


class UserPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    preferred_financial_year: str
    currency: str
    minimum_cash_reserve: MoneyDecimal
    emergency_fund_months: int
    notification_preferences: dict[str, Any]
    ai_context_enabled: bool
    created_at: datetime
    updated_at: datetime


class UserPreferenceUpdate(BaseModel):
    preferred_financial_year: str | None = Field(default=None, min_length=4, max_length=16)
    currency: Literal["INR", "USD", "EUR"] | None = None
    minimum_cash_reserve: Decimal | None = Field(default=None, ge=0)
    emergency_fund_months: int | None = Field(default=None, ge=0, le=60)
    notification_preferences: dict[str, Any] | None = None
    ai_context_enabled: bool | None = None
