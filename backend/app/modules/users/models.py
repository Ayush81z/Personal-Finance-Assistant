from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.db.base import MONETARY_NUMERIC, Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "employment_type IN ('salaried', 'self_employed', 'freelance', 'business_owner', 'salaried_and_freelance')",
            name="ck_users_employment_type",
        ),
    )

    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    employment_type: Mapped[str] = mapped_column(String(40), nullable=False, default="salaried")
    tax_residence: Mapped[str] = mapped_column(String(80), nullable=False, default="India")

    preferences: Mapped["UserPreference | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class UserPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint("currency IN ('INR', 'USD', 'EUR')", name="ck_user_preferences_currency"),
        CheckConstraint("minimum_cash_reserve >= 0", name="ck_user_preferences_min_cash_non_neg"),
        CheckConstraint(
            "emergency_fund_months >= 0 AND emergency_fund_months <= 60",
            name="ck_user_preferences_emergency_months",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    preferred_financial_year: Mapped[str] = mapped_column(
        String(16), nullable=False, default="FY2026-27"
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    minimum_cash_reserve: Mapped[Decimal] = mapped_column(
        MONETARY_NUMERIC, nullable=False, default=Decimal("0.00")
    )
    emergency_fund_months: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    ai_context_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped[User] = relationship(back_populates="preferences")
