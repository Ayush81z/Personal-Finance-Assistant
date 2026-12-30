"""Stage 10 — Tax calculation API endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.ml.schemas import (
    TaxCalculationRequest,
    TaxCalculationResponse,
    TaxRegimeComparisonResponse,
    TaxSlabItem,
)
from app.modules.tax.calculator import calculate_tax, compare_regimes
from app.modules.users.models import User

router = APIRouter(prefix="/tax", tags=["tax-engine"])


def _result_to_response(result) -> TaxCalculationResponse:
    return TaxCalculationResponse(
        financial_year=result.financial_year,
        regime=result.regime,
        gross_total_income=result.gross_total_income,
        standard_deduction=result.standard_deduction,
        total_deductions=result.total_deductions,
        taxable_income=result.taxable_income,
        slabs=[
            TaxSlabItem(
                from_amount=s.from_amount,
                to_amount=s.to_amount,
                rate_pct=s.rate_pct,
                tax_on_slab=s.tax_on_slab,
            )
            for s in result.slabs
        ],
        tax_before_rebate=result.tax_before_rebate,
        rebate_87a=result.rebate_87a,
        tax_after_rebate=result.tax_after_rebate,
        surcharge=result.surcharge,
        health_education_cess=result.health_education_cess,
        total_tax_liability=result.total_tax_liability,
        tds_already_deducted=result.tds_already_deducted,
        advance_tax_paid=result.advance_tax_paid,
        net_tax_payable=result.net_tax_payable,
        is_estimate=result.is_estimate,
        estimate_note=result.estimate_note,
        rule_version=result.rule_version,
    )


@router.post(
    "/calculate",
    response_model=TaxCalculationResponse,
    summary="Calculate Indian income tax for a given financial year and regime",
    description=(
        "Deterministic calculation using versioned Indian tax rules. "
        "Result is clearly labelled as an estimate. Never uses AI for tax math."
    ),
)
def calculate(
    body: TaxCalculationRequest,
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
    db: Annotated[Session, Depends(get_db)],  # noqa: ARG001
) -> TaxCalculationResponse:
    result = calculate_tax(
        financial_year=body.financial_year,
        regime=body.regime,
        gross_salary_income=body.gross_salary_income,
        other_income=body.other_income,
        tds_already_deducted=body.tds_already_deducted,
        advance_tax_paid=body.advance_tax_paid,
        deductions_input=body.deductions.model_dump(),
        age=body.age,
    )
    return _result_to_response(result)


@router.post(
    "/compare",
    response_model=TaxRegimeComparisonResponse,
    summary="Compare old vs new tax regime and recommend the lower-tax option",
)
def compare(
    body: TaxCalculationRequest,
    current_user: Annotated[User, Depends(get_current_user)],  # noqa: ARG001
    db: Annotated[Session, Depends(get_db)],  # noqa: ARG001
) -> TaxRegimeComparisonResponse:
    old, new, rec, saving, reason = compare_regimes(
        financial_year=body.financial_year,
        gross_salary_income=body.gross_salary_income,
        other_income=body.other_income,
        tds_already_deducted=body.tds_already_deducted,
        advance_tax_paid=body.advance_tax_paid,
        deductions_input=body.deductions.model_dump(),
        age=body.age,
    )
    return TaxRegimeComparisonResponse(
        financial_year=body.financial_year,
        old_regime=_result_to_response(old),
        new_regime=_result_to_response(new),
        recommended_regime=rec,
        tax_saving=saving,
        recommendation_reason=reason,
    )
