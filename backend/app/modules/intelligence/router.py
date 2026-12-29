from datetime import date
from typing import Annotated
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.genai.schemas import ReportGenerateRequest
from app.modules.genai.service import GenAiService
from app.modules.intelligence.schemas import (
    ActionPlanResponse,
    CashflowSummaryResponse,
    FinancialReportResponse,
    FinancialScenarioResponse,
    FinancialTwinStateResponse,
    ForecastRunResponse,
    GeneratedContentResponse,
    NetWorthHistoryResponse,
    OverviewSummaryResponse,
    TaxAssessmentResponse,
    TaxReserveResponse,
)
from app.modules.intelligence.service import IntelligenceService
from app.modules.users.models import User
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter(tags=["summaries-and-intelligence"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> IntelligenceService:
    return IntelligenceService(db)


def _get_genai_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GenAiService:
    return GenAiService(db, settings)


# --- Financial Summaries ---


@router.get("/overview/summary", response_model=OverviewSummaryResponse)
def get_overview_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> OverviewSummaryResponse:
    return service.get_overview_summary(current_user.id)


@router.get("/cashflow/summary", response_model=CashflowSummaryResponse)
def get_cashflow_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    start_date: Annotated[date, Query()],
    end_date: Annotated[date, Query()],
) -> CashflowSummaryResponse:
    return service.get_cashflow_summary(current_user.id, start_date=start_date, end_date=end_date)


@router.get("/financial-twin/state", response_model=FinancialTwinStateResponse)
def get_financial_twin_state(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> FinancialTwinStateResponse:
    return service.get_financial_twin_state(current_user.id)


@router.get("/financial-twin/net-worth-history", response_model=NetWorthHistoryResponse)
def get_net_worth_history(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> NetWorthHistoryResponse:
    return service.get_net_worth_history(current_user.id)


# --- Read-Only Intelligence & GenAI Persistence ---


@router.get("/forecasts", response_model=PaginatedResponse[ForecastRunResponse])
def list_forecasts(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ForecastRunResponse]:
    return service.list_forecasts(current_user.id, params)


@router.get("/forecasts/{forecast_id}", response_model=ForecastRunResponse)
def get_forecast(
    forecast_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> ForecastRunResponse:
    return service.get_forecast(current_user.id, forecast_id)


@router.get("/tax/assessments", response_model=PaginatedResponse[TaxAssessmentResponse])
def list_tax_assessments(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[TaxAssessmentResponse]:
    return service.list_tax_assessments(current_user.id, params)


@router.get("/tax/reserves", response_model=PaginatedResponse[TaxReserveResponse])
def list_tax_reserves(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[TaxReserveResponse]:
    return service.list_tax_reserves(current_user.id, params)


@router.get("/scenarios", response_model=PaginatedResponse[FinancialScenarioResponse])
def list_scenarios(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[FinancialScenarioResponse]:
    return service.list_scenarios(current_user.id, params)


@router.get("/scenarios/{scenario_id}", response_model=FinancialScenarioResponse)
def get_scenario(
    scenario_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> FinancialScenarioResponse:
    return service.get_scenario(current_user.id, scenario_id)


@router.get("/actions", response_model=PaginatedResponse[ActionPlanResponse])
def list_actions(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ActionPlanResponse]:
    return service.list_actions(current_user.id, params)


@router.get("/actions/{action_id}", response_model=ActionPlanResponse)
def get_action(
    action_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
) -> ActionPlanResponse:
    return service.get_action(current_user.id, action_id)


@router.get("/reports", response_model=PaginatedResponse[FinancialReportResponse])
def list_reports(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[FinancialReportResponse]:
    return service.list_reports(current_user.id, params)


@router.post(
    "/reports/generate",
    response_model=FinancialReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate and persist a grounded AI financial report for the authenticated user",
)
def generate_report(
    body: ReportGenerateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GenAiService, Depends(_get_genai_service)],
) -> FinancialReportResponse:
    return service.generate_report(current_user.id, body)


@router.get("/content", response_model=PaginatedResponse[GeneratedContentResponse])
def list_content(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[IntelligenceService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[GeneratedContentResponse]:
    return service.list_content(current_user.id, params)
