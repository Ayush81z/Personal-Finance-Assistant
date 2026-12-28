"""Pydantic request / response schemas for Stage 7 — ML Classification."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Risk classification
# ---------------------------------------------------------------------------


class RiskClassificationRequest(BaseModel):
    """Optional override — if omitted the endpoint uses the user's live Digital Twin data."""
    income_monthly: float | None = Field(default=None, ge=0, description="Monthly income in ₹")
    expenses_monthly: float | None = Field(default=None, ge=0, description="Monthly expenses in ₹")
    savings_rate_pct: float | None = Field(default=None, ge=-100, le=100)
    dti_ratio_pct: float | None = Field(default=None, ge=0)
    emergency_fund_months: float | None = Field(default=None, ge=0)
    total_liabilities: float | None = Field(default=None, ge=0)
    net_worth: float | None = None
    num_active_liabilities: int | None = Field(default=None, ge=0)


class RiskFeatureContribution(BaseModel):
    feature: str
    value: float
    importance: float
    explanation: str


class RiskClassificationResponse(BaseModel):
    risk_label: str = Field(description="'Low' | 'Moderate' | 'High'")
    confidence: float = Field(description="Probability of the predicted class (0–1)")
    probabilities: dict[str, float] = Field(description="Per-class probabilities")
    feature_contributions: list[RiskFeatureContribution]
    input_features: dict[str, float]
    model_version: str
    data_note: str


# ---------------------------------------------------------------------------
# Transaction category prediction
# ---------------------------------------------------------------------------


class TransactionCategoryRequest(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    amount: float = Field(ge=0)


class TransactionCategoryResponse(BaseModel):
    description: str
    amount: float
    category: str
    confidence: float
    probabilities: dict[str, float]
    model_version: str
    data_note: str


class BatchTransactionCategoryRequest(BaseModel):
    transactions: list[TransactionCategoryRequest] = Field(min_length=1, max_length=200)


class BatchTransactionCategoryResponse(BaseModel):
    results: list[TransactionCategoryResponse]


# ---------------------------------------------------------------------------
# Profile-based prediction (uses live Digital Twin)
# ---------------------------------------------------------------------------


class FinancialProfileFeaturesResponse(BaseModel):
    income_monthly: float
    expenses_monthly: float
    savings_rate_pct: float
    dti_ratio_pct: float
    emergency_fund_months: float
    total_liabilities: float
    net_worth: float
    num_active_liabilities: int
    data_note: str


class FullMlInsightsResponse(BaseModel):
    """Combined response for the main ML insights endpoint."""
    profile_features: FinancialProfileFeaturesResponse
    risk: RiskClassificationResponse
    # Latest N transaction category predictions from the user's own transactions
    recent_transaction_predictions: list[TransactionCategoryResponse]
    generated_at: str


# ---------------------------------------------------------------------------
# Model evaluation / training metrics
# ---------------------------------------------------------------------------


class ConfusionMatrixItem(BaseModel):
    row: list[int]


class ModelMetricsResponse(BaseModel):
    model_name: str
    accuracy: float
    precision_macro: float
    recall_macro: float
    f1_macro: float
    confusion_matrix: list[list[int]]
    classification_report: str
    data_note: str = "Evaluated on a 20% held-out test split of clearly-labelled synthetic data."


class RetrainResponse(BaseModel):
    risk: ModelMetricsResponse
    transaction_category: ModelMetricsResponse


# ---------------------------------------------------------------------------
# Prediction log
# ---------------------------------------------------------------------------


class MlPredictionLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    prediction_type: str
    input_data: dict[str, Any]
    predicted_label: str
    confidence: float
    model_version: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Stage 8 — Forecasting schemas
# ---------------------------------------------------------------------------


class ForecastPointSchema(BaseModel):
    month_key: str
    predicted: float
    lower_bound: float
    upper_bound: float


class ForecastResultSchema(BaseModel):
    target: str
    horizon_months: int
    model_used: str
    mae: float
    rmse: float
    r2: float | None
    train_months: int
    test_months: int
    points: list[ForecastPointSchema]
    insufficient_data: bool
    data_note: str


class FullForecastResponse(BaseModel):
    expenses: ForecastResultSchema
    income: ForecastResultSchema
    savings: ForecastResultSchema
    cash_flow: ForecastResultSchema
    net_worth: ForecastResultSchema | None = None
    history_months: int
    generated_at: str


# ---------------------------------------------------------------------------
# Stage 9 — Clustering schemas
# ---------------------------------------------------------------------------


class ClusterProfileSchema(BaseModel):
    cluster_id: int
    label: str
    description: str
    typical_savings_rate: str
    typical_income_range: str
    typical_expense_ratio: str
    improvement_areas: list[str]


class ClusteringResultResponse(BaseModel):
    assigned_cluster_id: int
    assigned_label: str
    assigned_description: str
    improvement_areas: list[str]
    silhouette_score: float | None
    all_profiles: list[ClusterProfileSchema]
    input_features: dict[str, float]
    model_version: str
    data_note: str


# ---------------------------------------------------------------------------
# Stage 10 — Tax Engine schemas
# ---------------------------------------------------------------------------


class TaxSlabItem(BaseModel):
    from_amount: float
    to_amount: float | None
    rate_pct: float
    tax_on_slab: float


class TaxDeductionInput(BaseModel):
    section_80c: float = Field(default=0, ge=0, description="80C investments (ELSS, PPF, LIC, etc.)")
    section_80d: float = Field(default=0, ge=0, description="80D health insurance")
    section_80ccd_1b: float = Field(default=0, ge=0, description="NPS additional contribution")
    section_80tta: float = Field(default=0, ge=0, description="Savings account interest")
    hra_exempt: float = Field(default=0, ge=0, description="HRA exemption claimed")
    lta_exempt: float = Field(default=0, ge=0, description="LTA exemption")
    other_deductions: float = Field(default=0, ge=0, description="Other eligible deductions")


class TaxCalculationRequest(BaseModel):
    financial_year: str = Field(default="FY2026-27", description="e.g. FY2026-27")
    regime: Literal["new", "old"] = Field(default="new")
    gross_salary_income: float = Field(default=0, ge=0)
    other_income: float = Field(default=0, ge=0, description="Interest, rental, freelance, etc.")
    tds_already_deducted: float = Field(default=0, ge=0)
    advance_tax_paid: float = Field(default=0, ge=0)
    deductions: TaxDeductionInput = Field(default_factory=TaxDeductionInput)
    age: int = Field(default=30, ge=0, le=120)


class TaxCalculationResponse(BaseModel):
    financial_year: str
    regime: str
    gross_total_income: float
    standard_deduction: float
    total_deductions: float
    taxable_income: float
    slabs: list[TaxSlabItem]
    tax_before_rebate: float
    rebate_87a: float
    tax_after_rebate: float
    surcharge: float
    health_education_cess: float
    total_tax_liability: float
    tds_already_deducted: float
    advance_tax_paid: float
    net_tax_payable: float
    is_estimate: bool = True
    estimate_note: str
    rule_version: str


class TaxRegimeComparisonResponse(BaseModel):
    financial_year: str
    old_regime: TaxCalculationResponse
    new_regime: TaxCalculationResponse
    recommended_regime: str
    tax_saving: float
    recommendation_reason: str
