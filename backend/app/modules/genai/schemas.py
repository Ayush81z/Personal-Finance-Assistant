"""Pydantic schemas for Stage 14 - Generative AI Financial Assistant."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.optimisation.schemas import ActionPlanResponse

ReportSectionKey = Literal[
    "overview",
    "cashflow",
    "transactions",
    "goals",
    "forecasts",
    "tax",
    "recommendations",
    "risk_and_cluster",
    "action_plans",
]

REPORT_SECTION_KEYS: tuple[ReportSectionKey, ...] = (
    "overview",
    "cashflow",
    "transactions",
    "goals",
    "forecasts",
    "tax",
    "recommendations",
    "risk_and_cluster",
    "action_plans",
)

ReportType = Literal[
    "comprehensive",
    "cashflow",
    "net_worth",
    "goals",
    "tax",
    "custom",
]


class AiConversationCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)


class AiConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class AiMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant"]
    content: str
    context_references: dict[str, Any] = Field(default_factory=dict)
    model_identifier: str | None = None
    prompt_version: str | None = None
    created_at: datetime


class AiConversationSummaryResponse(BaseModel):
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    last_message_preview: str | None = None


class AiConversationResponse(BaseModel):
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[AiMessageResponse] = Field(default_factory=list)


class ChatMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class SourceFigureItem(BaseModel):
    label: str
    value: Any = None
    unit: str | None = None


class SourceFigureResponse(BaseModel):
    tool: str
    title: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    figures: list[SourceFigureItem] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)


class PendingActionProposal(BaseModel):
    proposal_id: str
    status: Literal["pending_approval"]
    action: str
    proposal: dict[str, Any]
    requires_user_approval: bool = True
    summary: str


class ChatResponse(BaseModel):
    conversation_id: UUID
    user_message: AiMessageResponse
    assistant_message: AiMessageResponse
    model_identifier: str
    source_figures: list[SourceFigureResponse] = Field(default_factory=list)
    pending_action: PendingActionProposal | None = None


class AiStatusResponse(BaseModel):
    configured: bool
    provider: str = "groq"
    selected_model: str | None = None
    available_models: list[str] = Field(default_factory=list)
    fallback_models: list[str] = Field(default_factory=list)
    preferred_models: list[str] = Field(default_factory=list)
    detail: str | None = None
    suggested_questions: list[str] = Field(default_factory=list)


class ActionApprovalRequest(BaseModel):
    proposal_id: str = Field(min_length=1, max_length=80)
    approved: bool
    decision_notes: str | None = Field(default=None, max_length=2000)


class ActionApprovalResponse(BaseModel):
    status: Literal["approved", "rejected"]
    message: str
    action_plan: ActionPlanResponse | None = None
    assistant_message: AiMessageResponse


class ReportGenerateRequest(BaseModel):
    report_name: str | None = Field(default=None, max_length=200)
    report_type: ReportType = "comprehensive"
    period_start: date
    period_end: date
    selected_sections: list[ReportSectionKey] = Field(
        default_factory=lambda: list(REPORT_SECTION_KEYS),
        min_length=1,
        max_length=len(REPORT_SECTION_KEYS),
    )
    user_instructions: str | None = Field(default=None, max_length=1000)
