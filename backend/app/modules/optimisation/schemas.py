"""Pydantic schemas for Stages 11, 12, 13."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Stage 11 — Recommendations
# ---------------------------------------------------------------------------


class RecommendationResponse(BaseModel):
    id: str
    category: str
    title: str
    reason: str
    expected_impact: Decimal
    impact_description: str
    priority: str
    supporting_figures: dict[str, Any]
    potential_risks: list[str]
    suggested_action: str
    calculation_trace: str
    # Stage 12 plan defaults derived deterministically from the analysis.
    expected_monthly_savings: Decimal | None = None
    suggested_target_amount: Decimal | None = None
    suggested_monthly_contribution: Decimal | None = None
    suggested_duration_months: int | None = None
    plan_expected_outcome: dict[str, Any] = Field(default_factory=dict)


class RecommendationsResponse(BaseModel):
    recommendations: list[RecommendationResponse]
    generated_at: str
    snapshot_note: str


# ---------------------------------------------------------------------------
# Stage 12 — Action Plans
# ---------------------------------------------------------------------------


class ActionTaskCreate(BaseModel):
    task_description: str = Field(min_length=1, max_length=500)
    target_amount: Decimal | None = Field(default=None, ge=0)
    due_date: date | None = None


class ActionTaskUpdate(BaseModel):
    task_description: str | None = Field(default=None, min_length=1, max_length=500)
    target_amount: Decimal | None = Field(default=None, ge=0)
    due_date: date | None = None
    completion_status: Literal["pending", "in_progress", "completed", "skipped"] | None = None


class ActionPlanCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    objective: str | None = Field(default=None, min_length=1, max_length=500)
    expected_outcome: dict[str, Any] = Field(default_factory=dict)
    target_amount: Decimal | None = Field(default=None, ge=0)
    monthly_contribution: Decimal | None = Field(default=None, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=600)
    target_date: date | None = None
    decision_notes: str | None = Field(default=None, max_length=2000)
    tasks: list[ActionTaskCreate] = Field(default_factory=list)
    recommendation_id: str | None = Field(default=None, min_length=1, max_length=160)
    recommendation_category: str | None = Field(default=None, min_length=1, max_length=32)

    @model_validator(mode="after")
    def _require_identity(self) -> "ActionPlanCreate":
        if not (self.objective or self.title or self.recommendation_id):
            raise ValueError("Provide an objective, title, or recommendation_id.")
        return self


class ActionPlanFromRecommendationRequest(BaseModel):
    recommendation_id: str = Field(min_length=1, max_length=160)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    objective: str | None = Field(default=None, min_length=1, max_length=500)
    expected_outcome: dict[str, Any] | None = None
    target_amount: Decimal | None = Field(default=None, ge=0)
    monthly_contribution: Decimal | None = Field(default=None, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=600)
    target_date: date | None = None
    decision_notes: str | None = Field(default=None, max_length=2000)
    tasks: list[ActionTaskCreate] | None = None


class ActionPlanUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    objective: str | None = Field(default=None, min_length=1, max_length=500)
    expected_outcome: dict[str, Any] | None = None
    target_amount: Decimal | None = Field(default=None, ge=0)
    monthly_contribution: Decimal | None = Field(default=None, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=600)
    target_date: date | None = None
    decision_notes: str | None = Field(default=None, max_length=2000)
    approval_status: Literal[
        "pending_approval", "approved", "rejected", "cancelled"
    ] | None = None
    execution_status: Literal[
        "proposed", "in_progress", "completed", "failed", "cancelled"
    ] | None = None


class ActionTaskItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_description: str
    target_amount: Decimal | None
    due_date: date | None
    completion_status: str
    verification_status: str
    completed_at: datetime | None
    verified_at: datetime | None
    is_overdue: bool = False


class ActionPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    strategy_id: UUID | None = None
    recommendation_id: str | None = None
    recommendation_category: str | None = None
    title: str | None = None
    objective: str
    expected_outcome: dict[str, Any]
    target_amount: Decimal | None = None
    monthly_contribution: Decimal | None = None
    duration_months: int | None = None
    decision_notes: str | None = None
    baseline_position: dict[str, Any] = Field(default_factory=dict)
    baseline_captured_at: datetime | None = None
    approval_status: str
    execution_status: str
    target_date: date | None = None
    approved_at: datetime | None = None
    rejected_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    tasks: list[ActionTaskItemResponse] = []
    task_total: int = 0
    task_completed: int = 0
    task_progress_pct: Decimal = Decimal("0.00")
    days_remaining: int | None = None
    is_overdue: bool = False
    verification_count: int = 0
    latest_verification_status: str | None = None


class ActionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    action_plan_id: UUID
    user_id: UUID
    event_type: str
    summary: str
    changes: dict[str, Any]
    created_at: datetime


# ---------------------------------------------------------------------------
# Stage 13 — Outcome Verification
# ---------------------------------------------------------------------------


class OutcomeVerificationRequest(BaseModel):
    action_plan_id: UUID | None = None
    verification_period_start: date
    verification_period_end: date
    notes: str | None = None


class MetricComparison(BaseModel):
    metric: str
    expected: Decimal | None
    actual: Decimal | None
    difference: Decimal | None
    achieved: bool | None
    note: str
    achievement_pct: Decimal | None = None
    direction: str | None = None


class OutcomeVerificationResponse(BaseModel):
    id: UUID | None = None
    action_plan_id: UUID
    recommendation_id: str | None = None
    category: str | None = None
    objective: str
    verification_period_start: date
    verification_period_end: date
    overall_status: Literal["achieved", "partially_achieved", "not_achieved", "insufficient_data"]
    achievement_score: Decimal = Decimal("0.00")
    metrics: list[MetricComparison]
    failure_reasons: list[str] = Field(default_factory=list)
    baseline_position: dict[str, Any] = Field(default_factory=dict)
    actual_position: dict[str, Any] = Field(default_factory=dict)
    expected_outcome: dict[str, Any] = Field(default_factory=dict)
    financial_improvement: Decimal | None = None
    notes: str
    attribution_note: str = (
        "This comparison reports observed changes in recorded transactions over the "
        "verification period. It does not establish that the action or recommendation "
        "caused these changes; other factors may have contributed."
    )
    verified_at: str


class RecommendationEffectivenessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    recommendation_key: str
    category: str | None = None
    attempts: int
    achieved_count: int
    partially_achieved_count: int
    not_achieved_count: int
    insufficient_count: int
    average_achievement_pct: Decimal
    last_status: str | None = None
    last_verified_at: datetime | None = None
    updated_at: datetime | None = None
