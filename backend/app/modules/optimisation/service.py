"""Service layer for Stages 11, 12, 13."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams, round_money
from app.modules.etl.models import MonthlyAnalytics
from app.modules.finance.models import Transaction, TransactionCategory
from app.modules.finance.repository import FinanceRepository
from app.modules.finance.service import CONSUMPTION_TYPES, FinanceService
from app.modules.intelligence.models import (
    ActionHistory,
    ActionPlan,
    ActionTask,
    OutcomeVerification,
    RecommendationEffectiveness,
    TaxAssessment,
)
from app.modules.intelligence.service import IntelligenceService
from app.modules.ml.classifier import predict_risk
from app.modules.ml.clustering import predict_cluster
from app.modules.ml.forecaster import MonthlyRecord, forecast_series
from app.modules.optimisation.engine import FinancialSnapshot, run_optimisation
from app.modules.optimisation.schemas import (
    ActionHistoryResponse,
    ActionPlanCreate,
    ActionPlanFromRecommendationRequest,
    ActionPlanResponse,
    ActionPlanUpdate,
    ActionTaskCreate,
    ActionTaskItemResponse,
    ActionTaskUpdate,
    MetricComparison,
    OutcomeVerificationResponse,
    RecommendationEffectivenessResponse,
    RecommendationResponse,
    RecommendationsResponse,
)
from app.modules.tax.calculator import calculate_tax, compare_regimes
from app.modules.tax.rules import SUPPORTED_FINANCIAL_YEARS, get_rule_set
from app.modules.users.models import UserPreference
from sqlalchemy import func, select
from sqlalchemy.orm import Session

TWO_DP = Decimal("0.01")
MONTH_DAYS = Decimal("30")
DEFAULT_FINANCIAL_YEAR = "FY2026-27"
FREQUENCY_ANNUAL_MULTIPLIER = {
    "monthly": Decimal("12"),
    "quarterly": Decimal("4"),
    "annual": Decimal("1"),
    "irregular": Decimal("12"),
}
EXPECTED_MONTHLY_KEYS = ("monthly_savings", "monthly_investments", "monthly_debt_principal")
ATTRIBUTION_NOTE = (
    "This comparison reports observed changes in recorded transactions over the verification "
    "period. It does not establish that the action or recommendation caused these changes; "
    "other factors may have contributed."
)


def _d(v: Any) -> Decimal:
    if v is None:
        return Decimal("0")
    try:
        return Decimal(str(v))
    except Exception:
        return Decimal("0")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _json_safe(value: Any) -> Any:
    """Convert Decimal/date values into JSONB-serialisable primitives."""
    if isinstance(value, Decimal):
        return float(_q2(value))
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    return value


def _add_months(start: date, months: int) -> date:
    total = start.year * 12 + (start.month - 1) + max(1, months)
    year, month_idx = divmod(total, 12)
    month = month_idx + 1
    if month == 12:
        next_month_first = date(year + 1, 1, 1)
    else:
        next_month_first = date(year, month + 1, 1)
    last_day = (next_month_first - date.resolution).day
    return date(year, month, min(start.day, last_day))


def _derive_duration_months(target_date: date | None, today: date) -> int | None:
    if target_date is None:
        return None
    days = max(1, (target_date - today).days)
    return max(1, min(600, (days + 29) // 30))


def _parse_period_dates(period_start: date, period_end: date) -> Decimal:
    if period_start > period_end:
        raise InvalidRequestError(
            "Verification period start must be on or before the verification period end."
        )
    if period_end > date.today():
        raise InvalidRequestError("Verification period cannot end in the future.")
    days = (period_end - period_start).days + 1
    return Decimal(days) / MONTH_DAYS


# ---------------------------------------------------------------------------
# Stage 11 — deterministic tax context helper
# ---------------------------------------------------------------------------


def build_tax_context(
    *,
    financial_year: str,
    gross_salary_income: float,
    other_income: float,
    tds_already_deducted: float = 0.0,
    advance_tax_paid: float = 0.0,
    deductions_input: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run Stage 10 calculations and identify eligible deduction headroom.

    All values are deterministic estimates produced by the Stage 10 calculator.
    """
    fy = financial_year if financial_year in SUPPORTED_FINANCIAL_YEARS else DEFAULT_FINANCIAL_YEAR
    salary = max(0.0, float(gross_salary_income))
    other = max(0.0, float(other_income))
    tds = max(0.0, float(tds_already_deducted))
    advance = max(0.0, float(advance_tax_paid))
    deductions = {
        str(k): max(0.0, float(v))
        for k, v in (deductions_input or {}).items()
        if v is not None
    }

    try:
        old, new, recommended, saving, reason = compare_regimes(
            fy, salary, other, tds, advance, deductions
        )
    except (ValueError, KeyError):
        return {}

    rule = get_rule_set(fy, "old")
    base_old = calculate_tax(fy, "old", salary, other, tds, advance, deductions)
    section_specs = [
        (
            "section_80c",
            "80C",
            "Investments such as PPF, ELSS, EPF and life insurance premiums",
            rule.max_80c,
        ),
        (
            "section_80d",
            "80D",
            "Health insurance premiums for self and family",
            rule.max_80d_self,
        ),
        (
            "section_80ccd_1b",
            "80CCD(1B)",
            "Additional contributions to the National Pension System",
            rule.max_80ccd_1b,
        ),
        (
            "section_80tta",
            "80TTA",
            "Interest earned on savings bank accounts",
            rule.max_80tta,
        ),
    ]

    combined = dict(deductions)
    opportunities: list[dict[str, Any]] = []
    total_headroom = 0.0
    for key, section, description, limit in section_specs:
        used = max(0.0, min(float(combined.get(key, 0.0) or 0.0), float(limit)))
        headroom = max(0.0, float(limit) - used)
        if headroom <= 0:
            continue
        single = dict(deductions)
        single[key] = used + headroom
        single_calc = calculate_tax(fy, "old", salary, other, tds, advance, single)
        saving_for_section = round(
            max(0.0, base_old.total_tax_liability - single_calc.total_tax_liability), 2
        )
        opportunities.append(
            {
                "section": section,
                "key": key,
                "description": description,
                "max_limit": round(float(limit), 2),
                "current_used": round(used, 2),
                "headroom": round(headroom, 2),
                "potential_tax_saving": saving_for_section,
            }
        )
        combined[key] = used + headroom
        total_headroom += headroom

    combined_calc = calculate_tax(fy, "old", salary, other, tds, advance, combined)
    total_saving = round(
        max(0.0, base_old.total_tax_liability - combined_calc.total_tax_liability), 2
    )

    return {
        "financial_year": fy,
        "rule_version": old.rule_version,
        "gross_income": round(salary + other, 2),
        "old_regime_tax": round(old.total_tax_liability, 2),
        "new_regime_tax": round(new.total_tax_liability, 2),
        "recommended_regime": recommended,
        "tax_saving": round(saving, 2),
        "reason": reason,
        "estimated_annual_tax": round(
            new.total_tax_liability if recommended == "new" else old.total_tax_liability, 2
        ),
        "tds_deducted": round(tds, 2),
        "advance_tax_paid": round(advance, 2),
        "deduction_opportunities": opportunities,
        "total_deduction_headroom": round(total_headroom, 2),
        "deduction_savings_estimate": total_saving,
        "is_estimate": True,
        "estimate_note": (
            "Tax figures are deterministic estimates based on recorded income, TDS and "
            "deduction inputs. Consult a qualified tax professional before filing."
        ),
    }


