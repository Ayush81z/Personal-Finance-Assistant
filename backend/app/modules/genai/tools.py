"""Approved, user-scoped financial tools exposed to the Groq assistant.

Every tool is bound to the authenticated ``user_id`` and retrieves data only
through existing deterministic backend services. The tool layer never computes
authoritative financial figures inside the LLM. Record-changing actions are not
executed by tools: ``propose_action_plan`` only returns a proposal which the user
must explicitly approve through a separate endpoint.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.pagination import PaginationParams, round_money
from app.modules.finance.models import Transaction, TransactionCategory
from app.modules.finance.repository import FinanceRepository
from app.modules.finance.schemas import TransactionSummaryResponse
from app.modules.finance.service import CONSUMPTION_TYPES, FinanceService
from app.modules.intelligence.models import TaxAssessment
from app.modules.intelligence.service import IntelligenceService
from app.modules.ml.service import ClusteringService, ForecastingService, MlService
from app.modules.optimisation.service import (
    ActionPlanService,
    OptimisationService,
    build_tax_context,
)
from app.modules.tax.rules import SUPPORTED_FINANCIAL_YEARS
from app.modules.users.models import UserPreference

DEFAULT_FINANCIAL_YEAR = "FY2026-27"
FREQUENCY_ANNUAL_MULTIPLIER = {
    "monthly": Decimal("12"),
    "quarterly": Decimal("4"),
    "annual": Decimal("1"),
    "irregular": Decimal("12"),
}
ALLOWED_PLAN_APPROVAL_STATUSES = {"pending_approval", "approved", "rejected", "cancelled"}
ALLOWED_PLAN_EXECUTION_STATUSES = {"proposed", "in_progress", "completed", "failed", "cancelled"}


class DisallowedToolError(Exception):
    """Raised when a model requests a tool outside the approved allowlist."""


def _json_safe(value: Any) -> Any:
    """Convert Decimal/date/UUID/Pydantic values into JSON-serialisable primitives."""
    if value is None or isinstance(value, str | int | bool):
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, Decimal):
        return float(round_money(value))
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "model_dump"):
        return _json_safe(value.model_dump())
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        return [_json_safe(v) for v in value]
    return str(value)


def _to_decimal(value: Any, default: Decimal = Decimal("0")) -> Decimal:
    if value is None:
        return default
    try:
        return Decimal(str(value))
    except Exception:
        return default


def _parse_date(value: Any, field_name: str) -> date:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD).")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO date (YYYY-MM-DD).") from exc


def _resolve_period(arguments: dict[str, Any], today: date) -> tuple[date, date]:
    end_default = today
    start_default = today.replace(day=1)
    start = (
        _parse_date(arguments.get("start_date"), "start_date")
        if arguments.get("start_date")
        else start_default
    )
    end = (
        _parse_date(arguments.get("end_date"), "end_date")
        if arguments.get("end_date")
        else end_default
    )
    if start > end:
        raise ValueError("start_date cannot be after end_date.")
    if (end - start).days > 1096:
        raise ValueError("Date range is too large; use at most three years.")
    return start, end


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_financial_overview",
            "description": (
                "Read the authenticated user's financial overview: net worth, total assets and "
                "liabilities, available/reserved cash, bank account balances, income sources, "
                "assets/investments, liabilities with interest rates and EMIs, goals, recurring "
                "commitments, monthly cashflow summary, asset allocation and health indicators."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cashflow_summary",
            "description": (
                "Read deterministic cashflow totals for a date range: received income, consumption "
                "expenditure, interest, investments, debt principal, savings amount, savings rate, "
                "category breakdown and monthly series."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_transaction_aggregates",
            "description": (
                "Read transaction aggregates for a date range: totals, category breakdown, top "
                "spending descriptions and transaction count. Uses actual recorded transactions "
                "for the authenticated user only."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_goals_progress",
            "description": (
                "Read all financial goals with target amount, funded amount, remaining amount, "
                "completion percentage, target date and deterministic monthly requirement."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_forecast",
            "description": (
                "Read Stage 8 deterministic ML forecasts for expenses, income, savings, cash flow "
                "and net worth, including model metrics and uncertainty bands. Reports insufficient "
                "history honestly rather than inventing values."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "horizon_months": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 12,
                        "description": "Months to forecast (default 3)",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recommendations",
            "description": (
                "Read Stage 11 deterministic financial optimisation recommendations with reasons, "
                "expected impact, priority, supporting figures, risks, suggested action and "
                "calculation trace."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_action_plans",
            "description": (
                "Read the user's action plans with approval/execution status, progress and tasks."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "approval_status": {
                        "type": "string",
                        "enum": sorted(ALLOWED_PLAN_APPROVAL_STATUSES),
                    },
                    "execution_status": {
                        "type": "string",
                        "enum": sorted(ALLOWED_PLAN_EXECUTION_STATUSES),
                    },
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_tax_estimate",
            "description": (
                "Read deterministic Stage 10 Indian income-tax estimates derived from the user's "
                "recorded income sources/assessments, comparing old vs new regimes. Optional "
                "overrides support what-if questions; all results are labelled estimates."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "financial_year": {"type": "string", "description": "e.g. FY2026-27"},
                    "gross_salary_income": {"type": "number", "minimum": 0},
                    "other_income": {"type": "number", "minimum": 0},
                    "tds_already_deducted": {"type": "number", "minimum": 0},
                    "advance_tax_paid": {"type": "number", "minimum": 0},
                    "deductions": {
                        "type": "object",
                        "description": (
                            "Optional deduction amounts keyed by section_80c, section_80d, "
                            "section_80ccd_1b, section_80tta, hra_exempt, lta_exempt, "
                            "other_deductions."
                        ),
                    },
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ml_risk_and_cluster",
            "description": (
                "Read Stage 7 financial risk classification and Stage 9 financial behaviour "
                "cluster with confidence, contributing features and explanatory notes."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_action_plan",
            "description": (
                "Propose creating an action plan for the user. This does NOT change any financial "
                "record; it returns a pending proposal that requires explicit user approval via "
                "the Action Centre approval endpoint."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "objective": {"type": "string"},
                    "target_amount": {"type": "number", "minimum": 0},
                    "monthly_contribution": {"type": "number", "minimum": 0},
                    "duration_months": {"type": "integer", "minimum": 1, "maximum": 600},
                    "target_date": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                    "recommendation_id": {"type": "string"},
                    "recommendation_category": {"type": "string"},
                    "decision_notes": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    },
]

APPROVED_TOOL_NAMES: frozenset[str] = frozenset(
    definition["function"]["name"] for definition in TOOL_DEFINITIONS
)

SOURCE_TOOL_TITLES: dict[str, str] = {
    "get_financial_overview": "Financial overview (Digital Twin)",
    "get_cashflow_summary": "Cashflow summary",
    "get_transaction_aggregates": "Transaction aggregates",
    "get_goals_progress": "Goal progress",
    "get_forecast": "ML forecasts",
    "get_recommendations": "Financial recommendations",
    "get_action_plans": "Action plans",
    "get_tax_estimate": "Tax estimate",
    "get_ml_risk_and_cluster": "Risk classification & behaviour cluster",
    "propose_action_plan": "Action plan proposal (pending approval)",
}


class ApprovedFinancialToolService:
    """Executes only approved, user-scoped read tools plus non-mutating proposals."""

    def __init__(self, session: Session, user_id: UUID, *, today: date | None = None) -> None:
        self._session = session
        self._user_id = user_id
        self._today = today or date.today()
        self._dispatch: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "get_financial_overview": self._get_financial_overview,
            "get_cashflow_summary": self._get_cashflow_summary,
            "get_transaction_aggregates": self._get_transaction_aggregates,
            "get_goals_progress": self._get_goals_progress,
            "get_forecast": self._get_forecast,
            "get_recommendations": self._get_recommendations,
            "get_action_plans": self._get_action_plans,
            "get_tax_estimate": self._get_tax_estimate,
            "get_ml_risk_and_cluster": self._get_ml_risk_and_cluster,
            "propose_action_plan": self._propose_action_plan,
        }

    @staticmethod
    def definitions() -> list[dict[str, Any]]:
        return TOOL_DEFINITIONS

    def execute(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        if name not in APPROVED_TOOL_NAMES:
            raise DisallowedToolError(f"Tool '{name}' is not an approved financial tool.")
        handler = self._dispatch.get(name)
        if handler is None:
            raise DisallowedToolError(f"Tool '{name}' is not available.")
        args = arguments if isinstance(arguments, dict) else {}
        try:
            return _json_safe(handler(args))
        except (ValueError, AppException) as exc:
            return {"available": False, "error": str(exc), "tool": name}

    # --- Approved read tools -------------------------------------------------

    def _get_financial_overview(self, _args: dict[str, Any]) -> dict[str, Any]:
        intelligence = IntelligenceService(self._session)
        twin = intelligence.get_financial_twin_state(self._user_id)
        overview = intelligence.get_overview_summary(self._user_id)

        accounts = []
        for account in twin.accounts:
            balance = (
                account.calculated_balance
                if account.calculated_balance is not None
                else account.recorded_balance
            )
            accounts.append(
                {
                    "account_name": account.account_name,
                    "institution_name": account.institution_name,
                    "account_type": account.account_type,
                    "currency": account.currency,
                    "balance": balance,
                    "balance_date": account.recorded_balance_date,
                    "provenance": account.recorded_balance_provenance,
                }
            )

        return {
            "as_of": twin.as_of,
            "period_start": overview.period_start,
            "period_end": overview.period_end,
            "currency": "INR",
            "net_worth": twin.recorded_net_worth,
            "total_assets": twin.recorded_total_assets,
            "total_liabilities": twin.recorded_total_liabilities,
            "available_cash": twin.available_cash,
            "reserved_cash": twin.reserved_cash,
            "liquid_assets": twin.liquid_assets,
            "illiquid_assets": twin.illiquid_assets,
            "bank_accounts": accounts,
            "income_sources": [
                {
                    "source_name": src.source_name,
                    "income_type": src.income_type,
                    "expected_gross_amount": src.expected_gross_amount,
                    "expected_net_amount": src.expected_net_amount,
                    "expected_tds": src.expected_tds,
                    "payment_frequency": src.payment_frequency,
                    "next_payment_date": src.next_payment_date,
                    "status": src.status,
                }
                for src in twin.income_sources
                if src.status == "active"
            ],
            "investments_and_assets": [
                {
                    "asset_name": asset.asset_name,
                    "asset_type": asset.asset_type,
                    "current_effective_value": asset.current_effective_value,
                    "ownership_percentage": asset.ownership_percentage,
                    "status": asset.status,
                    "linked_account_id": asset.linked_account_id,
                }
                for asset in twin.assets
                if asset.status == "active"
            ],
            "liabilities": [
                {
                    "liability_name": liab.liability_name,
                    "liability_type": liab.liability_type,
                    "lender": liab.lender,
                    "interest_rate_pct": liab.interest_rate,
                    "emi_amount": liab.emi_amount,
                    "outstanding_principal": liab.current_outstanding_principal,
                    "next_payment_date": liab.next_payment_date,
                    "status": liab.status,
                }
                for liab in twin.liabilities
                if liab.status == "active"
            ],
            "goals": [
                {
                    "goal_name": goal.goal_name,
                    "target_amount": goal.target_amount,
                    "funded_amount": goal.funded_amount,
                    "remaining_amount": goal.remaining_amount,
                    "completion_percentage": goal.completion_percentage,
                    "target_date": goal.target_date,
                    "priority": goal.priority,
                    "status": goal.status,
                }
                for goal in twin.goals
                if goal.status == "active"
            ],
            "monthly_cashflow": twin.monthly_cashflow,
            "recurring_commitments": [
                {
                    "commitment_name": commitment.commitment_name,
                    "amount": commitment.amount,
                    "frequency": commitment.frequency,
                    "next_due_date": commitment.next_due_date,
                    "status": commitment.status,
                }
                for commitment in twin.recurring_commitments
                if commitment.status == "active"
            ],
            "asset_allocation": twin.asset_allocation,
            "health_indicators": twin.health_indicators,
            "overview_summary": {
                "period_received_income": overview.period_received_income,
                "period_consumption_expenditure": overview.period_consumption_expenditure,
                "period_savings": overview.period_savings,
                "upcoming_commitments_count": overview.upcoming_commitments_count,
                "upcoming_commitments_total": overview.upcoming_commitments_total,
                "active_goals_count": overview.active_goals_count,
                "average_goal_completion_percentage": overview.average_goal_completion_percentage,
            },
            "data_coverage_notes": twin.data_coverage_notes,
            "missing_or_stale_info": twin.missing_or_stale_info,
        }

    def _get_cashflow_summary(self, args: dict[str, Any]) -> dict[str, Any]:
        start, end = _resolve_period(args, self._today)
        summary = IntelligenceService(self._session).get_cashflow_summary(
            self._user_id, start_date=start, end_date=end
        )
        return summary.model_dump()

    def _get_transaction_aggregates(self, args: dict[str, Any]) -> dict[str, Any]:
        start, end = _resolve_period(args, self._today)
        finance = FinanceService(self._session, FinanceRepository(self._session))
        summary: TransactionSummaryResponse = finance.get_transactions_summary(
            self._user_id, date_from=start, date_to=end
        )

        base_filters = (
            Transaction.user_id == self._user_id,
            Transaction.archived_at.is_(None),
            Transaction.provenance != "simulated",
            Transaction.transaction_date >= start,
            Transaction.transaction_date <= end,
        )
        category_name = func.coalesce(TransactionCategory.name, Transaction.transaction_type)
        rows = self._session.execute(
            select(
                category_name,
                Transaction.transaction_type,
                func.coalesce(func.sum(Transaction.amount), 0),
                func.count(Transaction.id),
            )
            .select_from(Transaction)
            .outerjoin(TransactionCategory, TransactionCategory.id == Transaction.category_id)
            .where(*base_filters)
            .group_by(category_name, Transaction.transaction_type)
            .order_by(func.coalesce(func.sum(Transaction.amount), 0).desc())
        ).all()
        categories = [
            {
                "category": str(name),
                "transaction_type": str(txn_type),
                "total_amount": _to_decimal(total),
                "transaction_count": int(count),
            }
            for name, txn_type, total, count in rows
        ]

        top_rows = self._session.execute(
            select(
                Transaction.description,
                func.coalesce(func.sum(Transaction.amount), 0),
                func.count(Transaction.id),
            )
            .where(*base_filters, Transaction.transaction_type.in_(CONSUMPTION_TYPES))
            .group_by(Transaction.description)
            .order_by(func.coalesce(func.sum(Transaction.amount), 0).desc())
            .limit(10)
        ).all()
        top_spending = [
            {"description": str(desc), "total_amount": _to_decimal(total), "count": int(count)}
            for desc, total, count in top_rows
        ]

        return {
            "start_date": start,
            "end_date": end,
            "transaction_count": summary.transaction_count,
            "summary": summary.model_dump(),
            "category_breakdown": categories,
            "top_spending_descriptions": top_spending,
            "note": (
                "Aggregates use recorded, non-simulated transactions for the authenticated user "
                "in the requested period."
            ),
        }

    def _get_goals_progress(self, _args: dict[str, Any]) -> dict[str, Any]:
        twin = IntelligenceService(self._session).get_financial_twin_state(self._user_id)
        goals: list[dict[str, Any]] = []
        for goal in twin.goals:
            if goal.status != "active":
                continue
            days_left = (goal.target_date - self._today).days
            months_left: int | None = None
            monthly_required: Decimal | None = None
            if days_left > 0:
                months_left = max(1, (days_left + 29) // 30)
                if goal.remaining_amount > 0:
                    monthly_required = round_money(goal.remaining_amount / Decimal(months_left))
            goals.append(
                {
                    "goal_name": goal.goal_name,
                    "target_amount": goal.target_amount,
                    "funded_amount": goal.funded_amount,
                    "remaining_amount": goal.remaining_amount,
                    "completion_percentage": goal.completion_percentage,
                    "target_date": goal.target_date,
                    "days_remaining": max(0, days_left),
                    "months_remaining": months_left,
                    "monthly_required_to_hit_target": monthly_required,
                    "priority": goal.priority,
                    "status": goal.status,
                }
            )
        return {
            "as_of": self._today,
            "goals": goals,
            "active_goal_count": len(goals),
            "note": (
                "Monthly requirement is remaining_amount / months_remaining, assuming no "
                "investment growth. It is a deterministic planning figure, not a guarantee."
            ),
        }

    def _get_forecast(self, args: dict[str, Any]) -> dict[str, Any]:
        raw_horizon = args.get("horizon_months", 3)
        try:
            horizon = int(raw_horizon)
        except (TypeError, ValueError) as exc:
            raise ValueError("horizon_months must be an integer between 1 and 12.") from exc
        if horizon < 1 or horizon > 12:
            raise ValueError("horizon_months must be between 1 and 12.")
        forecast = ForecastingService(self._session).get_full_forecast(
            self._user_id, horizon_months=horizon
        )
        return forecast.model_dump()

    def _get_recommendations(self, _args: dict[str, Any]) -> dict[str, Any]:
        recommendations = OptimisationService(self._session).get_recommendations(self._user_id)
        return recommendations.model_dump()

    def _get_action_plans(self, args: dict[str, Any]) -> dict[str, Any]:
        approval_status = args.get("approval_status")
        execution_status = args.get("execution_status")
        if approval_status and approval_status not in ALLOWED_PLAN_APPROVAL_STATUSES:
            raise ValueError("Invalid approval_status.")
        if execution_status and execution_status not in ALLOWED_PLAN_EXECUTION_STATUSES:
            raise ValueError("Invalid execution_status.")
        page = ActionPlanService(self._session).list_plans(
            self._user_id,
            PaginationParams(page=1, page_size=50),
            approval_status=approval_status,
            execution_status=execution_status,
        )
        return page.model_dump()

    def _derive_tax_inputs(self, args: dict[str, Any]) -> dict[str, Any]:
        prefs = self._session.scalar(
            select(UserPreference).where(UserPreference.user_id == self._user_id)
        )
        requested_fy = args.get("financial_year")
        if requested_fy:
            if requested_fy not in SUPPORTED_FINANCIAL_YEARS:
                raise ValueError(
                    f"Unsupported financial_year '{requested_fy}'. Supported: "
                    f"{', '.join(sorted(SUPPORTED_FINANCIAL_YEARS))}."
                )
            fy = str(requested_fy)
        else:
            fy = (
                prefs.preferred_financial_year
                if prefs and prefs.preferred_financial_year in SUPPORTED_FINANCIAL_YEARS
                else DEFAULT_FINANCIAL_YEAR
            )

        twin = IntelligenceService(self._session).get_financial_twin_state(self._user_id)
        gross_salary = Decimal("0")
        other_income = Decimal("0")
        annual_tds = Decimal("0")
        for src in twin.income_sources:
            if getattr(src, "status", None) != "active":
                continue
            multiplier = FREQUENCY_ANNUAL_MULTIPLIER.get(
                str(src.payment_frequency), Decimal("12")
            )
            gross = _to_decimal(src.expected_gross_amount) * multiplier
            if src.income_type == "employment":
                gross_salary += gross
            else:
                other_income += gross
            annual_tds += _to_decimal(src.expected_tds) * multiplier

        assessment = self._session.scalar(
            select(TaxAssessment)
            .where(TaxAssessment.user_id == self._user_id)
            .order_by(TaxAssessment.calculated_at.desc(), TaxAssessment.id.desc())
            .limit(1)
        )
        advance_tax = Decimal("0")
        if assessment is not None and assessment.financial_year == fy:
            annual_tds = max(annual_tds, _to_decimal(assessment.recorded_tds))
            advance_tax = _to_decimal(assessment.advance_tax_paid)
            if gross_salary + other_income <= 0:
                gross_salary = _to_decimal(assessment.gross_income)

        income_monthly = _to_decimal(
            twin.monthly_cashflow.actual_income or twin.monthly_cashflow.expected_income
        )
        if gross_salary + other_income <= 0 and income_monthly > 0:
            gross_salary = income_monthly * Decimal("12")

        derived = {
            "financial_year": fy,
            "gross_salary_income": float(_to_decimal(gross_salary)),
            "other_income": float(_to_decimal(other_income)),
            "tds_already_deducted": float(_to_decimal(annual_tds)),
            "advance_tax_paid": float(_to_decimal(advance_tax)),
            "deductions_input": {},
        }

        source = "derived from recorded income sources / latest tax assessment"
        for key in ("gross_salary_income", "other_income", "tds_already_deducted", "advance_tax_paid"):
            if args.get(key) is not None:
                try:
                    value = max(0.0, float(args[key]))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{key} must be a non-negative number.") from exc
                derived[key] = value
                source = "derived from recorded data with user/model-provided what-if overrides"

        deductions = args.get("deductions")
        if deductions is not None:
            if not isinstance(deductions, dict):
                raise ValueError("deductions must be an object keyed by section.")
            cleaned: dict[str, float] = {}
            for key, value in deductions.items():
                if value is None:
                    continue
                try:
                    cleaned[str(key)] = max(0.0, float(value))
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"deduction '{key}' must be a non-negative number.") from exc
            derived["deductions_input"] = cleaned
            source += "; deduction inputs include supplied values"

        derived["input_source"] = source
        if assessment is not None:
            derived["latest_recorded_assessment"] = {
                "financial_year": assessment.financial_year,
                "tax_regime": assessment.tax_regime,
                "gross_income": assessment.gross_income,
                "eligible_deductions": assessment.eligible_deductions,
                "taxable_income": assessment.taxable_income,
                "estimated_tax": assessment.estimated_tax,
                "recorded_tds": assessment.recorded_tds,
                "advance_tax_paid": assessment.advance_tax_paid,
                "rule_version": assessment.rule_version,
                "calculation_status": assessment.calculation_status,
                "calculated_at": assessment.calculated_at,
            }
        return derived

    def _get_tax_estimate(self, args: dict[str, Any]) -> dict[str, Any]:
        inputs = self._derive_tax_inputs(args)
        context = build_tax_context(
            financial_year=inputs["financial_year"],
            gross_salary_income=inputs["gross_salary_income"],
            other_income=inputs["other_income"],
            tds_already_deducted=inputs["tds_already_deducted"],
            advance_tax_paid=inputs["advance_tax_paid"],
            deductions_input=inputs["deductions_input"],
        )
        if not context:
            return {
                "available": False,
                "error": "Tax estimate could not be calculated for the supplied inputs.",
            }
        result = {
            "financial_year": inputs["financial_year"],
            "input_source": inputs["input_source"],
            "inputs": {
                "gross_salary_income": inputs["gross_salary_income"],
                "other_income": inputs["other_income"],
                "tds_already_deducted": inputs["tds_already_deducted"],
                "advance_tax_paid": inputs["advance_tax_paid"],
                "deductions": inputs["deductions_input"],
            },
            **context,
        }
        if "latest_recorded_assessment" in inputs:
            result["latest_recorded_assessment"] = inputs["latest_recorded_assessment"]
        return result

    def _get_ml_risk_and_cluster(self, _args: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        try:
            risk = MlService(self._session).classify_risk(self._user_id)
            result["risk_classification"] = {
                "risk_label": risk.risk_label,
                "confidence": risk.confidence,
                "probabilities": risk.probabilities,
                "feature_contributions": risk.feature_contributions,
                "model_version": risk.model_version,
                "data_note": risk.data_note,
            }
        except Exception as exc:  # noqa: BLE001 - report unavailable rather than fabricate
            result["risk_classification"] = {
                "available": False,
                "error": f"Risk classification unavailable: {type(exc).__name__}",
            }
        try:
            cluster = ClusteringService(self._session).get_cluster(self._user_id)
            result["behaviour_cluster"] = {
                "assigned_label": cluster.assigned_label,
                "assigned_description": cluster.assigned_description,
                "improvement_areas": cluster.improvement_areas,
                "input_features": cluster.input_features,
                "model_version": cluster.model_version,
                "data_note": cluster.data_note,
            }
        except Exception as exc:  # noqa: BLE001
            result["behaviour_cluster"] = {
                "available": False,
                "error": f"Behaviour clustering unavailable: {type(exc).__name__}",
            }
        return result

    def _propose_action_plan(self, args: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        max_lengths = {
            "title": 255,
            "objective": 500,
            "recommendation_id": 160,
            "recommendation_category": 32,
            "decision_notes": 2000,
        }
        for key, max_length in max_lengths.items():
            value = args.get(key)
            if value is not None:
                text = str(value).strip()
                if text:
                    cleaned[key] = text[:max_length]
        if not (cleaned.get("objective") or cleaned.get("title") or cleaned.get("recommendation_id")):
            raise ValueError("A proposal needs an objective, title, or recommendation_id.")
        for key in ("target_amount", "monthly_contribution"):
            if args.get(key) is not None:
                try:
                    amount = float(args[key])
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"{key} must be a non-negative number.") from exc
                if amount < 0:
                    raise ValueError(f"{key} cannot be negative.")
                cleaned[key] = round(amount, 2)
        if args.get("duration_months") is not None:
            try:
                months = int(args["duration_months"])
            except (TypeError, ValueError) as exc:
                raise ValueError("duration_months must be an integer.") from exc
            if months < 1 or months > 600:
                raise ValueError("duration_months must be between 1 and 600.")
            cleaned["duration_months"] = months
        if args.get("target_date"):
            target_date = _parse_date(args["target_date"], "target_date")
            if target_date <= self._today:
                raise ValueError("target_date must be in the future.")
            cleaned["target_date"] = target_date.isoformat()

        proposal_id = str(uuid4())
        return {
            "status": "pending_user_approval",
            "requires_user_approval": True,
            "proposal_id": proposal_id,
            "action": "create_action_plan",
            "proposal": cleaned,
            "message": (
                "Proposal prepared. No financial record has been created or changed. "
                "The user must explicitly approve this proposal before Fiscally creates the "
                "action plan."
            ),
        }


def build_source_figures(
    tool_calls: list[dict[str, Any]],
    *,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Build compact source-figure summaries from executed tool results."""
    figures: list[dict[str, Any]] = []
    for call in tool_calls:
        name = str(call.get("tool") or "")
        arguments = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
        data = call.get("result") if isinstance(call.get("result"), dict) else {}
        tool_figures: list[dict[str, Any]] = []

        def add(
            label: str,
            value: Any,
            unit: str | None = None,
            _figs: list[dict[str, Any]] = tool_figures,
        ) -> None:
            if value is not None:
                _figs.append({"label": label, "value": value, "unit": unit})

        if name == "get_financial_overview":
            add("Net worth", data.get("net_worth"), "INR")
            add("Total assets", data.get("total_assets"), "INR")
            add("Total liabilities", data.get("total_liabilities"), "INR")
            add("Available cash", data.get("available_cash"), "INR")
            cashflow = data.get("monthly_cashflow") or {}
            add("Recorded monthly income", cashflow.get("actual_income"), "INR")
            add("Recorded monthly expenditure", cashflow.get("actual_expenditure"), "INR")
            add("Expected monthly income", cashflow.get("expected_income"), "INR")
        elif name == "get_cashflow_summary":
            add("Period", f"{data.get('start_date')} to {data.get('end_date')}")
            add("Received income", data.get("received_income"), "INR")
            add("Consumption expenditure", data.get("consumption_expenditure"), "INR")
            add("Savings amount", data.get("savings_amount"), "INR")
            add("Savings rate", data.get("savings_rate"), "%")
        elif name == "get_transaction_aggregates":
            summary = data.get("summary") or {}
            add("Period", f"{data.get('start_date')} to {data.get('end_date')}")
            add("Transaction count", data.get("transaction_count"), "count")
            add("Received income", summary.get("received_income"), "INR")
            add("Consumption expenditure", summary.get("consumption_expenditure"), "INR")
            add("Interest expenditure", summary.get("interest_expenditure"), "INR")
            add("Net cash movement", summary.get("net_cash_movement"), "INR")
        elif name == "get_goals_progress":
            add("Active goals", data.get("active_goal_count"), "count")
            for goal in (data.get("goals") or [])[:5]:
                if not isinstance(goal, dict):
                    continue
                add(
                    str(goal.get("goal_name")),
                    f"{goal.get('completion_percentage')}% funded "
                    f"({goal.get('remaining_amount')} remaining)",
                )
        elif name == "get_forecast":
            for target in ("expenses", "income", "savings", "cash_flow", "net_worth"):
                entry = data.get(target)
                if not isinstance(entry, dict):
                    continue
                if entry.get("insufficient_data") or not entry.get("points"):
                    add(f"Forecast {target}", f"Unavailable: {entry.get('data_note')}")
                    continue
                first = entry["points"][0]
                add(
                    f"Forecast {target} ({first.get('month_key')})",
                    first.get("predicted"),
                    "INR",
                )
                add(
                    f"Forecast {target} range ({first.get('month_key')})",
                    f"{first.get('lower_bound')} to {first.get('upper_bound')}",
                    "INR",
                )
        elif name == "get_recommendations":
            recs = data.get("recommendations") or []
            add("Recommendations count", len(recs), "count")
            for rec in recs[:3]:
                if not isinstance(rec, dict):
                    continue
                add(
                    str(rec.get("title")),
                    f"Expected impact {rec.get('expected_impact')} ({rec.get('priority')} priority)",
                )
        elif name == "get_action_plans":
            items = data.get("items") or []
            add("Action plans count", data.get("total", len(items)), "count")
            for plan in items[:3]:
                if not isinstance(plan, dict):
                    continue
                add(
                    str(plan.get("title") or plan.get("objective")),
                    f"Approval: {plan.get('approval_status')}, "
                    f"progress: {plan.get('task_progress_pct')}%",
                )
        elif name == "get_tax_estimate":
            add("Financial year", data.get("financial_year"))
            add("Old regime tax estimate", data.get("old_regime_tax"), "INR")
            add("New regime tax estimate", data.get("new_regime_tax"), "INR")
            add("Recommended regime", data.get("recommended_regime"))
            add("Estimated annual tax", data.get("estimated_annual_tax"), "INR")
            add("TDS deducted", data.get("tds_deducted"), "INR")
            add("Estimate note", "Deterministic Stage 10 estimate; not filing advice")
        elif name == "get_ml_risk_and_cluster":
            risk = data.get("risk_classification") or {}
            cluster = data.get("behaviour_cluster") or {}
            if risk.get("available") is False:
                add("Risk classification", risk.get("error") or "Unavailable")
            else:
                add("Risk classification", risk.get("risk_label"))
                add("Risk confidence", risk.get("confidence"))
            if cluster.get("available") is False:
                add("Behaviour cluster", cluster.get("error") or "Unavailable")
            else:
                add("Behaviour cluster", cluster.get("assigned_label"))

        if data.get("available") is False:
            tool_figures.append(
                {"label": "Unavailable", "value": data.get("error") or "Data unavailable", "unit": None}
            )

        figures.append(
            {
                "tool": name,
                "title": SOURCE_TOOL_TITLES.get(name, name.replace("_", " ").title()),
                "arguments": arguments,
                "figures": tool_figures,
                "data": data,
            }
        )
    return figures
