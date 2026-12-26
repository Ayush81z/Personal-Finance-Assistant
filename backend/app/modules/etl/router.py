from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.etl.analytics_job import run_monthly_analytics_etl
from app.modules.etl.models import MonthlyAnalytics
from app.modules.users.models import User
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter(tags=["analytics-etl"])


class MonthlyAnalyticsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    month_key: str
    total_income: Decimal
    total_expenditure: Decimal
    net_savings: Decimal
    savings_rate: Decimal
    transaction_count: int
    top_category: str | None
    category_breakdown: dict[str, Any]
    ml_features: dict[str, Any]
    computed_at: datetime


@router.get("/analytics/monthly", response_model=list[MonthlyAnalyticsResponse])
def list_monthly_analytics(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[MonthlyAnalyticsResponse]:
    rows = list(
        db.scalars(
            select(MonthlyAnalytics)
            .where(MonthlyAnalytics.user_id == current_user.id)
            .order_by(MonthlyAnalytics.month_key.desc())
        )
    )
    return [MonthlyAnalyticsResponse.model_validate(r) for r in rows]


@router.post("/analytics/refresh", response_model=list[MonthlyAnalyticsResponse])
def refresh_monthly_analytics(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> list[MonthlyAnalyticsResponse]:
    rows = run_monthly_analytics_etl(db, settings, user_id=current_user.id)
    return [MonthlyAnalyticsResponse.model_validate(r) for r in rows]