def _build_tax_context_for_user(
    session: Session,
    user_id: UUID,
    *,
    twin: Any,
    income_monthly: Decimal,
) -> dict[str, Any]:
    prefs = session.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    fy = (
        prefs.preferred_financial_year
        if prefs and prefs.preferred_financial_year in SUPPORTED_FINANCIAL_YEARS
        else DEFAULT_FINANCIAL_YEAR
    )

    gross_salary = Decimal("0")
    other_income = Decimal("0")
    annual_tds = Decimal("0")
    for src in getattr(twin, "income_sources", []) or []:
        if getattr(src, "status", None) != "active":
            continue
        mult = FREQUENCY_ANNUAL_MULTIPLIER.get(str(src.payment_frequency), Decimal("12"))
        gross = _d(src.expected_gross_amount) * mult
        if src.income_type == "employment":
            gross_salary += gross
        else:
            other_income += gross
        annual_tds += _d(src.expected_tds) * mult

    assessment = session.scalar(
        select(TaxAssessment)
        .where(TaxAssessment.user_id == user_id)
        .order_by(TaxAssessment.calculated_at.desc(), TaxAssessment.id.desc())
        .limit(1)
    )
    advance_tax = Decimal("0")
    if assessment is not None and assessment.financial_year == fy:
        annual_tds = max(annual_tds, _d(assessment.recorded_tds))
        advance_tax = _d(assessment.advance_tax_paid)
        if gross_salary + other_income <= 0:
            gross_salary = _d(assessment.gross_income)

    if gross_salary + other_income <= 0 and income_monthly > 0:
        gross_salary = income_monthly * Decimal("12")

    return build_tax_context(
        financial_year=fy,
        gross_salary_income=float(gross_salary),
        other_income=float(other_income),
        tds_already_deducted=float(annual_tds),
        advance_tax_paid=float(advance_tax),
        deductions_input={},
    )


def _fetch_expense_breakdown(
    session: Session,
    user_id: UUID,
    start: date,
    end: date,
) -> dict[tuple[str, str], Decimal]:
    category_name = func.coalesce(
        TransactionCategory.name, Transaction.transaction_type, "Uncategorised"
    )
    rows = session.execute(
        select(
            category_name,
            Transaction.transaction_type,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .select_from(Transaction)
        .outerjoin(TransactionCategory, TransactionCategory.id == Transaction.category_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.archived_at.is_(None),
            Transaction.provenance != "simulated",
            Transaction.transaction_type.in_(CONSUMPTION_TYPES),
            Transaction.transaction_date >= start,
            Transaction.transaction_date <= end,
        )
        .group_by(category_name, Transaction.transaction_type)
    ).all()
    return {
        (str(name or "Uncategorised"), str(ttype or "essential_expense")): round_money(
            Decimal(str(total or 0))
        )
        for name, ttype, total in rows
    }


def _expense_categories_context(
    session: Session,
    user_id: UUID,
    today: date,
) -> tuple[list[dict[str, Any]], Decimal]:
    # Compare two equal trailing 30-day windows so a partial calendar month does
    # not systematically understate current spending versus the prior month.
    current_start = today - timedelta(days=29)
    prev_end = current_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=29)

    current_rows = _fetch_expense_breakdown(session, user_id, current_start, today)
    previous_rows = _fetch_expense_breakdown(session, user_id, prev_start, prev_end)

    merged: dict[str, dict[str, Any]] = {}
    discretionary_total = Decimal("0")
    for (name, ttype), amount in current_rows.items():
        bucket = merged.setdefault(
            name,
            {"current": Decimal("0"), "previous": Decimal("0"), "types": set()},
        )
        bucket["current"] += amount
        bucket["types"].add(ttype)
        if ttype == "discretionary_expense":
            discretionary_total += amount
    for (name, ttype), amount in previous_rows.items():
        bucket = merged.setdefault(
            name,
            {"current": Decimal("0"), "previous": Decimal("0"), "types": set()},
        )
        bucket["previous"] += amount
        bucket["types"].add(ttype)

    categories: list[dict[str, Any]] = []
    for name, bucket in merged.items():
        types = bucket["types"]
        category_type = (
            "discretionary_expense"
            if "discretionary_expense" in types
            else sorted(types)[0] if types else "essential_expense"
        )
        categories.append(
            {
                "category": name,
                "category_type": category_type,
                "transaction_type": category_type,
                "amount": float(_q2(bucket["current"])),
                "previous_amount": float(_q2(bucket["previous"])),
            }
        )
    categories.sort(key=lambda item: (-item["amount"], item["category"]))
    return categories, round_money(discretionary_total)


def _historical_effectiveness(session: Session, user_id: UUID) -> dict[str, dict[str, Any]]:
    rows = list(
        session.scalars(
            select(RecommendationEffectiveness).where(
                RecommendationEffectiveness.user_id == user_id
            )
        )
    )
    history: dict[str, dict[str, Any]] = {}
    for row in rows:
        history[row.recommendation_key] = {
            "attempts": row.attempts or 0,
            "achieved_count": row.achieved_count or 0,
            "partially_achieved_count": row.partially_achieved_count or 0,
            "not_achieved_count": row.not_achieved_count or 0,
            "insufficient_count": row.insufficient_count or 0,
            "average_achievement_pct": row.average_achievement_pct or Decimal("0.00"),
            "last_status": row.last_status,
            "last_verified_at": (
                row.last_verified_at.isoformat() if row.last_verified_at else None
            ),
        }
    return history


# ---------------------------------------------------------------------------
# Stage 11 — Optimisation service
# ---------------------------------------------------------------------------


