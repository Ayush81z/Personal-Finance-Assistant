"""FastAPI router for Stage 7 — ML Classification, Stage 8 — Forecasting, Stage 9 — Clustering."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.ml.schemas import (
    BatchTransactionCategoryRequest,
    BatchTransactionCategoryResponse,
    ClusteringResultResponse,
    FullForecastResponse,
    FullMlInsightsResponse,
    RetrainResponse,
    RiskClassificationRequest,
    RiskClassificationResponse,
    TransactionCategoryRequest,
    TransactionCategoryResponse,
)
from app.modules.ml.service import ClusteringService, ForecastingService, MlService
from app.modules.users.models import User

router = APIRouter(prefix="/ml", tags=["ml-classification"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> MlService:
    return MlService(db)


def _get_forecast_service(db: Annotated[Session, Depends(get_db)]) -> ForecastingService:
    return ForecastingService(db)


def _get_cluster_service(db: Annotated[Session, Depends(get_db)]) -> ClusteringService:
    return ClusteringService(db)


# ── Stage 7 ──────────────────────────────────────────────────────────────────

@router.get("/insights", response_model=FullMlInsightsResponse)
def get_ml_insights(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MlService, Depends(_get_service)],
) -> FullMlInsightsResponse:
    return service.get_full_ml_insights(current_user.id)


@router.post("/classify/risk", response_model=RiskClassificationResponse)
def classify_risk(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MlService, Depends(_get_service)],
    body: RiskClassificationRequest | None = None,
) -> RiskClassificationResponse:
    overrides = body.model_dump(exclude_none=True) if body else None
    return service.classify_risk(current_user.id, overrides=overrides)


@router.post("/classify/transaction", response_model=TransactionCategoryResponse)
def classify_transaction(
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
    service: Annotated[MlService, Depends(_get_service)],
    body: TransactionCategoryRequest,
) -> TransactionCategoryResponse:
    return service.classify_transaction(body.description, body.amount)


@router.post("/classify/transactions/batch", response_model=BatchTransactionCategoryResponse)
def classify_transactions_batch(
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
    service: Annotated[MlService, Depends(_get_service)],
    body: BatchTransactionCategoryRequest,
) -> BatchTransactionCategoryResponse:
    pairs = [(t.description, t.amount) for t in body.transactions]
    results = service.classify_transactions_batch(pairs)
    return BatchTransactionCategoryResponse(results=results)


@router.post("/retrain", response_model=RetrainResponse)
def retrain_models(
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
) -> RetrainResponse:
    return MlService.retrain_models()


# ── Stage 8 — Forecasting ────────────────────────────────────────────────────

@router.get(
    "/forecast",
    response_model=FullForecastResponse,
    summary="Forecast monthly expenses, income, savings, cash flow",
    description=(
        "Uses the authenticated user's actual monthly_analytics history from PostgreSQL. "
        "Evaluates LinearRegression, RandomForest, and GradientBoosting; selects by MAE. "
        "Returns predictions for 1–12 months ahead with ±1.5σ uncertainty bands. "
        "Insufficient history (< 3 months) is reported honestly — not fabricated."
    ),
)
def get_forecast(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ForecastingService, Depends(_get_forecast_service)],
    horizon_months: Annotated[int, Query(ge=1, le=12)] = 3,
) -> FullForecastResponse:
    return service.get_full_forecast(current_user.id, horizon_months=horizon_months)


# ── Stage 9 — Clustering ─────────────────────────────────────────────────────

@router.get(
    "/cluster",
    response_model=ClusteringResultResponse,
    summary="Assign the user's financial profile to a behaviour cluster",
    description=(
        "Uses K-Means (k=6) trained on synthetic financial profiles. "
        "Features derived from the user's live Digital Twin data. "
        "Returns the assigned cluster label, description, improvement areas, "
        "and all cluster profiles for comparison."
    ),
)
def get_cluster(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ClusteringService, Depends(_get_cluster_service)],
) -> ClusteringResultResponse:
    return service.get_cluster(current_user.id)
