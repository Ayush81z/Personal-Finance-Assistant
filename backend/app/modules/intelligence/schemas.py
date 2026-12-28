from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from app.core.pagination import MoneyDecimal
from app.modules.finance.schemas import (
    AccountResponse,
    CommitmentResponse,
    IncomeSourceResponse,
)
from app.modules.twin.schemas import AssetResponse, GoalResponse, LiabilityResponse
from pydantic import BaseModel, ConfigDict


class OverviewSummaryResponse(BaseModel):
    recorded_net_worth: MoneyDecimal | None
    recorded_total_assets: MoneyDecimal
    recorded_total_liabilities: MoneyDecimal
    available_cash: MoneyDecimal
    reserved_cash: MoneyDecimal
    period_start: date
    period_end: date
    period_received_income: MoneyDecimal
    period_consumption_expenditure: MoneyDecimal
    period_savings: MoneyDecimal
    upcoming_commitments_count: int
    upcoming_commitments_total: MoneyDecimal
    active_goals_count: int
    average_goal_completion_percentage: Decimal
    data_coverage_notes: list[str]
    as_of: datetime


class CategoryBreakdownItem(BaseModel):
    category_id: UUID | None = None
    category_name: str
    transaction_type: str
    total_amount: MoneyDecimal


class CashflowPeriodPoint(BaseModel):
    period: str
    received_income: MoneyDecimal
    consumption_expenditure: MoneyDecimal
    net_cash_movement: MoneyDecimal


class CashflowSummaryResponse(BaseModel):
    start_date: date
    end_date: date
    received_income: MoneyDecimal
    consumption_expenditure: MoneyDecimal
    interest_expenditure: MoneyDecimal
    investment_contributions: MoneyDecimal
    debt_principal_repayments: MoneyDecimal
    internal_transfers: MoneyDecimal
    net_cash_movement: MoneyDecimal
    savings_amount: MoneyDecimal
    savings_rate: Decimal | None
    savings_definition: str
    category_breakdown: list[CategoryBreakdownItem]
    series: list[CashflowPeriodPoint]


class TwinAssetAllocationItem(BaseModel):
    category: str
    amount: MoneyDecimal
    percentage: Decimal
    liquidity: Literal["liquid", "illiquid"]


class TwinHealthIndicator(BaseModel):
    key: str
    label: str
    value: Decimal | None = None
    unit: Literal["currency", "percent", "months", "ratio"]
    status: Literal["good", "moderate", "attention", "unavailable"]
    unavailable_reason: str | None = None
    explanation: str


class TwinMonthlyCashflowSummary(BaseModel):
    period_start: date
    period_end: date
    actual_income: MoneyDecimal | None
    expected_income: MoneyDecimal
    actual_expenditure: MoneyDecimal | None
    essential_expenses: MoneyDecimal | None
    discretionary_expenses: MoneyDecimal | None
    interest_expenditure: MoneyDecimal | None
    expected_commitments: MoneyDecimal
    monthly_debt_emi: MoneyDecimal
    monthly_surplus: MoneyDecimal | None
    excluded_transfers: MoneyDecimal
    excluded_investments: MoneyDecimal
    excluded_debt_principal: MoneyDecimal


class TwinMonthlyTrendPoint(BaseModel):
    period: str
    received_income: MoneyDecimal
    consumption_expenditure: MoneyDecimal
    interest_expenditure: MoneyDecimal
    savings_amount: MoneyDecimal