class OptimisationService:
    """Stage 11 — Generate recommendations from live Digital Twin data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._intelligence = IntelligenceService(session)

    def get_recommendations(self, user_id: UUID) -> RecommendationsResponse:
        twin = self._intelligence.get_financial_twin_state(user_id)
        prefs = self._session.scalar(select(UserPreference).where(UserPreference.user_id == user_id))

        income_monthly = _d(
            twin.monthly_cashflow.actual_income or twin.monthly_cashflow.expected_income
        )
        expenses_monthly = _d(
            twin.monthly_cashflow.actual_expenditure
            or twin.monthly_cashflow.expected_commitments
        )
        if twin.monthly_cashflow.monthly_surplus is not None:
            savings_monthly = _d(twin.monthly_cashflow.monthly_surplus)
        else:
            savings_monthly = income_monthly - expenses_monthly
        savings_rate = (
            (savings_monthly / income_monthly * Decimal("100")).quantize(TWO_DP)
            if income_monthly > 0
            else Decimal("0")
        )

        dti_pct = Decimal("0")
        ef_months = Decimal("0")
        for ind in twin.health_indicators:
            if ind.key == "debt_to_income_ratio" and ind.value is not None:
                dti_pct = _d(ind.value)
            if ind.key == "emergency_fund_coverage" and ind.value is not None:
                ef_months = _d(ind.value)

        target_ef_months = Decimal(str(prefs.emergency_fund_months if prefs else 6))
        if target_ef_months <= 0:
            target_ef_months = Decimal("6")
        reserved_cash = max(
            _d(twin.reserved_cash),
            _d(prefs.minimum_cash_reserve) if prefs else Decimal("0"),
        )

        active_liabs = [
            {
                "name": liab.liability_name,
                "rate_pct": float(liab.interest_rate) if liab.interest_rate else 0,
                "emi": float(liab.emi_amount) if liab.emi_amount else 0,
                "outstanding": (
                    float(liab.current_outstanding_principal)
                    if liab.current_outstanding_principal
                    else 0
                ),
            }
            for liab in twin.liabilities
            if liab.status == "active"
        ]

        alloc = [
            {
                "category": asset.category,
                "amount": float(asset.amount),
                "percentage": float(asset.percentage),
                "liquidity": asset.liquidity,
            }
            for asset in twin.asset_allocation
        ]

        goals = [
            {
                "id": str(goal.id),
                "name": goal.goal_name,
                "target": float(goal.target_amount),
                "funded": float(goal.funded_amount),
                "target_date": str(goal.target_date),
            }
            for goal in twin.goals
            if goal.status == "active"
        ]

        # Stage 8 forecasts
        monthly_rows = list(
            self._session.scalars(
                select(MonthlyAnalytics)
                .where(MonthlyAnalytics.user_id == user_id)
                .order_by(MonthlyAnalytics.month_key.asc())
            )
        )
        records = [
            MonthlyRecord(
                row.month_key,
                float(row.total_income),
                float(row.total_expenditure),
                float(row.net_savings),
            )
            for row in monthly_rows
        ]
        fc_expenses_next: Decimal | None = None
        fc_income_next: Decimal | None = None
        try:
            fc_exp = forecast_series(records, "expenses", horizon_months=1)
            fc_inc = forecast_series(records, "income", horizon_months=1)
            if not fc_exp.insufficient_data and fc_exp.points:
                fc_expenses_next = Decimal(str(fc_exp.points[0].predicted))
            if not fc_inc.insufficient_data and fc_inc.points:
                fc_income_next = Decimal(str(fc_inc.points[0].predicted))
        except Exception:
            pass

        # Stage 7 risk classification
        risk_label = "Unknown"
        try:
            risk = predict_risk(
                income_monthly=float(income_monthly),
                expenses_monthly=float(expenses_monthly),
                savings_rate_pct=float(savings_rate),
                dti_ratio_pct=float(dti_pct),
                emergency_fund_months=float(ef_months),
                total_liabilities=float(_d(twin.recorded_total_liabilities)),
                net_worth=float(_d(twin.recorded_net_worth)),
                num_active_liabilities=len(active_liabs),
            )
            risk_label = risk.risk_label
        except Exception:
            pass

        # Stage 9 behavioural cluster
        cluster_label = "Unknown"
        try:
            pred = predict_cluster(
                savings_rate_pct=float(savings_rate),
                expense_ratio_pct=(
                    float(expenses_monthly / income_monthly * Decimal("100"))
                    if income_monthly > 0
                    else 100.0
                ),
                dti_ratio_pct=float(dti_pct),
                emergency_fund_months=float(ef_months),
                net_worth_to_income=(
                    float(_d(twin.recorded_net_worth) / (income_monthly * Decimal("12")))
                    if income_monthly > 0
                    else 0.0
                ),
                num_active_liabilities=len(active_liabs),
            )
            cluster_label = pred.label
        except Exception:
            pass

        expense_categories, discretionary_spending = _expense_categories_context(
            self._session, user_id, date.today()
        )
        tax_context = _build_tax_context_for_user(
            self._session, user_id, twin=twin, income_monthly=income_monthly
        )
        estimated_annual_tax = _d(tax_context.get("estimated_annual_tax"))
        tds_deducted = _d(tax_context.get("tds_deducted"))
        recommended_regime = str(tax_context.get("recommended_regime") or "Unknown")
        historical = _historical_effectiveness(self._session, user_id)

        # ``FinancialTwinStateResponse.available_cash`` is already net of reserved
        # cash; the optimisation engine expects gross available cash and subtracts
        # reserved_cash itself for unreserved/idle-cash analysis.
        gross_available_cash = _d(twin.available_cash) + _d(twin.reserved_cash)
        snapshot = FinancialSnapshot(
            income_monthly=income_monthly,
            expenses_monthly=expenses_monthly,
            savings_monthly=savings_monthly,
            savings_rate_pct=savings_rate,
            available_cash=gross_available_cash,
            reserved_cash=reserved_cash,
            liquid_assets=_d(twin.liquid_assets),
            total_liabilities=_d(twin.recorded_total_liabilities),
            active_liabilities=active_liabs,
            dti_ratio_pct=dti_pct,
            emergency_fund_months=ef_months,
            net_worth=_d(twin.recorded_net_worth),
            total_assets=_d(twin.recorded_total_assets),
            asset_allocation=alloc,
            goals=goals,
            estimated_annual_tax=estimated_annual_tax,
            tds_deducted=tds_deducted,
            recommended_regime=recommended_regime,
            risk_label=risk_label,
            cluster_label=cluster_label,
            forecasted_expenses_next_month=fc_expenses_next,
            forecasted_income_next_month=fc_income_next,
            target_emergency_fund_months=target_ef_months,
            emergency_fund_build_months=12,
            discretionary_spending=discretionary_spending,
            expense_categories=expense_categories,
            tax_comparison=tax_context,
            tax_deductions=list(tax_context.get("deduction_opportunities") or []),
            historical_effectiveness=historical,
        )

        recs = run_optimisation(snapshot)
        return RecommendationsResponse(
            recommendations=[
                RecommendationResponse(
                    id=rec.id,
                    category=rec.category,
                    title=rec.title,
                    reason=rec.reason,
                    expected_impact=round_money(rec.expected_impact),
                    impact_description=rec.impact_description,
                    priority=rec.priority,
                    supporting_figures=rec.supporting_figures,
                    potential_risks=rec.potential_risks,
                    suggested_action=rec.suggested_action,
                    calculation_trace=rec.calculation_trace,
                    expected_monthly_savings=(
                        round_money(rec.expected_monthly_savings)
                        if rec.expected_monthly_savings is not None
                        else None
                    ),
                    suggested_target_amount=(
                        round_money(rec.suggested_target_amount)
                        if rec.suggested_target_amount is not None
                        else None
                    ),
                    suggested_monthly_contribution=(
                        round_money(rec.suggested_monthly_contribution)
                        if rec.suggested_monthly_contribution is not None
                        else None
                    ),
                    suggested_duration_months=rec.suggested_duration_months,
                    plan_expected_outcome=rec.plan_expected_outcome,
                )
                for rec in recs
            ],
            generated_at=datetime.now(UTC).isoformat(),
            snapshot_note=(
                "Recommendations derived deterministically from live PostgreSQL financial data. "
                f"Cluster: {cluster_label}. ML risk profile: {risk_label}. "
                "No automatic financial actions are taken."
            ),
        )


# ---------------------------------------------------------------------------
# Stage 13 — financial position capture and pure outcome evaluation
# ---------------------------------------------------------------------------


def _twin_position(session: Session, user_id: UUID) -> dict[str, Any]:
    try:
        twin = IntelligenceService(session).get_financial_twin_state(user_id)
    except Exception:
        return {}
    indicators = {
        ind.key: (float(ind.value) if ind.value is not None else None)
        for ind in twin.health_indicators
    }
    active_goals = [g for g in twin.goals if g.status == "active"]
    return {
        "available_cash": float(_d(twin.available_cash)),
        "reserved_cash": float(_d(twin.reserved_cash)),
        "available_unreserved_cash": float(_d(twin.available_unreserved_cash)),
        "liquid_assets": float(_d(twin.liquid_assets)),
        "total_assets": float(_d(twin.recorded_total_assets)),
        "total_liabilities": float(_d(twin.recorded_total_liabilities)),
        "net_worth": float(_d(twin.recorded_net_worth)),
        "emergency_fund_months": indicators.get("emergency_fund_coverage"),
        "dti_ratio_pct": indicators.get("debt_to_income_ratio"),
        "active_goals_count": len(active_goals),
        "average_goal_completion_pct": (
            float(
                sum((Decimal(str(g.completion_percentage)) for g in active_goals), Decimal("0"))
                / Decimal(len(active_goals))
            )
            if active_goals
            else None
        ),
        "active_liabilities": [
            {
                "name": liab.liability_name,
                "outstanding": float(_d(liab.current_outstanding_principal)),
                "rate_pct": float(_d(liab.interest_rate)),
                "emi": float(_d(liab.emi_amount)),
            }
            for liab in twin.liabilities
            if liab.status == "active"
        ],
    }


def _summary_position(summary: Any, basis: str) -> dict[str, Any]:
    income = _d(summary.received_income)
    expenses = _d(summary.consumption_expenditure) + _d(summary.interest_expenditure)
    savings = income - expenses
    rate = (savings / income * Decimal("100")) if income > 0 else Decimal("0")
    return {
        "monthly_income": float(_q2(income)),
        "monthly_expenses": float(_q2(expenses)),
        "monthly_savings": float(_q2(savings)),
        "savings_rate_pct": float(_q2(rate)),
        "period_income": float(_q2(income)),
        "period_expenses": float(_q2(expenses)),
        "period_savings": float(_q2(savings)),
        "transaction_count": int(summary.transaction_count),
        "monthly_flow_basis": basis,
    }


def capture_financial_position(
    session: Session,
    user_id: UUID,
    *,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Capture the user's financial position before an action.

    Monthly flow metrics use a deterministic trailing 30-day transaction window ending
    on ``as_of`` so partial calendar months do not distort comparisons.
    """
    as_of = as_of or date.today()
    finance = FinanceService(session, FinanceRepository(session))
    start = as_of - timedelta(days=29)
    summary = finance.get_transactions_summary(user_id, date_from=start, date_to=as_of)
    position = _summary_position(summary, "trailing_30_days")
    position.update(_twin_position(session, user_id))
    position["as_of"] = as_of.isoformat()
    position["captured_at"] = datetime.now(UTC).isoformat()
    position["source"] = "recorded_transactions_and_digital_twin"
    return _json_safe(position)


