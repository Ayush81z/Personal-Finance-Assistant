"""FastAPI router for Stages 11, 12, 13."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.optimisation.schemas import (
    ActionHistoryResponse,
    ActionPlanCreate,
    ActionPlanFromRecommendationRequest,
    ActionPlanResponse,
    ActionPlanUpdate,
    ActionTaskCreate,
    ActionTaskUpdate,
    OutcomeVerificationRequest,
    OutcomeVerificationResponse,
    RecommendationEffectivenessResponse,
    RecommendationsResponse,
)
from app.modules.optimisation.service import (
    ActionPlanService,
    OptimisationService,
    OutcomeVerificationService,
)
from app.modules.users.models import User

router = APIRouter(tags=["optimisation-and-actions"])


def _opt(db: Annotated[Session, Depends(get_db)]) -> OptimisationService:
    return OptimisationService(db)


def _act(db: Annotated[Session, Depends(get_db)]) -> ActionPlanService:
    return ActionPlanService(db)


def _ver(db: Annotated[Session, Depends(get_db)]) -> OutcomeVerificationService:
    return OutcomeVerificationService(db)


# ── Stage 11 — Recommendations ───────────────────────────────────────────────

@router.get(
    "/recommendations",
    response_model=RecommendationsResponse,
    summary="Generate financial recommendations from live portfolio",
    description=(
        "Deterministic engine that analyses the authenticated user's Digital Twin, "
        "ML forecasts, clustering, and tax data to identify actionable improvements. "
        "No automatic transactions are made."
    ),
)
def get_recommendations(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[OptimisationService, Depends(_opt)],
) -> RecommendationsResponse:
    return service.get_recommendations(current_user.id)


# ── Stage 12 — Action Plans ───────────────────────────────────────────────────

@router.get("/action-plans", response_model=PaginatedResponse[ActionPlanResponse])
def list_action_plans(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
    params: Annotated[PaginationParams, Depends()],
    approval_status: Annotated[str | None, Query()] = None,
    execution_status: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
) -> PaginatedResponse[ActionPlanResponse]:
    return service.list_plans(
        current_user.id,
        params,
        approval_status=approval_status,
        execution_status=execution_status,
        category=category,
    )


@router.post("/action-plans", response_model=ActionPlanResponse, status_code=201)
def create_action_plan(
    body: ActionPlanCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.create_plan(current_user.id, body)


@router.post(
    "/action-plans/from-recommendation",
    response_model=ActionPlanResponse,
    status_code=201,
    summary="Create an action plan from a Stage 11 recommendation",
)
def create_action_plan_from_recommendation(
    body: ActionPlanFromRecommendationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.create_from_recommendation(current_user.id, body)


@router.get("/action-plans/{plan_id}", response_model=ActionPlanResponse)
def get_action_plan(
    plan_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.get_plan(current_user.id, plan_id)


@router.patch("/action-plans/{plan_id}", response_model=ActionPlanResponse)
def update_action_plan(
    plan_id: UUID,
    body: ActionPlanUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.update_plan(current_user.id, plan_id, body)


@router.delete("/action-plans/{plan_id}", response_model=None, status_code=204)
def delete_action_plan(
    plan_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> None:
    service.delete_plan(current_user.id, plan_id)


@router.post("/action-plans/{plan_id}/tasks", response_model=ActionPlanResponse, status_code=201)
def add_task(
    plan_id: UUID,
    body: ActionTaskCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.add_task(current_user.id, plan_id, body)


@router.patch("/action-plans/{plan_id}/tasks/{task_id}", response_model=ActionPlanResponse)
def update_task(
    plan_id: UUID,
    task_id: UUID,
    body: ActionTaskUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.update_task(current_user.id, plan_id, task_id, body)


@router.delete("/action-plans/{plan_id}/tasks/{task_id}", response_model=ActionPlanResponse)
def delete_task(
    plan_id: UUID,
    task_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
) -> ActionPlanResponse:
    return service.delete_task(current_user.id, plan_id, task_id)


@router.get(
    "/action-plans/{plan_id}/history",
    response_model=PaginatedResponse[ActionHistoryResponse],
)
def list_action_history(
    plan_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ActionPlanService, Depends(_act)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ActionHistoryResponse]:
    return service.list_history(current_user.id, plan_id, params)


# ── Stage 13 — Outcome Verification ──────────────────────────────────────────

@router.post(
    "/action-plans/{plan_id}/verify",
    response_model=OutcomeVerificationResponse,
    summary="Verify whether an action plan achieved its expected financial outcome",
    description=(
        "Compares expected financial targets in the action plan against actual "
        "transaction-based metrics for the specified period. "
        "Uses deterministic calculations from real PostgreSQL records only."
    ),
)
def verify_outcome(
    plan_id: UUID,
    body: OutcomeVerificationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[OutcomeVerificationService, Depends(_ver)],
) -> OutcomeVerificationResponse:
    return service.verify_outcome(
        current_user.id,
        plan_id,
        period_start=body.verification_period_start,
        period_end=body.verification_period_end,
        notes=body.notes,
    )


@router.get(
    "/action-plans/{plan_id}/verifications",
    response_model=PaginatedResponse[OutcomeVerificationResponse],
)
def list_plan_verifications(
    plan_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[OutcomeVerificationService, Depends(_ver)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[OutcomeVerificationResponse]:
    return service.list_verifications(current_user.id, params, plan_id=plan_id)


@router.get(
    "/outcome-verifications",
    response_model=PaginatedResponse[OutcomeVerificationResponse],
)
def list_outcome_verifications(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[OutcomeVerificationService, Depends(_ver)],
    params: Annotated[PaginationParams, Depends()],
    plan_id: Annotated[UUID | None, Query()] = None,
    overall_status: Annotated[str | None, Query()] = None,
) -> PaginatedResponse[OutcomeVerificationResponse]:
    return service.list_verifications(
        current_user.id,
        params,
        plan_id=plan_id,
        overall_status=overall_status,
    )


@router.get(
    "/recommendation-effectiveness",
    response_model=PaginatedResponse[RecommendationEffectivenessResponse],
)
def list_recommendation_effectiveness(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[OutcomeVerificationService, Depends(_ver)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[RecommendationEffectivenessResponse]:
    return service.list_effectiveness(current_user.id, params)