class FinancialTwinStateResponse(BaseModel):
    accounts: list[AccountResponse]
    assets: list[AssetResponse]
    liabilities: list[LiabilityResponse]
    income_sources: list[IncomeSourceResponse]
    recurring_commitments: list[CommitmentResponse]
    goals: list[GoalResponse]
    recorded_total_assets: MoneyDecimal
    recorded_total_liabilities: MoneyDecimal
    recorded_net_worth: MoneyDecimal
    available_cash: MoneyDecimal
    available_unreserved_cash: MoneyDecimal
    reserved_cash: MoneyDecimal
    liquid_assets: MoneyDecimal
    illiquid_assets: MoneyDecimal
    asset_allocation: list[TwinAssetAllocationItem]
    monthly_cashflow: TwinMonthlyCashflowSummary
    health_indicators: list[TwinHealthIndicator]
    monthly_trends: list[TwinMonthlyTrendPoint]
    data_coverage_notes: list[str]
    missing_or_stale_info: list[str]
    as_of: datetime


class NetWorthSnapshotItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    snapshot_date: date
    financial_period: str
    total_assets: MoneyDecimal
    total_liabilities: MoneyDecimal
    net_worth: MoneyDecimal
    available_cash: MoneyDecimal
    recorded_income: MoneyDecimal
    recorded_expenditure: MoneyDecimal
    calculation_version: str
    data_coverage: Decimal
    created_at: datetime


class NetWorthHistoryResponse(BaseModel):
    snapshots: list[NetWorthSnapshotItem]
    monthly_trends: list[TwinMonthlyTrendPoint] = []
    missing_periods_note: str


# --- Read-only Intelligence & GenAI Persistence ---


class ForecastValueItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    forecast_date: date
    predicted_value: MoneyDecimal
    lower_bound: MoneyDecimal
    upper_bound: MoneyDecimal


class ForecastRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    forecast_type: str
    forecast_horizon: int
    model_version: str
    input_snapshot_id: UUID | None = None
    execution_status: str
    generated_at: datetime
    provenance: str = "simulated"
    values: list[ForecastValueItem] = []


class TaxAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    financial_year: str
    tax_regime: str
    gross_income: MoneyDecimal
    eligible_deductions: MoneyDecimal
    taxable_income: MoneyDecimal
    estimated_tax: MoneyDecimal
    recorded_tds: MoneyDecimal
    advance_tax_paid: MoneyDecimal
    rule_version: str
    calculation_status: str
    calculated_at: datetime


class TaxReserveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    financial_year: str
    target_amount: MoneyDecimal
    funded_amount: MoneyDecimal
    remaining_shortfall: MoneyDecimal
    target_date: date
    status: str


class ScenarioStrategyItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    strategy_name: str
    proposed_changes: dict[str, Any]
    projected_outcomes: dict[str, Any]
    constraints: dict[str, Any]
    feasibility_status: str


class FinancialScenarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    scenario_name: str
    baseline_snapshot_id: UUID | None = None
    assumptions: dict[str, Any]
    objective: str
    status: str
    provenance: str = "simulated"
    created_at: datetime
    updated_at: datetime
    strategies: list[ScenarioStrategyItem] = []


class ActionTaskItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_description: str
    target_amount: MoneyDecimal | None = None
    due_date: date | None = None
    completion_status: str
    verification_status: str
    completed_at: datetime | None = None
    verified_at: datetime | None = None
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
    target_amount: MoneyDecimal | None = None
    monthly_contribution: MoneyDecimal | None = None
    duration_months: int | None = None
    decision_notes: str | None = None
    baseline_captured_at: datetime | None = None
    approval_status: str
    execution_status: str
    approved_at: datetime | None = None
    rejected_at: datetime | None = None
    completed_at: datetime | None = None
    target_date: date | None = None
    created_at: datetime
    updated_at: datetime | None = None
    tasks: list[ActionTaskItem] = []


class FinancialReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    report_name: str
    report_type: str
    period_start: date
    period_end: date
    selected_sections: list[str]
    financial_snapshot_id: UUID | None = None
    generated_content: dict[str, Any]
    generation_status: str
    created_at: datetime


class GeneratedContentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    content_type: str
    title: str
    user_instructions: str | None = None
    financial_context: dict[str, Any]
    generated_text: str
    prompt_version: str | None = None
    created_at: datetime
    updated_at: datetime