def _estimate_baseline_before(
    session: Session,
    user_id: UUID,
    period_start: date,
) -> dict[str, Any]:
    """Fallback baseline for legacy plans without a stored pre-action position."""
    finance = FinanceService(session, FinanceRepository(session))
    end = period_start - timedelta(days=1)
    start = end - timedelta(days=29)
    summary = finance.get_transactions_summary(user_id, date_from=start, date_to=end)
    position = _summary_position(summary, "trailing_30_days_before_period")
    position["as_of"] = end.isoformat()
    position["captured_at"] = None
    position["estimated"] = True
    position["source"] = "estimated_from_pre_period_transactions"
    position["note"] = (
        "No pre-action baseline was stored with this plan; the 30 days preceding the "
        "verification period are used as a deterministic fallback baseline."
    )
    return _json_safe(position)


def _clamp_pct(value: Decimal) -> Decimal:
    if value < 0:
        return Decimal("0.00")
    if value > 100:
        return Decimal("100.00")
    return _q2(value)


def evaluate_action_outcome(
    *,
    expected_outcome: dict[str, Any],
    actual_metrics: dict[str, Any],
    task_completed: int,
    task_total: int,
    baseline_position: dict[str, Any],
    transaction_count: int,
) -> dict[str, Any]:
    """Deterministic expected-vs-actual evaluation (no LLM, no causal claims)."""
    metrics: list[MetricComparison] = []
    failure_reasons: list[str] = []

    exp_savings_raw = expected_outcome.get("monthly_savings")
    exp_savings = _d(exp_savings_raw) if exp_savings_raw is not None else None
    exp_expenses_raw = expected_outcome.get("monthly_expenses")
    exp_expenses = _d(exp_expenses_raw) if exp_expenses_raw is not None else None
    exp_invest_raw = expected_outcome.get("monthly_investments")
    exp_invest = _d(exp_invest_raw) if exp_invest_raw is not None else None
    exp_debt_raw = expected_outcome.get("monthly_debt_principal")
    exp_debt = _d(exp_debt_raw) if exp_debt_raw is not None else None

    actual_savings = _d(actual_metrics.get("monthly_savings"))
    actual_expenses = _d(actual_metrics.get("monthly_expenses"))
    actual_invest = _d(actual_metrics.get("monthly_investments"))
    actual_debt = _d(actual_metrics.get("monthly_debt_principal"))

    if exp_savings is not None:
        diff = round_money(actual_savings - exp_savings)
        achieved = actual_savings >= exp_savings
        if exp_savings > 0:
            pct = _clamp_pct(actual_savings / exp_savings * Decimal("100"))
        else:
            pct = Decimal("100.00") if achieved else Decimal("0.00")
        note = (
            f"Target ₹{exp_savings:,.0f}/month. Actual ₹{actual_savings:,.0f}/month. "
            + ("Met." if achieved else f"Shortfall ₹{abs(diff):,.0f}.")
        )
        metrics.append(
            MetricComparison(
                metric="Monthly Savings",
                expected=_q2(exp_savings),
                actual=round_money(actual_savings),
                difference=diff,
                achieved=achieved,
                note=note,
                achievement_pct=pct,
                direction="at_least",
            )
        )

    if exp_expenses is not None:
        diff = round_money(actual_expenses - exp_expenses)
        achieved = actual_expenses <= exp_expenses
        if exp_expenses > 0:
            if achieved:
                pct = Decimal("100.00")
            else:
                pct = _clamp_pct(exp_expenses / actual_expenses * Decimal("100"))
        else:
            pct = Decimal("100.00") if actual_expenses <= 0 else Decimal("0.00")
        note = (
            f"Target ≤ ₹{exp_expenses:,.0f}/month. Actual ₹{actual_expenses:,.0f}/month. "
            + ("Within target." if achieved else f"Exceeded by ₹{abs(diff):,.0f}.")
        )
        metrics.append(
            MetricComparison(
                metric="Monthly Expenses",
                expected=_q2(exp_expenses),
                actual=round_money(actual_expenses),
                difference=diff,
                achieved=achieved,
                note=note,
                achievement_pct=pct,
                direction="at_most",
            )
        )

    if exp_invest is not None:
        diff = round_money(actual_invest - exp_invest)
        achieved = actual_invest >= exp_invest
        pct = (
            _clamp_pct(actual_invest / exp_invest * Decimal("100"))
            if exp_invest > 0
            else (Decimal("100.00") if achieved else Decimal("0.00"))
        )
        metrics.append(
            MetricComparison(
                metric="Monthly Investments",
                expected=_q2(exp_invest),
                actual=round_money(actual_invest),
                difference=diff,
                achieved=achieved,
                note=(
                    f"Target ₹{exp_invest:,.0f}/month. Actual ₹{actual_invest:,.0f}/month. "
                    + ("Met." if achieved else f"Shortfall ₹{abs(diff):,.0f}.")
                ),
                achievement_pct=pct,
                direction="at_least",
            )
        )

    if exp_debt is not None:
        diff = round_money(actual_debt - exp_debt)
        achieved = actual_debt >= exp_debt
        pct = (
            _clamp_pct(actual_debt / exp_debt * Decimal("100"))
            if exp_debt > 0
            else (Decimal("100.00") if achieved else Decimal("0.00"))
        )
        metrics.append(
            MetricComparison(
                metric="Monthly Debt Principal",
                expected=_q2(exp_debt),
                actual=round_money(actual_debt),
                difference=diff,
                achieved=achieved,
                note=(
                    f"Target ₹{exp_debt:,.0f}/month. Actual ₹{actual_debt:,.0f}/month. "
                    + ("Met." if achieved else f"Shortfall ₹{abs(diff):,.0f}.")
                ),
                achievement_pct=pct,
                direction="at_least",
            )
        )

    task_pct: Decimal | None = None
    if task_total > 0:
        task_pct = _q2(Decimal(task_completed) / Decimal(task_total) * Decimal("100"))
        achieved_task = task_completed >= task_total
        metrics.append(
            MetricComparison(
                metric="Task Completion",
                expected=Decimal("100.00"),
                actual=task_pct,
                difference=_q2(task_pct - Decimal("100.00")),
                achieved=achieved_task,
                note=f"{task_completed}/{task_total} tasks completed ({task_pct}%).",
                achievement_pct=_clamp_pct(task_pct),
                direction="at_least",
            )
        )

    financial_metrics = [m for m in metrics if m.metric != "Task Completion"]
    insufficient_transactions = bool(financial_metrics) and transaction_count <= 0

    if not metrics:
        overall = "insufficient_data"
        achievement_score = Decimal("0.00")
        failure_reasons.append(
            "The plan has no measurable expected outcomes or tasks to verify."
        )
    elif insufficient_transactions:
        overall = "insufficient_data"
        achievement_score = Decimal("0.00")
        failure_reasons.append(
            "No transactions were recorded during the verification period, so financial "
            "outcomes could not be verified from actual records."
        )
    else:
        avg = sum(
            (m.achievement_pct or Decimal("0")) for m in metrics
        ) / Decimal(len(metrics))
        achievement_score = _q2(avg)
        achieved_count = sum(1 for m in metrics if m.achieved)
        if achieved_count == len(metrics):
            overall = "achieved"
        elif achieved_count > 0 or achievement_score >= Decimal("50"):
            overall = "partially_achieved"
        else:
            overall = "not_achieved"

    # Deterministic failure reasons (for unsuccessful / partial actions).
    if overall in ("partially_achieved", "not_achieved"):
        for m in metrics:
            if m.achieved or m.expected is None or m.actual is None:
                continue
            if m.metric == "Monthly Savings":
                failure_reasons.append(
                    f"Monthly savings were ₹{abs(_d(m.difference)):,.0f} below the "
                    f"₹{_d(m.expected):,.0f} monthly target."
                )
            elif m.metric == "Monthly Expenses":
                failure_reasons.append(
                    f"Monthly expenses exceeded the target by ₹{abs(_d(m.difference)):,.0f}."
                )
            elif m.metric == "Monthly Investments":
                failure_reasons.append(
                    f"Monthly investments were ₹{abs(_d(m.difference)):,.0f} below the "
                    f"₹{_d(m.expected):,.0f} monthly target."
                )
            elif m.metric == "Monthly Debt Principal":
                failure_reasons.append(
                    f"Debt principal repayments were ₹{abs(_d(m.difference)):,.0f} below the "
                    f"₹{_d(m.expected):,.0f} monthly target."
                )
            elif m.metric == "Task Completion":
                failure_reasons.append(
                    f"{max(0, task_total - task_completed)} of {task_total} tasks were not "
                    f"completed ({m.actual}% completion)."
                )

        baseline_savings_raw = baseline_position.get("monthly_savings")
        if baseline_savings_raw is not None:
            baseline_savings = _d(baseline_savings_raw)
            if actual_metrics.get("monthly_savings") is not None and actual_savings < (
                baseline_savings - Decimal("1")
            ):
                failure_reasons.append(
                    "Observed monthly savings did not improve compared with the pre-action "
                    f"baseline (₹{baseline_savings:,.0f} → ₹{actual_savings:,.0f})."
                )
        baseline_income_raw = baseline_position.get("monthly_income")
        if baseline_income_raw is not None and actual_metrics.get("monthly_income") is not None:
            baseline_income = _d(baseline_income_raw)
            actual_income = _d(actual_metrics.get("monthly_income"))
            if baseline_income > 0 and actual_income < baseline_income * Decimal("0.95"):
                failure_reasons.append(
                    "Observed monthly income was lower than the pre-action baseline, which "
                    "may have limited progress."
                )
        baseline_expenses_raw = baseline_position.get("monthly_expenses")
        if (
            baseline_expenses_raw is not None
            and actual_metrics.get("monthly_expenses") is not None
        ):
            baseline_expenses = _d(baseline_expenses_raw)
            if baseline_expenses > 0 and actual_expenses > baseline_expenses * Decimal("1.05"):
                failure_reasons.append(
                    "Observed monthly expenses were higher than the pre-action baseline."
                )

    # De-duplicate reasons while preserving order.
    seen: set[str] = set()
    unique_reasons: list[str] = []
    for reason in failure_reasons:
        if reason not in seen:
            seen.add(reason)
            unique_reasons.append(reason)

    baseline_savings_val = baseline_position.get("monthly_savings")
    financial_improvement: Decimal | None = None
    if baseline_savings_val is not None:
        financial_improvement = round_money(actual_savings - _d(baseline_savings_val))

    return {
        "metrics": metrics,
        "overall_status": overall,
        "achievement_score": achievement_score,
        "failure_reasons": unique_reasons,
        "financial_improvement": financial_improvement,
    }


# ---------------------------------------------------------------------------
# Stage 12 — Action plan service
# ---------------------------------------------------------------------------


class ActionPlanService:
    """Stage 12 — Action plan CRUD with approval workflow, tasks and history."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def _get_plan(self, user_id: UUID, plan_id: UUID) -> ActionPlan:
        plan = self._session.scalar(
            select(ActionPlan).where(ActionPlan.id == plan_id, ActionPlan.user_id == user_id)
        )
        if plan is None:
            raise ResourceNotFoundError("Action plan not found.")
        return plan

    def _try_find_recommendation(
        self, user_id: UUID, recommendation_id: str
    ) -> RecommendationResponse | None:
        try:
            response = OptimisationService(self._session).get_recommendations(user_id)
        except Exception:
            return None
        for rec in response.recommendations:
            if rec.id == recommendation_id:
                return rec
        return None

    def _record_history(
        self,
        *,
        user_id: UUID,
        plan: ActionPlan,
        event_type: str,
        summary: str,
        changes: dict[str, Any] | None = None,
    ) -> None:
        self._session.add(
            ActionHistory(
                user_id=user_id,
                action_plan_id=plan.id,
                event_type=event_type,
                summary=summary,
                changes=_json_safe(changes or {}),
                created_at=datetime.now(UTC),
            )
        )

    def _plan_to_response(self, plan: ActionPlan) -> ActionPlanResponse:
        tasks = list(
            self._session.scalars(
                select(ActionTask)
                .where(ActionTask.action_plan_id == plan.id)
                .order_by(ActionTask.due_date.asc(), ActionTask.id.asc())
            )
        )
        today = date.today()
        task_responses: list[ActionTaskItemResponse] = []
        for task in tasks:
            item = ActionTaskItemResponse.model_validate(task)
            item.is_overdue = bool(
                task.due_date
                and task.due_date < today
                and task.completion_status not in ("completed", "skipped")
            )
            task_responses.append(item)

        resp = ActionPlanResponse.model_validate(plan)
        resp.tasks = task_responses
        total = len(tasks)
        completed = sum(1 for t in tasks if t.completion_status == "completed")
        resp.task_total = total
        resp.task_completed = completed
        resp.task_progress_pct = (
            _q2(Decimal(completed) / Decimal(total) * Decimal("100"))
            if total
            else Decimal("0.00")
        )
        if plan.target_date is not None:
            resp.days_remaining = (plan.target_date - today).days
            resp.is_overdue = bool(
                plan.target_date < today
                and plan.execution_status not in ("completed", "cancelled")
                and plan.approval_status not in ("rejected", "cancelled")
            )
        verification_count = (
            self._session.scalar(
                select(func.count())
                .select_from(OutcomeVerification)
                .where(OutcomeVerification.action_plan_id == plan.id)
            )
            or 0
        )
        latest = self._session.scalar(
            select(OutcomeVerification)
            .where(OutcomeVerification.action_plan_id == plan.id)
            .order_by(OutcomeVerification.verified_at.desc(), OutcomeVerification.id.desc())
            .limit(1)
        )
        resp.verification_count = int(verification_count)
        resp.latest_verification_status = latest.overall_status if latest else None
        return resp

    def _persist_plan(
        self,
        user_id: UUID,
        *,
        title: str | None,
        objective: str,
        recommendation_id: str | None,
        recommendation_category: str | None,
        expected_outcome: dict[str, Any],
        target_amount: Decimal | None,
        monthly_contribution: Decimal | None,
        duration_months: int | None,
        target_date: date | None,
        decision_notes: str | None,
        tasks: list[ActionTaskCreate],
    ) -> ActionPlanResponse:
        today = date.today()
        if target_date is None and duration_months:
            target_date = _add_months(today, duration_months)
        if duration_months is None and target_date is not None:
            duration_months = _derive_duration_months(target_date, today)

        baseline = capture_financial_position(self._session, user_id)
        now = datetime.now(UTC)
        plan = ActionPlan(
            user_id=user_id,
            strategy_id=None,
            recommendation_id=recommendation_id,
            recommendation_category=recommendation_category,
            title=(title or objective)[:255],
            objective=objective.strip(),
            expected_outcome=_json_safe(expected_outcome or {}),
            target_amount=round_money(target_amount) if target_amount is not None else None,
            monthly_contribution=(
                round_money(monthly_contribution)
                if monthly_contribution is not None
                else None
            ),
            duration_months=duration_months,
            decision_notes=decision_notes,
            baseline_position=baseline,
            baseline_captured_at=now,
            approval_status="pending_approval",
            execution_status="proposed",
            target_date=target_date,
        )
        self._session.add(plan)
        self._session.flush()

        task_descriptions: list[str] = []
        for task_payload in tasks:
            task = ActionTask(
                action_plan_id=plan.id,
                task_description=task_payload.task_description.strip(),
                target_amount=(
                    round_money(task_payload.target_amount)
                    if task_payload.target_amount is not None
                    else None
                ),
                due_date=task_payload.due_date,
                completion_status="pending",
                verification_status="unverified",
            )
            self._session.add(task)
            task_descriptions.append(task.task_description)
        self._session.flush()

        self._record_history(
            user_id=user_id,
            plan=plan,
            event_type="created",
            summary=f"Action plan created: {plan.objective}",
            changes={
                "recommendation_id": recommendation_id,
                "title": plan.title,
                "objective": plan.objective,
                "expected_outcome": plan.expected_outcome,
                "target_amount": plan.target_amount,
                "monthly_contribution": plan.monthly_contribution,
                "duration_months": plan.duration_months,
                "target_date": plan.target_date,
                "tasks_created": len(task_descriptions),
                "baseline_captured_at": plan.baseline_captured_at,
            },
        )
        self._session.flush()
        return self._plan_to_response(plan)

    def list_plans(
        self,
        user_id: UUID,
        params: PaginationParams,
        *,
        approval_status: str | None = None,
        execution_status: str | None = None,
        category: str | None = None,
    ) -> PaginatedResponse[ActionPlanResponse]:
        base = select(ActionPlan).where(ActionPlan.user_id == user_id)
        if approval_status:
            base = base.where(ActionPlan.approval_status == approval_status)
        if execution_status:
            base = base.where(ActionPlan.execution_status == execution_status)
        if category:
            base = base.where(ActionPlan.recommendation_category == category)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ActionPlan.created_at.desc(), ActionPlan.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[self._plan_to_response(row) for row in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_plan(self, user_id: UUID, payload: ActionPlanCreate) -> ActionPlanResponse:
        rec: RecommendationResponse | None = None
        if payload.recommendation_id:
            rec = self._try_find_recommendation(user_id, payload.recommendation_id)

        category = payload.recommendation_category or (rec.category if rec else None)
        title = payload.title or (rec.title if rec else None)
        objective = (
            payload.objective
            or (rec.title if rec else None)
            or title
            or "Financial action plan"
        )
        expected = dict(rec.plan_expected_outcome if rec else {})
        expected.update(payload.expected_outcome or {})
        target_amount = (
            payload.target_amount
            if payload.target_amount is not None
            else (rec.suggested_target_amount if rec else None)
        )
        monthly_contribution = (
            payload.monthly_contribution
            if payload.monthly_contribution is not None
            else (rec.suggested_monthly_contribution if rec else None)
        )
        duration_months = (
            payload.duration_months
            if payload.duration_months is not None
            else (rec.suggested_duration_months if rec else None)
        )
        tasks = list(payload.tasks)
        if not tasks and rec is not None and rec.suggested_action:
            tasks = [ActionTaskCreate(task_description=rec.suggested_action[:500])]

        return self._persist_plan(
            user_id,
            title=title,
            objective=objective,
            recommendation_id=payload.recommendation_id,
            recommendation_category=category,
            expected_outcome=expected,
            target_amount=target_amount,
            monthly_contribution=monthly_contribution,
            duration_months=duration_months,
            target_date=payload.target_date,
            decision_notes=payload.decision_notes,
            tasks=tasks,
        )

    def create_from_recommendation(
        self, user_id: UUID, payload: ActionPlanFromRecommendationRequest
    ) -> ActionPlanResponse:
        rec = self._try_find_recommendation(user_id, payload.recommendation_id)
        if rec is None:
            raise ResourceNotFoundError(
                "Recommendation not found or no longer applies. Refresh recommendations and try again."
            )
        expected = dict(rec.plan_expected_outcome)
        if payload.expected_outcome:
            expected.update(payload.expected_outcome)
        tasks = (
            list(payload.tasks)
            if payload.tasks is not None
            else [ActionTaskCreate(task_description=rec.suggested_action[:500])]
        )
        return self._persist_plan(
            user_id,
            title=payload.title or rec.title,
            objective=payload.objective or rec.title,
            recommendation_id=rec.id,
            recommendation_category=rec.category,
            expected_outcome=expected,
            target_amount=(
                payload.target_amount
                if payload.target_amount is not None
                else rec.suggested_target_amount
            ),
            monthly_contribution=(
                payload.monthly_contribution
                if payload.monthly_contribution is not None
                else rec.suggested_monthly_contribution
            ),
            duration_months=(
                payload.duration_months
                if payload.duration_months is not None
                else rec.suggested_duration_months
            ),
            target_date=payload.target_date,
            decision_notes=payload.decision_notes,
            tasks=tasks,
        )

    def get_plan(self, user_id: UUID, plan_id: UUID) -> ActionPlanResponse:
        return self._plan_to_response(self._get_plan(user_id, plan_id))

    def update_plan(
        self, user_id: UUID, plan_id: UUID, payload: ActionPlanUpdate
    ) -> ActionPlanResponse:
        plan = self._get_plan(user_id, plan_id)
        data = payload.model_dump(exclude_unset=True)
        now = datetime.now(UTC)

        editable_fields = {
            "title",
            "objective",
            "expected_outcome",
            "target_amount",
            "monthly_contribution",
            "duration_months",
            "target_date",
            "decision_notes",
        }
        editable_changes = {k: v for k, v in data.items() if k in editable_fields}
        if editable_changes and (
            plan.execution_status in ("completed", "cancelled")
            or plan.approval_status in ("rejected", "cancelled")
        ):
            raise InvalidRequestError(
                "Rejected, completed, or cancelled action plans cannot be edited."
            )

        old_approval = plan.approval_status
        old_execution = plan.execution_status
        new_approval = data.get("approval_status")
        new_execution = data.get("execution_status")

        if new_approval is not None and new_approval != old_approval:
            allowed = {
                "pending_approval": ["approved", "rejected", "cancelled"],
                "approved": ["cancelled"],
                "rejected": [],
                "cancelled": [],
            }
            if new_approval not in allowed.get(old_approval, []):
                raise InvalidRequestError(
                    f"Cannot transition approval from '{old_approval}' to '{new_approval}'."
                )

        if new_execution is not None and new_execution != old_execution:
            allowed_exec = {
                "proposed": ["in_progress", "completed", "cancelled"],
                "in_progress": ["completed", "failed", "cancelled"],
                "completed": [],
                "failed": [],
                "cancelled": [],
            }
            if new_execution not in allowed_exec.get(old_execution, []):
                raise InvalidRequestError(
                    f"Cannot transition execution from '{old_execution}' to '{new_execution}'."
                )
            if new_execution in ("in_progress", "completed", "failed"):
                effective_approval = new_approval or old_approval
                if effective_approval != "approved":
                    raise InvalidRequestError(
                        "Action plan must be approved before it can be started or completed."
                    )

        # Apply approval transition.
        if new_approval is not None and new_approval != old_approval:
            plan.approval_status = new_approval
            if new_approval == "approved":
                plan.approved_at = now
                if new_execution is None:
                    plan.execution_status = "in_progress"
                # Refresh the pre-action baseline at approval time so any gap between
                # drafting and approving a plan does not skew expected-vs-actual checks.
                plan.baseline_position = capture_financial_position(self._session, user_id)
                plan.baseline_captured_at = now
            elif new_approval == "rejected":
                plan.rejected_at = now
            elif new_approval == "cancelled":
                if new_execution is None and plan.execution_status not in (
                    "completed",
                    "failed",
                ):
                    plan.execution_status = "cancelled"

        # Apply execution transition.
        if new_execution is not None and new_execution != old_execution:
            plan.execution_status = new_execution
            if new_execution == "completed":
                plan.completed_at = now

        # Apply editable fields and capture changes.
        field_changes: dict[str, Any] = {}
        explicit_expected = "expected_outcome" in editable_changes
        old_target_date = plan.target_date
        old_duration = plan.duration_months
        for key, value in editable_changes.items():
            if value is None and key in ("title", "objective"):
                continue
            new_val = _json_safe(value) if key == "expected_outcome" else value
            if value is None and key == "expected_outcome":
                new_val = {}
            if key in ("title", "objective") and isinstance(new_val, str):
                new_val = new_val.strip()
            old_val = getattr(plan, key)
            if old_val != new_val:
                setattr(plan, key, new_val)
                field_changes[key] = {"from": old_val, "to": new_val}

        # Keep deadline columns consistent when either duration or date is edited.
        # Compare actual changes rather than raw payload presence so clients that
        # resend the unchanged companion field still get a consistent deadline.
        if (
            "duration_months" in field_changes
            and "target_date" not in field_changes
            and plan.duration_months
        ):
            new_target_date = _add_months(date.today(), plan.duration_months)
            if new_target_date != plan.target_date:
                plan.target_date = new_target_date
                field_changes["target_date"] = {"from": old_target_date, "to": new_target_date}
        if (
            "target_date" in field_changes
            and "duration_months" not in field_changes
            and plan.target_date is not None
        ):
            derived_duration = _derive_duration_months(plan.target_date, date.today())
            if derived_duration != old_duration:
                plan.duration_months = derived_duration
                field_changes["duration_months"] = {
                    "from": old_duration,
                    "to": derived_duration,
                }

        # Keep expected_outcome's primary monthly/target key in sync with plan columns
        # when the user edits proposed plan amounts without overriding expected_outcome.
        if not explicit_expected:
            expected = dict(plan.expected_outcome or {})
            changed_expected = False
            if "monthly_contribution" in field_changes and plan.monthly_contribution is not None:
                present_monthly = [k for k in EXPECTED_MONTHLY_KEYS if k in expected]
                if len(present_monthly) == 1:
                    expected[present_monthly[0]] = float(plan.monthly_contribution)
                    changed_expected = True
            if "target_amount" in field_changes and "target_amount" in expected:
                if plan.target_amount is not None:
                    expected["target_amount"] = float(plan.target_amount)
                    changed_expected = True
            if changed_expected:
                plan.expected_outcome = expected

        # History entries.
        if new_approval is not None and new_approval != old_approval:
            decision_summary = f"Plan {new_approval.replace('_', ' ')} by user."
            if plan.decision_notes:
                decision_summary += f" Decision notes: {plan.decision_notes}"
            self._record_history(
                user_id=user_id,
                plan=plan,
                event_type=new_approval,
                summary=decision_summary,
                changes={
                    "approval_status": {"from": old_approval, "to": new_approval},
                    "execution_status": {
                        "from": old_execution,
                        "to": plan.execution_status,
                    },
                    "decision_notes": plan.decision_notes,
                    "baseline_captured_at": plan.baseline_captured_at,
                },
            )
        if new_execution is not None and new_execution != old_execution:
            self._record_history(
                user_id=user_id,
                plan=plan,
                event_type="execution_status_changed",
                summary=(
                    f"Execution status changed from {old_execution} to "
                    f"{plan.execution_status}."
                ),
                changes={
                    "execution_status": {
                        "from": old_execution,
                        "to": plan.execution_status,
                    }
                },
            )
        if field_changes:
            changed_keys = ", ".join(sorted(field_changes.keys()))
            self._record_history(
                user_id=user_id,
                plan=plan,
                event_type="plan_updated",
                summary=f"Plan updated: {changed_keys}.",
                changes=field_changes,
            )
        if new_approval is None and "decision_notes" in field_changes:
            self._record_history(
                user_id=user_id,
                plan=plan,
                event_type="decision_recorded",
                summary="Decision notes updated.",
                changes={"decision_notes": field_changes["decision_notes"]},
            )

        self._session.flush()
        return self._plan_to_response(plan)

    def delete_plan(self, user_id: UUID, plan_id: UUID) -> None:
        plan = self._get_plan(user_id, plan_id)
        if plan.approval_status == "approved" and plan.execution_status == "in_progress":
            raise InvalidRequestError("Cannot delete an in-progress approved plan. Cancel it first.")
        self._session.delete(plan)
        self._session.flush()

    def add_task(
        self, user_id: UUID, plan_id: UUID, payload: ActionTaskCreate
    ) -> ActionPlanResponse:
        plan = self._get_plan(user_id, plan_id)
        if plan.execution_status in ("completed", "cancelled") or plan.approval_status in (
            "rejected",
            "cancelled",
        ):
            raise InvalidRequestError(
                "Cannot add tasks to a rejected, completed, or cancelled plan."
            )
        task = ActionTask(
            action_plan_id=plan.id,
            task_description=payload.task_description.strip(),
            target_amount=(
                round_money(payload.target_amount)
                if payload.target_amount is not None
                else None
            ),
            due_date=payload.due_date,
            completion_status="pending",
            verification_status="unverified",
        )
        self._session.add(task)
        self._session.flush()
        self._record_history(
            user_id=user_id,
            plan=plan,
            event_type="task_added",
            summary=f"Task added: {task.task_description}",
            changes={
                "task_id": str(task.id),
                "task_description": task.task_description,
                "target_amount": task.target_amount,
                "due_date": task.due_date,
            },
        )
        self._session.flush()
        return self._plan_to_response(plan)

    def update_task(
        self,
        user_id: UUID,
        plan_id: UUID,
        task_id: UUID,
        payload: ActionTaskUpdate,
    ) -> ActionPlanResponse:
        plan = self._get_plan(user_id, plan_id)
        if plan.execution_status in ("completed", "cancelled") or plan.approval_status in (
            "rejected",
            "cancelled",
        ):
            raise InvalidRequestError(
                "Cannot update tasks on a rejected, completed, or cancelled plan."
            )
        task = self._session.scalar(
            select(ActionTask).where(
                ActionTask.id == task_id, ActionTask.action_plan_id == plan_id
            )
        )
        if task is None:
            raise ResourceNotFoundError("Task not found.")
        data = payload.model_dump(exclude_unset=True)
        old_status = task.completion_status
        changes: dict[str, Any] = {}
        for key, value in data.items():
            old_val = getattr(task, key)
            if key == "task_description" and isinstance(value, str):
                value = value.strip()
            if key == "target_amount" and value is not None:
                value = round_money(value)
            if old_val != value:
                setattr(task, key, value)
                changes[key] = {"from": old_val, "to": value}
        if "completion_status" in data and data["completion_status"] != old_status:
            if task.completion_status == "completed":
                task.completed_at = datetime.now(UTC)
            else:
                task.completed_at = None
                task.verification_status = "unverified"
                task.verified_at = None
            if (
                plan.approval_status == "approved"
                and plan.execution_status == "proposed"
                and task.completion_status in ("in_progress", "completed")
            ):
                plan.execution_status = "in_progress"
        self._session.flush()
        if changes:
            self._record_history(
                user_id=user_id,
                plan=plan,
                event_type="task_updated",
                summary=(
                    f"Task '{task.task_description}' updated: {', '.join(sorted(changes))}."
                ),
                changes={"task_id": str(task.id), **changes},
            )
            self._session.flush()
        return self._plan_to_response(plan)

    def delete_task(
        self, user_id: UUID, plan_id: UUID, task_id: UUID
    ) -> ActionPlanResponse:
        plan = self._get_plan(user_id, plan_id)
        if plan.execution_status in ("completed", "cancelled") or plan.approval_status in (
            "rejected",
            "cancelled",
        ):
            raise InvalidRequestError(
                "Cannot remove tasks from a rejected, completed, or cancelled plan."
            )
        task = self._session.scalar(
            select(ActionTask).where(
                ActionTask.id == task_id, ActionTask.action_plan_id == plan_id
            )
        )
        if task is None:
            raise ResourceNotFoundError("Task not found.")
        description = task.task_description
        self._session.delete(task)
        self._session.flush()
        self._record_history(
            user_id=user_id,
            plan=plan,
            event_type="task_deleted",
            summary=f"Task deleted: {description}",
            changes={"task_id": str(task_id), "task_description": description},
        )
        self._session.flush()
        return self._plan_to_response(plan)

    def list_history(
        self, user_id: UUID, plan_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ActionHistoryResponse]:
        self._get_plan(user_id, plan_id)
        base = select(ActionHistory).where(
            ActionHistory.user_id == user_id,
            ActionHistory.action_plan_id == plan_id,
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ActionHistory.created_at.desc(), ActionHistory.id.desc())
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[ActionHistoryResponse.model_validate(row) for row in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )


# ---------------------------------------------------------------------------
# Stage 13 — Outcome verification service
# ---------------------------------------------------------------------------


class OutcomeVerificationService:
    """Stage 13 — Compare expected outcomes against actual financial changes."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._intelligence = IntelligenceService(session)

    def _get_plan(self, user_id: UUID, plan_id: UUID) -> ActionPlan:
        plan = self._session.scalar(
            select(ActionPlan).where(ActionPlan.id == plan_id, ActionPlan.user_id == user_id)
        )
        if plan is None:
            raise ResourceNotFoundError("Action plan not found.")
        return plan

    def _update_effectiveness(
        self,
        user_id: UUID,
        plan: ActionPlan,
        *,
        overall_status: str,
        achievement_score: Decimal,
        now: datetime,
    ) -> None:
        if plan.recommendation_id:
            key = plan.recommendation_id
        elif plan.recommendation_category:
            key = f"category:{plan.recommendation_category}"
        else:
            key = f"plan:{plan.id}"

        row = self._session.scalar(
            select(RecommendationEffectiveness).where(
                RecommendationEffectiveness.user_id == user_id,
                RecommendationEffectiveness.recommendation_key == key,
            )
        )
        if row is None:
            row = RecommendationEffectiveness(
                user_id=user_id,
                recommendation_key=key,
                category=plan.recommendation_category,
                attempts=0,
                achieved_count=0,
                partially_achieved_count=0,
                not_achieved_count=0,
                insufficient_count=0,
                average_achievement_pct=Decimal("0.00"),
            )
            self._session.add(row)
            self._session.flush()

        if plan.recommendation_category and not row.category:
            row.category = plan.recommendation_category

        if overall_status == "insufficient_data":
            row.insufficient_count = (row.insufficient_count or 0) + 1
        else:
            old_attempts = row.attempts or 0
            old_avg = Decimal(str(row.average_achievement_pct or 0))
            new_attempts = old_attempts + 1
            row.attempts = new_attempts
            row.average_achievement_pct = _q2(
                (old_avg * Decimal(old_attempts) + achievement_score)
                / Decimal(new_attempts)
            )
            if overall_status == "achieved":
                row.achieved_count = (row.achieved_count or 0) + 1
            elif overall_status == "partially_achieved":
                row.partially_achieved_count = (row.partially_achieved_count or 0) + 1
            elif overall_status == "not_achieved":
                row.not_achieved_count = (row.not_achieved_count or 0) + 1
        row.last_status = overall_status
        row.last_verified_at = now

    def verify_outcome(
        self,
        user_id: UUID,
        action_plan_id: UUID,
        period_start: date,
        period_end: date,
        notes: str | None = None,
    ) -> OutcomeVerificationResponse:
        plan = self._get_plan(user_id, action_plan_id)
        month_factor = _parse_period_dates(period_start, period_end)

        finance_svc = FinanceService(self._session, FinanceRepository(self._session))
        summary = finance_svc.get_transactions_summary(
            user_id, date_from=period_start, date_to=period_end
        )
        total_income = _d(summary.received_income)
        total_expenses = _d(summary.consumption_expenditure) + _d(summary.interest_expenditure)
        total_savings = total_income - total_expenses
        monthly_income = round_money(total_income / month_factor)
        monthly_expenses = round_money(total_expenses / month_factor)
        monthly_savings = round_money(total_savings / month_factor)
        monthly_investments = round_money(
            _d(summary.investment_contributions) / month_factor
        )
        monthly_debt_principal = round_money(
            _d(summary.debt_principal_repayments) / month_factor
        )

        tasks = list(
            self._session.scalars(
                select(ActionTask).where(ActionTask.action_plan_id == plan.id)
            )
        )
        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.completion_status == "completed")
        task_completion_pct = (
            _q2(Decimal(completed_tasks) / Decimal(total_tasks) * Decimal("100"))
            if total_tasks
            else None
        )

        baseline = dict(plan.baseline_position or {})
        if not baseline:
            baseline = _estimate_baseline_before(self._session, user_id, period_start)

        expected = dict(plan.expected_outcome or {})
        if not any(key in expected for key in EXPECTED_MONTHLY_KEYS):
            if plan.monthly_contribution is not None and plan.monthly_contribution > 0:
                if plan.recommendation_category == "debt":
                    expected["monthly_debt_principal"] = float(plan.monthly_contribution)
                else:
                    expected["monthly_savings"] = float(plan.monthly_contribution)

        actual_metrics = {
            "monthly_income": monthly_income,
            "monthly_expenses": monthly_expenses,
            "monthly_savings": monthly_savings,
            "monthly_investments": monthly_investments,
            "monthly_debt_principal": monthly_debt_principal,
        }
        evaluation = evaluate_action_outcome(
            expected_outcome=expected,
            actual_metrics=actual_metrics,
            task_completed=completed_tasks,
            task_total=total_tasks,
            baseline_position=baseline,
            transaction_count=int(summary.transaction_count),
        )
        overall_status = evaluation["overall_status"]
        achievement_score = evaluation["achievement_score"]
        metrics: list[MetricComparison] = evaluation["metrics"]
        now = datetime.now(UTC)

        latest_position = _twin_position(self._session, user_id)
        actual_position = {
            "as_of": period_end.isoformat(),
            "monthly_income": float(monthly_income),
            "monthly_expenses": float(monthly_expenses),
            "monthly_savings": float(monthly_savings),
            "monthly_investments": float(monthly_investments),
            "monthly_debt_principal": float(monthly_debt_principal),
            "total_income": float(round_money(total_income)),
            "total_expenses": float(round_money(total_expenses)),
            "total_savings": float(round_money(total_savings)),
            "investment_contributions": float(round_money(_d(summary.investment_contributions))),
            "debt_principal_repayments": float(
                round_money(_d(summary.debt_principal_repayments))
            ),
            "net_cash_movement": float(round_money(_d(summary.net_cash_movement))),
            "transaction_count": int(summary.transaction_count),
            "months_in_period": float(month_factor),
            "task_completed": completed_tasks,
            "task_total": total_tasks,
            "task_completion_pct": (
                float(task_completion_pct) if task_completion_pct is not None else None
            ),
            "latest_position": latest_position,
        }

        verification = OutcomeVerification(
            user_id=user_id,
            action_plan_id=plan.id,
            recommendation_id=plan.recommendation_id,
            category=plan.recommendation_category,
            verification_period_start=period_start,
            verification_period_end=period_end,
            overall_status=overall_status,
            achievement_score=achievement_score,
            metrics=[m.model_dump(mode="json") for m in metrics],
            failure_reasons=evaluation["failure_reasons"],
            baseline_position=_json_safe(baseline),
            actual_position=_json_safe(actual_position),
            expected_outcome_snapshot=_json_safe(expected),
            financial_improvement=evaluation["financial_improvement"],
            notes=notes
            or "Deterministic comparison of expected vs actual financial metrics.",
            attribution_note=ATTRIBUTION_NOTE,
            verified_at=now,
        )
        self._session.add(verification)
        # Mark completed tasks as verified against this verification period.
        for task in tasks:
            if task.completion_status == "completed" and task.verification_status == "unverified":
                task.verification_status = "verified"
                task.verified_at = now
        self._update_effectiveness(
            user_id,
            plan,
            overall_status=overall_status,
            achievement_score=achievement_score,
            now=now,
        )
        self._session.flush()
        return self._verification_to_response(verification, plan.objective)

    def _verification_to_response(
        self, row: OutcomeVerification, objective: str
    ) -> OutcomeVerificationResponse:
        metrics = [MetricComparison(**item) for item in (row.metrics or [])]
        return OutcomeVerificationResponse(
            id=row.id,
            action_plan_id=row.action_plan_id,
            recommendation_id=row.recommendation_id,
            category=row.category,
            objective=objective,
            verification_period_start=row.verification_period_start,
            verification_period_end=row.verification_period_end,
            overall_status=row.overall_status,
            achievement_score=_d(row.achievement_score),
            metrics=metrics,
            failure_reasons=list(row.failure_reasons or []),
            baseline_position=dict(row.baseline_position or {}),
            actual_position=dict(row.actual_position or {}),
            expected_outcome=dict(row.expected_outcome_snapshot or {}),
            financial_improvement=(
                _d(row.financial_improvement)
                if row.financial_improvement is not None
                else None
            ),
            notes=row.notes or "Deterministic comparison of expected vs actual financial metrics.",
            attribution_note=row.attribution_note or ATTRIBUTION_NOTE,
            verified_at=row.verified_at.isoformat(),
        )

    def list_verifications(
        self,
        user_id: UUID,
        params: PaginationParams,
        *,
        plan_id: UUID | None = None,
        overall_status: str | None = None,
    ) -> PaginatedResponse[OutcomeVerificationResponse]:
        if plan_id is not None:
            self._get_plan(user_id, plan_id)
        base = select(OutcomeVerification).where(OutcomeVerification.user_id == user_id)
        if plan_id is not None:
            base = base.where(OutcomeVerification.action_plan_id == plan_id)
        if overall_status:
            base = base.where(OutcomeVerification.overall_status == overall_status)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(
                    OutcomeVerification.verified_at.desc(), OutcomeVerification.id.desc()
                )
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        plan_ids = {row.action_plan_id for row in rows}
        objectives: dict[UUID, str] = {}
        if plan_ids:
            plans = list(
                self._session.scalars(
                    select(ActionPlan).where(
                        ActionPlan.user_id == user_id, ActionPlan.id.in_(plan_ids)
                    )
                )
            )
            objectives = {p.id: p.objective for p in plans}
        return PaginatedResponse.create(
            items=[
                self._verification_to_response(row, objectives.get(row.action_plan_id, ""))
                for row in rows
            ],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def list_effectiveness(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[RecommendationEffectivenessResponse]:
        base = select(RecommendationEffectiveness).where(
            RecommendationEffectiveness.user_id == user_id
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(
                    RecommendationEffectiveness.updated_at.desc(),
                    RecommendationEffectiveness.id.desc(),
                )
                .offset(params.offset)
                .limit(params.page_size)
            )
        )
        return PaginatedResponse.create(
            items=[RecommendationEffectivenessResponse.model_validate(row) for row in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
