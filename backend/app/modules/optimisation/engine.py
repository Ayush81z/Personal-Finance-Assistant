"""
Stage 11 - Financial Optimisation Engine

Consumes the Digital Twin, ML forecasts, clustering, and tax calculations to generate
deterministic, explainable financial recommendations.

No automatic trades, transfers, or investments are made.
Speculative investment returns are never presented as guaranteed.
Every recommendation has traceable calculation logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

PRIORITY = Literal["high", "medium", "low"]

TWO_DP = Decimal("0.01")
CASH_LIKE_CATEGORIES = {
    "cash",
    "bank",
    "bank account",
    "savings",
    "savings account",
    "fixed deposit",
    "fd",
    "liquid",
}


def _d(value: object, default: str = "0") -> Decimal:
    if value is None:
        return Decimal(default)
    try:
        return Decimal(str(value))
    except Exception:
        return Decimal(default)


def _money(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _slug(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in value)
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "category"


def _add_months_approx(start: date, months: int) -> date:
    """Deterministic month addition without dateutil dependency."""
    total = start.year * 12 + (start.month - 1) + max(1, months)
    year, month_idx = divmod(total, 12)
    month = month_idx + 1
    # Clamp day to the last day of the target month.
    if month == 12:
        next_month_first = date(year + 1, 1, 1)
    else:
        next_month_first = date(year, month + 1, 1)
    last_day = (next_month_first - date.resolution).day
    return date(year, month, min(start.day, last_day))


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class FinancialSnapshot:
    """Stripped-down view of the user's financial state passed to the engine."""

    # Income / expenses
    income_monthly: Decimal
    expenses_monthly: Decimal
    savings_monthly: Decimal
    savings_rate_pct: Decimal

    # Cash
    available_cash: Decimal
    reserved_cash: Decimal
    liquid_assets: Decimal

    # Liabilities
    total_liabilities: Decimal
    active_liabilities: list[dict]  # [{name, rate_pct, emi, outstanding}]
    dti_ratio_pct: Decimal
    emergency_fund_months: Decimal

    # Assets / net worth
    net_worth: Decimal
    total_assets: Decimal
    asset_allocation: list[dict]  # [{category, amount, percentage, liquidity}]

    # Goals
    goals: list[dict]  # [{id, name, target, funded, target_date}]

    # Tax
    estimated_annual_tax: Decimal
    tds_deducted: Decimal
    recommended_regime: str

    # ML outputs (optional - engine degrades gracefully if absent)
    risk_label: str = "Unknown"
    cluster_label: str = "Unknown"
    forecasted_expenses_next_month: Decimal | None = None
    forecasted_income_next_month: Decimal | None = None

    # Stage 11+ optional context (defaults keep existing callers/tests working)
    target_emergency_fund_months: Decimal = Decimal("6")
    emergency_fund_build_months: int = 12
    discretionary_spending: Decimal = Decimal("0")
    # [{category, category_type/transaction_type, amount, previous_amount}]
    expense_categories: list[dict] = field(default_factory=list)
    # Deterministic Stage 10 tax comparison with deduction opportunities.
    tax_comparison: dict = field(default_factory=dict)
    # Optional explicit deduction opportunity list.
    tax_deductions: list[dict] = field(default_factory=list)
    # Verified outcome statistics keyed by recommendation id or "category:<cat>".
    historical_effectiveness: dict[str, dict] = field(default_factory=dict)


@dataclass
class Recommendation:
    id: str  # "expense" | "debt" | "savings" | "investment" | "tax"
    category: str
    title: str
    reason: str
    expected_impact: Decimal
    impact_description: str
    priority: PRIORITY
    supporting_figures: dict
    potential_risks: list[str]
    suggested_action: str
    calculation_trace: str
    # Stage 12/13 plan defaults derived deterministically from the analysis.
    expected_monthly_savings: Decimal | None = None
    suggested_target_amount: Decimal | None = None
    suggested_monthly_contribution: Decimal | None = None
    suggested_duration_months: int | None = None
    plan_expected_outcome: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Deterministic debt payoff simulation
# ---------------------------------------------------------------------------


def _normalise_debts(liabilities: list[dict]) -> list[dict]:
    debts: list[dict] = []
    for idx, item in enumerate(liabilities):
        outstanding = max(Decimal("0"), _d(item.get("outstanding")))
        if outstanding <= 0:
            continue
        rate = max(Decimal("0"), _d(item.get("rate_pct")))
        emi = max(Decimal("0"), _d(item.get("emi")))
        debts.append(
            {
                "idx": idx,
                "name": str(item.get("name") or f"Liability {idx + 1}"),
                "outstanding": outstanding,
                "rate_pct": rate,
                "emi": emi,
            }
        )
    return debts


def simulate_debt_payoff(
    liabilities: list[dict],
    extra_monthly_payment: Decimal = Decimal("0"),
    strategy: Literal["avalanche", "snowball"] = "avalanche",
    max_months: int = 600,
) -> dict:
    """Simulate monthly debt payoff deterministically under a fixed strategy.

    Assumptions (stated explicitly in recommendation traces):
    - Constant annual interest rates, no new borrowing.
    - Each month interest is applied, minimum EMIs are paid, then any extra
      payment is directed to the priority debt (highest rate for avalanche,
      smallest balance for snowball).
    - Payments stop once all balances reach zero. Simulation caps at max_months.
    """
    debts = _normalise_debts(liabilities)
    if not debts:
        return {
            "strategy": strategy,
            "months": 0,
            "total_interest": Decimal("0.00"),
            "total_paid": Decimal("0.00"),
            "extra_monthly_payment": _money(max(Decimal("0"), extra_monthly_payment)),
            "payoff_order": [],
            "paid_off": True,
        }

    balances = [d["outstanding"] for d in debts]
    total_interest = Decimal("0")
    total_paid = Decimal("0")
    payoff_order: list[str] = []
    extra = max(Decimal("0"), extra_monthly_payment)
    months = 0

    while any(b > Decimal("0") for b in balances) and months < max_months:
        months += 1
        # 1. Accrue monthly interest.
        for i, debt in enumerate(debts):
            if balances[i] <= 0:
                continue
            interest = balances[i] * debt["rate_pct"] / Decimal("100") / Decimal("12")
            balances[i] += interest
            total_interest += interest

        # 2. Pay minimum EMIs.
        for i, debt in enumerate(debts):
            if balances[i] <= 0:
                continue
            pay = min(balances[i], debt["emi"])
            balances[i] -= pay
            total_paid += pay

        # 3. Direct the extra budget to the priority debt(s).
        active = [i for i, b in enumerate(balances) if b > Decimal("0")]
        if strategy == "snowball":
            active.sort(key=lambda i: (balances[i], debts[i]["name"], i))
        else:
            active.sort(key=lambda i: (-debts[i]["rate_pct"], debts[i]["name"], i))

        budget = extra
        for i in active:
            if budget <= 0:
                break
            pay = min(balances[i], budget)
            balances[i] -= pay
            budget -= pay
            total_paid += pay

        for i, b in enumerate(balances):
            if b <= Decimal("0") and debts[i]["name"] not in payoff_order:
                # Mark as paid off only when it was active at some point.
                payoff_order.append(debts[i]["name"])

        # If nothing reduced balances (zero EMI and zero extra), stop to avoid
        # silently compounding interest forever.
        if extra <= 0 and all(d["emi"] <= 0 for d in debts):
            break

    paid_off = all(b <= Decimal("0") for b in balances)
    return {
        "strategy": strategy,
        "months": months,
        "total_interest": _money(total_interest),
        "total_paid": _money(total_paid),
        "extra_monthly_payment": _money(extra),
        "payoff_order": payoff_order,
        "paid_off": paid_off,
    }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class OptimisationEngine:
    def __init__(self, snapshot: FinancialSnapshot) -> None:
        self._s = snapshot
        self._recs: list[Recommendation] = []

    # -- Helpers ---------------------------------------------------------

    def _add(self, rec: Recommendation) -> None:
        self._recs.append(rec)

    @staticmethod
    def _pct(part: Decimal, whole: Decimal) -> Decimal:
        if whole == 0:
            return Decimal("0")
        return (part / whole * Decimal("100")).quantize(TWO_DP)

    def _monthly_expense_base(self) -> Decimal:
        s = self._s
        if s.expenses_monthly > 0:
            return s.expenses_monthly
        if s.income_monthly > 0:
            return s.income_monthly * Decimal("0.6")
        return Decimal("0")

    def _target_months(self) -> Decimal:
        target = self._s.target_emergency_fund_months
        return target if target > 0 else Decimal("6")

    def _emergency_fund_target(self) -> Decimal:
        return _money(self._monthly_expense_base() * self._target_months())

    # -- 1. Expense Optimisation ----------------------------------------

    def _analyse_expenses(self) -> None:
        s = self._s
        if s.income_monthly <= 0:
            return

        # Savings rate below 20% -> reduce discretionary spend.
        if s.savings_rate_pct < Decimal("20"):
            gap = ((Decimal("20") - s.savings_rate_pct) / Decimal("100") * s.income_monthly).quantize(
                TWO_DP
            )
            target_amount = _money(gap * 12)
            self._add(
                Recommendation(
                    id="exp_savings_gap",
                    category="expense",
                    title="Increase savings rate to 20%",
                    reason=(
                        f"Your savings rate is {s.savings_rate_pct:.1f}%. "
                        "A 20% savings rate is a widely recognised baseline for financial health."
                    ),
                    expected_impact=gap,
                    impact_description=f"Additional ₹{gap:,.0f}/month freed if discretionary spending is reduced.",
                    priority="high" if s.savings_rate_pct < Decimal("10") else "medium",
                    supporting_figures={
                        "current_savings_rate_pct": float(s.savings_rate_pct),
                        "target_savings_rate_pct": 20.0,
                        "monthly_shortfall": float(gap),
                        "annual_opportunity": float(target_amount),
                    },
                    potential_risks=[
                        "Reduction may be difficult if expenses are largely fixed commitments."
                    ],
                    suggested_action=(
                        "Review discretionary categories in Transactions and identify the top 2-3 "
                        "areas to reduce."
                    ),
                    calculation_trace=(
                        f"Target = 20% x ₹{s.income_monthly:,.0f} income = "
                        f"₹{s.income_monthly * Decimal('0.20'):,.0f}. "
                        f"Current savings = ₹{s.savings_monthly:,.0f}. Gap = ₹{gap:,.0f}."
                    ),
                    expected_monthly_savings=gap,
                    suggested_target_amount=target_amount,
                    suggested_monthly_contribution=gap,
                    suggested_duration_months=12,
                    plan_expected_outcome={"monthly_savings": float(gap)},
                )
            )

        # Expenses exceed income -> deficit warning.
        if s.expenses_monthly > s.income_monthly:
            deficit = _money(s.expenses_monthly - s.income_monthly)
            self._add(
                Recommendation(
                    id="exp_deficit",
                    category="expense",
                    title="Monthly spending exceeds income",
                    reason="You are spending more than you earn this month. This depletes reserves.",
                    expected_impact=deficit,
                    impact_description=f"Monthly deficit of ₹{deficit:,.0f} is drawing down savings or credit.",
                    priority="high",
                    supporting_figures={
                        "income": float(s.income_monthly),
                        "expenses": float(s.expenses_monthly),
                        "deficit": float(deficit),
                    },
                    potential_risks=[
                        "Continuing deficits will deplete emergency fund and require debt."
                    ],
                    suggested_action="Identify and eliminate non-essential spending immediately.",
                    calculation_trace=(
                        f"Deficit = ₹{s.expenses_monthly:,.0f} - ₹{s.income_monthly:,.0f} = "
                        f"₹{deficit:,.0f}."
                    ),
                    expected_monthly_savings=deficit,
                    suggested_target_amount=_money(deficit * 6),
                    suggested_monthly_contribution=deficit,
                    suggested_duration_months=6,
                    plan_expected_outcome={"monthly_savings": float(deficit)},
                )
            )

        # Forecasted expense spike.
        if (
            s.forecasted_expenses_next_month is not None
            and s.expenses_monthly > 0
            and s.forecasted_expenses_next_month > s.expenses_monthly * Decimal("1.10")
        ):
            spike = _money(s.forecasted_expenses_next_month - s.expenses_monthly)
            pct = self._pct(spike, s.expenses_monthly)
            self._add(
                Recommendation(
                    id="exp_forecast_spike",
                    category="expense",
                    title="Forecast suggests a 10%+ expense increase next month",
                    reason="Historical patterns suggest expenses will increase next month.",
                    expected_impact=spike,
                    impact_description=f"Forecasted additional ₹{spike:,.0f} in expenses next month.",
                    priority="medium",
                    supporting_figures={
                        "current_expenses": float(s.expenses_monthly),
                        "forecasted_expenses": float(s.forecasted_expenses_next_month),
                        "increase": float(spike),
                        "increase_pct": float(pct),
                    },
                    potential_risks=[
                        "Forecast uncertainty - actual increase may be higher or lower."
                    ],
                    suggested_action="Review upcoming commitments and set aside a buffer.",
                    calculation_trace=(
                        f"Forecasted: ₹{s.forecasted_expenses_next_month:,.0f}. "
                        f"Current: ₹{s.expenses_monthly:,.0f}. Spike: ₹{spike:,.0f} (+{pct:.1f}%)."
                    ),
                    expected_monthly_savings=spike,
                    suggested_monthly_contribution=spike,
                    suggested_duration_months=1,
                    plan_expected_outcome={"monthly_savings": float(spike)},
                )
            )

        # Unnecessary / discretionary spending.
        discretionary = s.discretionary_spending
        discretionary_categories: list[dict] = []
        for cat in s.expense_categories:
            ctype = str(cat.get("category_type") or cat.get("transaction_type") or "")
            if ctype == "discretionary_expense":
                amount = _d(cat.get("amount"))
                if amount > 0:
                    discretionary_categories.append(
                        {"category": str(cat.get("category") or "Uncategorised"), "amount": float(amount)}
                    )
        if discretionary <= 0:
            discretionary = sum((_d(c.get("amount")) for c in discretionary_categories), Decimal("0"))
        discretionary = max(Decimal("0"), discretionary)

        if discretionary > 0:
            discretionary_categories.sort(key=lambda c: c["amount"], reverse=True)
            potential_savings = _money(discretionary * Decimal("0.20"))
            top_names = ", ".join(c["category"] for c in discretionary_categories[:3])
            reason = (
                f"Discretionary spending is ₹{discretionary:,.0f}/month "
                f"({self._pct(discretionary, s.income_monthly):.1f}% of income). "
                "A 20% reduction is a practical starting point."
            )
            if top_names:
                reason += f" Top discretionary categories: {top_names}."
            self._add(
                Recommendation(
                    id="exp_unnecessary_spending",
                    category="expense",
                    title="Trim unnecessary discretionary spending",
                    reason=reason,
                    expected_impact=potential_savings,
                    impact_description=(
                        f"Reducing discretionary spending by 20% could free "
                        f"₹{potential_savings:,.0f}/month."
                    ),
                    priority="high" if discretionary > s.income_monthly * Decimal("0.25") else "medium",
                    supporting_figures={
                        "monthly_discretionary_spending": float(discretionary),
                        "discretionary_pct_of_income": float(
                            self._pct(discretionary, s.income_monthly)
                        ),
                        "reduction_assumption_pct": 20.0,
                        "potential_monthly_savings": float(potential_savings),
                        "top_discretionary_categories": discretionary_categories[:5],
                    },
                    potential_risks=[
                        "Some discretionary-looking transactions may be essential in context; review before cutting.",
                        "Overly aggressive cuts can be unsustainable - target a moderate reduction first.",
                    ],
                    suggested_action=(
                        "Review the top discretionary categories and set a realistic monthly cap on "
                        "the 2-3 largest ones."
                    ),
                    calculation_trace=(
                        f"Discretionary total = ₹{discretionary:,.0f}. "
                        f"Potential savings = 20% x ₹{discretionary:,.0f} = ₹{potential_savings:,.0f}/month."
                    ),
                    expected_monthly_savings=potential_savings,
                    suggested_target_amount=_money(potential_savings * 12),
                    suggested_monthly_contribution=potential_savings,
                    suggested_duration_months=12,
                    plan_expected_outcome={"monthly_savings": float(potential_savings)},
                )
            )

        # Unusual category increases (current vs previous period).
        unusual: list[dict] = []
        for cat in s.expense_categories:
            current = max(Decimal("0"), _d(cat.get("amount")))
            previous = max(Decimal("0"), _d(cat.get("previous_amount")))
            if previous <= 0 or current <= previous:
                continue
            increase = current - previous
            increase_pct = self._pct(increase, previous)
            material = increase >= Decimal("500") or (
                s.income_monthly > 0 and increase >= s.income_monthly * Decimal("0.01")
            )
            if increase_pct >= Decimal("25") and material:
                unusual.append(
                    {
                        "category": str(cat.get("category") or "Uncategorised"),
                        "current": current,
                        "previous": previous,
                        "increase": increase,
                        "increase_pct": increase_pct,
                    }
                )
        unusual.sort(key=lambda c: c["increase"], reverse=True)
        for item in unusual[:3]:
            name = item["category"]
            slug = _slug(name)
            increase = _money(item["increase"])
            self._add(
                Recommendation(
                    id=f"exp_unusual_{slug}",
                    category="expense",
                    title=f"Unusual spending increase in {name}",
                    reason=(
                        f"{name} spending rose {item['increase_pct']:.0f}% "
                        f"(₹{item['previous']:,.0f} to ₹{item['current']:,.0f}) versus the previous period."
                    ),
                    expected_impact=increase,
                    impact_description=(
                        f"Returning {name} spending to its previous level would free "
                        f"₹{increase:,.0f}/month."
                    ),
                    priority="high" if item["increase_pct"] >= Decimal("100") else "medium",
                    supporting_figures={
                        "category": name,
                        "previous_period_amount": float(item["previous"]),
                        "current_period_amount": float(item["current"]),
                        "increase_amount": float(increase),
                        "increase_pct": float(item["increase_pct"]),
                    },
                    potential_risks=[
                        "A one-off purchase may explain the increase; check transactions before cutting.",
                    ],
                    suggested_action=(
                        f"Inspect recent {name} transactions to distinguish one-off purchases from "
                        "a recurring increase."
                    ),
                    calculation_trace=(
                        f"Increase = ₹{item['current']:,.0f} - ₹{item['previous']:,.0f} = "
                        f"₹{increase:,.0f} (+{item['increase_pct']:.1f}%)."
                    ),
                    expected_monthly_savings=increase,
                    suggested_target_amount=_money(increase * 6),
                    suggested_monthly_contribution=increase,
                    suggested_duration_months=6,
                    plan_expected_outcome={
                        "monthly_savings": float(increase),
                        "monthly_expenses": float(max(Decimal("0"), s.expenses_monthly - increase)),
                    },
                )
            )

    # -- 2. Debt Optimisation --------------------------------------------

    def _analyse_debt(self) -> None:
        s = self._s
        if not s.active_liabilities:
            return

        # DTI above 40%.
        if s.dti_ratio_pct > Decimal("40"):
            self._add(
                Recommendation(
                    id="debt_high_dti",
                    category="debt",
                    title="High debt-to-income ratio",
                    reason=(
                        f"Your DTI is {s.dti_ratio_pct:.1f}%. "
                        "Above 40% significantly limits borrowing capacity and financial flexibility."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description="Reducing DTI to 36% would materially improve financial health.",
                    priority="high",
                    supporting_figures={
                        "current_dti_pct": float(s.dti_ratio_pct),
                        "target_dti_pct": 36.0,
                    },
                    potential_risks=["Aggressive repayment may reduce liquidity."],
                    suggested_action=(
                        "Prioritise repaying the highest-interest loan first (avalanche method) "
                        "and avoid taking on new debt."
                    ),
                    calculation_trace=(
                        f"DTI = monthly EMI total / monthly income x 100 = {s.dti_ratio_pct:.1f}%."
                    ),
                )
            )

        # Identify highest-interest liability.
        sorted_liabs = sorted(
            [l for l in s.active_liabilities if _d(l.get("rate_pct")) > 0],
            key=lambda l: (-_d(l.get("rate_pct")), str(l.get("name") or "")),
        )
        if sorted_liabs:
            top = sorted_liabs[0]
            rate = _d(top.get("rate_pct"))
            outstanding = _d(top.get("outstanding"))
            monthly_interest = _money(outstanding * rate / Decimal("100") / Decimal("12"))
            if rate > Decimal("12"):
                name = str(top.get("name") or "Loan")
                repayment_months = 12
                # Use the existing EMI or a 12-month payoff pace, whichever is larger,
                # so the default plan makes measurable progress against the balance.
                monthly_repayment = max(
                    _d(top.get("emi")), _money(outstanding / Decimal(repayment_months))
                )
                self._add(
                    Recommendation(
                        id="debt_high_interest",
                        category="debt",
                        title=f"High-interest debt: {name} at {rate:.1f}% p.a.",
                        reason=f"This loan costs approximately ₹{monthly_interest:,.0f}/month in interest.",
                        expected_impact=monthly_interest,
                        impact_description=(
                            f"Eliminating this debt saves ~₹{monthly_interest:,.0f}/month in interest."
                        ),
                        priority="high" if rate > Decimal("18") else "medium",
                        supporting_figures={
                            "rate_pct": float(rate),
                            "outstanding": float(outstanding),
                            "monthly_interest_cost": float(monthly_interest),
                            "annual_interest_cost": float(_money(monthly_interest * 12)),
                        },
                        potential_risks=[
                            "Prepayment charges may apply - verify with lender before prepaying.",
                            "Allocating all surplus cash to debt may leave emergency reserves thin.",
                        ],
                        suggested_action=(
                            f"Allocate any surplus cash above your emergency buffer to prepay {name} first."
                        ),
                        calculation_trace=(
                            f"Monthly interest = ₹{outstanding:,.0f} x {rate:.1f}% / 12 = "
                            f"₹{monthly_interest:,.0f}. Suggested monthly repayment = max(EMI "
                            f"₹{_d(top.get('emi')):,.0f}, 12-month pace "
                            f"₹{_money(outstanding / Decimal(repayment_months)):,.0f}) = "
                            f"₹{monthly_repayment:,.0f}."
                        ),
                        suggested_target_amount=_money(outstanding),
                        suggested_monthly_contribution=monthly_repayment,
                        suggested_duration_months=repayment_months,
                        plan_expected_outcome={
                            "monthly_debt_principal": float(monthly_repayment),
                            "target_amount": float(outstanding),
                        },
                    )
                )

        # Compare avalanche vs snowball strategies when multiple debts exist.
        if len(s.active_liabilities) >= 2 and sorted_liabs:
            total_emi = sum((max(Decimal("0"), _d(l.get("emi"))) for l in s.active_liabilities), Decimal("0"))
            total_outstanding = sum(
                (max(Decimal("0"), _d(l.get("outstanding"))) for l in s.active_liabilities),
                Decimal("0"),
            )
            illustrative_extra = total_emi * Decimal("0.10") if total_emi > 0 else Decimal("1000")
            if illustrative_extra <= 0:
                illustrative_extra = Decimal("1000")
            surplus_candidate = min(max(Decimal("0"), s.savings_monthly), total_emi) if total_emi > 0 else Decimal("0")
            extra_budget = max(illustrative_extra, surplus_candidate)
            extra_budget = _money(extra_budget)

            baseline = simulate_debt_payoff(s.active_liabilities, Decimal("0"), "avalanche")
            avalanche = simulate_debt_payoff(s.active_liabilities, extra_budget, "avalanche")
            snowball = simulate_debt_payoff(s.active_liabilities, extra_budget, "snowball")
            interest_saved = max(Decimal("0"), baseline["total_interest"] - avalanche["total_interest"])
            avalanche_vs_snowball = max(
                Decimal("0"), snowball["total_interest"] - avalanche["total_interest"]
            )
            recommended = (
                "avalanche"
                if avalanche["total_interest"] <= snowball["total_interest"]
                else "snowball"
            )
            best = avalanche if recommended == "avalanche" else snowball
            priority = (
                "high"
                if interest_saved > baseline["total_interest"] * Decimal("0.10")
                or s.dti_ratio_pct > Decimal("40")
                else "medium"
            )
            self._add(
                Recommendation(
                    id="debt_repayment_strategy",
                    category="debt",
                    title=(
                        f"Debt payoff: {recommended.capitalize()} method estimates "
                        f"₹{interest_saved:,.0f} interest saved"
                    ),
                    reason=(
                        f"With an extra ₹{extra_budget:,.0f}/month, the {recommended} method pays off "
                        f"all debts in {best['months']} months and saves ₹{interest_saved:,.0f} in "
                        "interest versus minimum payments."
                    ),
                    expected_impact=interest_saved,
                    impact_description=(
                        f"Estimated lifetime interest saving of ₹{interest_saved:,.0f}; "
                        f"avalanche vs snowball difference is ₹{avalanche_vs_snowball:,.0f}."
                    ),
                    priority=priority,
                    supporting_figures={
                        "recommended_strategy": recommended,
                        "extra_monthly_payment": float(extra_budget),
                        "baseline_total_interest": float(baseline["total_interest"]),
                        "avalanche_total_interest": float(avalanche["total_interest"]),
                        "snowball_total_interest": float(snowball["total_interest"]),
                        "estimated_interest_saved": float(interest_saved),
                        "avalanche_vs_snowball_saving": float(avalanche_vs_snowball),
                        "avalanche_months": avalanche["months"],
                        "snowball_months": snowball["months"],
                        "baseline_months": baseline["months"],
                        "avalanche_priority_order": avalanche["payoff_order"],
                        "snowball_priority_order": snowball["payoff_order"],
                        "total_outstanding": float(total_outstanding),
                    },
                    potential_risks=[
                        "Simulation assumes constant interest rates and no new borrowing - actual results will differ.",
                        "Prepayment penalties or fixed-rate lock-ins may affect the optimal strategy.",
                        "Snowball can be easier to sustain behaviourally even when avalanche saves more interest.",
                        "This is an estimate, not a guaranteed payoff schedule.",
                    ],
                    suggested_action=(
                        f"Allocate ₹{extra_budget:,.0f}/month extra to the "
                        f"{recommended} priority order"
                        + (
                            f": {', '.join(best['payoff_order'][:3])}."
                            if best["payoff_order"]
                            else "."
                        )
                    ),
                    calculation_trace=(
                        "Monthly simulation: interest = balance x rate/12, minimum EMIs paid, "
                        f"extra ₹{extra_budget:,.0f} directed by {recommended} ordering. "
                        f"Baseline interest ₹{baseline['total_interest']:,.0f} - "
                        f"{recommended} interest ₹{best['total_interest']:,.0f} = "
                        f"₹{interest_saved:,.0f} saved."
                    ),
                    suggested_target_amount=_money(total_outstanding),
                    suggested_monthly_contribution=extra_budget,
                    suggested_duration_months=best["months"] or 12,
                    plan_expected_outcome=(
                        {"monthly_debt_principal": float(extra_budget)} if extra_budget > 0 else {}
                    ),
                )
            )

    # -- 3. Savings Optimisation -----------------------------------------

    def _analyse_savings(self) -> None:
        s = self._s
        if s.income_monthly <= 0:
            return

        target_months = self._target_months()
        monthly_expense_base = self._monthly_expense_base()
        emergency_target = self._emergency_fund_target()
        current_liquid = max(Decimal("0"), s.available_cash)

        if s.emergency_fund_months < target_months:
            needed = _money(max(Decimal("0"), emergency_target - current_liquid))
            build_months = max(1, int(s.emergency_fund_build_months or 12))
            monthly_required = _money(needed / Decimal(build_months)) if needed > 0 else Decimal("0.00")
            months_to_build = (
                (needed / s.savings_monthly).quantize(Decimal("0.1"))
                if s.savings_monthly > 0 and needed > 0
                else Decimal("99")
            )
            self._add(
                Recommendation(
                    id="savings_emergency_fund",
                    category="savings",
                    title=f"Build emergency fund (target: {target_months.normalize()} months of expenses)",
                    reason=(
                        f"You have {float(s.emergency_fund_months):.1f} months of emergency cover. "
                        f"Your target is {target_months.normalize()} months of expenses."
                    ),
                    expected_impact=needed,
                    impact_description=(
                        f"Need ₹{needed:,.0f} more to reach a {target_months.normalize()}-month "
                        f"emergency fund; set aside about ₹{monthly_required:,.0f}/month over "
                        f"{build_months} months."
                    ),
                    priority="high" if s.emergency_fund_months < Decimal("1") else "medium",
                    supporting_figures={
                        "current_cover_months": float(s.emergency_fund_months),
                        "target_months": float(target_months),
                        "emergency_fund_target": float(emergency_target),
                        "current_liquid_cash": float(current_liquid),
                        "shortfall": float(needed),
                        "monthly_requirement": float(monthly_required),
                        "build_months": build_months,
                        "months_to_build_at_current_savings": float(months_to_build),
                    },
                    potential_risks=[
                        "Keeping too much in liquid savings reduces long-term investment returns.",
                        "Monthly requirement assumes no withdrawals from the emergency fund.",
                    ],
                    suggested_action=(
                        "Set aside a fixed monthly amount into a dedicated liquid savings account "
                        "until the target is reached."
                    ),
                    calculation_trace=(
                        f"Target = {target_months.normalize()} x ₹{monthly_expense_base:,.0f} = "
                        f"₹{emergency_target:,.0f}. Available liquid cash: ₹{current_liquid:,.0f}. "
                        f"Shortfall: ₹{needed:,.0f}. Monthly requirement = ₹{needed:,.0f} / "
                        f"{build_months} months = ₹{monthly_required:,.0f}."
                    ),
                    expected_monthly_savings=monthly_required if monthly_required > 0 else None,
                    suggested_target_amount=emergency_target,
                    suggested_monthly_contribution=monthly_required if monthly_required > 0 else None,
                    suggested_duration_months=build_months,
                    plan_expected_outcome=(
                        {
                            "monthly_savings": float(monthly_required),
                            "target_amount": float(emergency_target),
                        }
                        if monthly_required > 0
                        else {"target_amount": float(emergency_target)}
                    ),
                )
            )

        # Available unreserved cash above the emergency fund target.
        unreserved_cash = max(Decimal("0"), s.available_cash - max(Decimal("0"), s.reserved_cash))
        excess_cash = _money(max(Decimal("0"), unreserved_cash - emergency_target))
        if s.emergency_fund_months >= target_months and excess_cash > 0:
            deploy_months = 12
            monthly_deploy = _money(excess_cash / Decimal(deploy_months))
            self._add(
                Recommendation(
                    id="savings_idle_cash",
                    category="investment",
                    title="Unreserved idle cash above emergency fund",
                    reason=(
                        f"You have ₹{unreserved_cash:,.0f} in unreserved liquid cash, which is "
                        f"₹{excess_cash:,.0f} above your ₹{emergency_target:,.0f} emergency fund target."
                    ),
                    expected_impact=excess_cash,
                    impact_description=(
                        f"₹{excess_cash:,.0f} could be deployed gradually (about "
                        f"₹{monthly_deploy:,.0f}/month) toward goals or investments in line with your "
                        "risk profile. Returns are not guaranteed."
                    ),
                    priority="low",
                    supporting_figures={
                        "available_cash": float(s.available_cash),
                        "reserved_cash": float(s.reserved_cash),
                        "available_unreserved_cash": float(unreserved_cash),
                        "emergency_fund_target": float(emergency_target),
                        "idle_cash": float(excess_cash),
                        "illustrative_monthly_deployment": float(monthly_deploy),
                    },
                    potential_risks=[
                        "Ensure this cash is not earmarked for near-term expenses or taxes.",
                        "Investments can lose value; no investment return is guaranteed.",
                    ],
                    suggested_action=(
                        "Confirm near-term cash needs, then consider deploying excess cash in line "
                        "with your risk profile and financial goals."
                    ),
                    calculation_trace=(
                        f"Unreserved cash = ₹{s.available_cash:,.0f} - ₹{s.reserved_cash:,.0f} = "
                        f"₹{unreserved_cash:,.0f}. Excess over emergency target ₹{emergency_target:,.0f} "
                        f"= ₹{excess_cash:,.0f}."
                    ),
                    suggested_target_amount=excess_cash,
                    suggested_monthly_contribution=monthly_deploy,
                    suggested_duration_months=deploy_months,
                    plan_expected_outcome={
                        "monthly_investments": float(monthly_deploy),
                        "target_amount": float(excess_cash),
                    },
                )
            )

    # -- 4. Investment Allocation Analysis -------------------------------

    def _analyse_investments(self) -> None:
        s = self._s
        if not s.asset_allocation:
            return

        total_assets = s.total_assets
        allocation: list[dict] = []
        for item in s.asset_allocation:
            amount = max(Decimal("0"), _d(item.get("amount")))
            pct = _d(item.get("percentage"))
            if pct <= 0 and total_assets > 0:
                pct = self._pct(amount, total_assets)
            allocation.append(
                {
                    "category": str(item.get("category") or "Other"),
                    "amount": amount,
                    "percentage": pct,
                    "liquidity": str(item.get("liquidity") or "illiquid").lower(),
                }
            )

        liquid_pct = sum(
            (a["percentage"] for a in allocation if a["liquidity"] == "liquid"), Decimal("0")
        )
        liquid_pct = min(Decimal("100"), max(Decimal("0"), liquid_pct))
        illiquid_pct = Decimal("100") - liquid_pct

        # Concentration: a single non-cash category dominating the portfolio.
        top = max(allocation, key=lambda a: (a["percentage"], a["amount"]), default=None)
        if (
            top is not None
            and top["category"].strip().lower() not in CASH_LIKE_CATEGORIES
            and top["percentage"] >= Decimal("40")
        ):
            excess_amount = _money(
                max(Decimal("0"), (top["percentage"] - Decimal("40")) / Decimal("100") * total_assets)
            )
            self._add(
                Recommendation(
                    id="inv_concentration",
                    category="investment",
                    title=f"Concentration risk: {top['category']} is {top['percentage']:.1f}% of assets",
                    reason=(
                        f"{top['percentage']:.1f}% of recorded assets are in {top['category']} "
                        f"(₹{top['amount']:,.0f}). Single-category concentration above 40% increases risk."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description=(
                        f"Consider diversifying up to about ₹{excess_amount:,.0f} over time to bring "
                        "this category toward 40% of total assets."
                    ),
                    priority="high" if top["percentage"] >= Decimal("60") else "medium",
                    supporting_figures={
                        "largest_category": top["category"],
                        "largest_category_amount": float(top["amount"]),
                        "largest_category_pct": float(top["percentage"]),
                        "concentration_threshold_pct": 40.0,
                        "amount_above_threshold": float(excess_amount),
                        "total_assets": float(total_assets),
                    },
                    potential_risks=[
                        "Diversification does not guarantee against losses and may trigger capital gains tax.",
                        "Rebalancing should consider transaction costs and your liquidity needs.",
                    ],
                    suggested_action=(
                        f"Review whether {top['category']} exposure matches your goals and risk "
                        "profile before directing new investments to other categories."
                    ),
                    calculation_trace=(
                        f"Largest non-cash category {top['category']} = {top['percentage']:.1f}% of "
                        f"₹{total_assets:,.0f}; threshold = 40%."
                    ),
                )
            )

        non_cash = [
            a for a in allocation if a["category"].strip().lower() not in CASH_LIKE_CATEGORIES
        ]
        distinct_categories = {a["category"].strip().lower() for a in allocation if a["amount"] > 0}
        if non_cash and len(distinct_categories) < 3 and total_assets > 0:
            self._add(
                Recommendation(
                    id="inv_diversification",
                    category="investment",
                    title="Portfolio is concentrated in few asset categories",
                    reason=(
                        f"Your recorded assets span only {len(distinct_categories)} "
                        "categor"
                        + ("y" if len(distinct_categories) == 1 else "ies")
                        + ". Diversifying across more asset types can reduce single-asset risk."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description="A more diversified allocation can reduce volatility; no return is guaranteed.",
                    priority="low",
                    supporting_figures={
                        "category_count": len(distinct_categories),
                        "categories": sorted(distinct_categories),
                        "total_assets": float(total_assets),
                    },
                    potential_risks=[
                        "Over-diversification can add complexity and fees.",
                        "Any change should align with your goals, time horizon and risk tolerance.",
                    ],
                    suggested_action=(
                        "Review whether adding different asset categories fits your goals; avoid "
                        "concentrating new contributions in a single category."
                    ),
                    calculation_trace=(
                        f"Distinct recorded asset categories = {len(distinct_categories)}; "
                        "diversification threshold used = 3 categories."
                    ),
                )
            )

        # Liquidity mismatch.
        if illiquid_pct > Decimal("70") and total_assets > 0:
            self._add(
                Recommendation(
                    id="inv_illiquidity",
                    category="investment",
                    title="High illiquid asset concentration",
                    reason=(
                        f"{illiquid_pct:.1f}% of assets are illiquid. "
                        "This limits financial flexibility in emergencies."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description="Review allocation to ensure adequate liquidity.",
                    priority="medium",
                    supporting_figures={
                        "liquid_pct": float(liquid_pct),
                        "illiquid_pct": float(illiquid_pct),
                        "total_assets": float(total_assets),
                    },
                    potential_risks=[
                        "Liquidating illiquid assets quickly may result in losses.",
                        "Illiquid assets may be difficult to sell during a personal emergency.",
                    ],
                    suggested_action=(
                        "Avoid adding to illiquid assets until the liquid ratio improves to at "
                        "least 30%."
                    ),
                    calculation_trace=f"Illiquid = {illiquid_pct:.1f}% of total recorded assets.",
                )
            )

        # Risk profile vs liquidity.
        if s.risk_label == "Low" and liquid_pct < Decimal("40"):
            self._add(
                Recommendation(
                    id="inv_risk_mismatch",
                    category="investment",
                    title="Low-risk profile but limited liquid assets",
                    reason=(
                        "Your ML risk classification is Low, but your liquid asset ratio is below 40%."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description="Consider shifting some illiquid allocation to more liquid instruments.",
                    priority="low",
                    supporting_figures={
                        "risk_label": s.risk_label,
                        "liquid_pct": float(liquid_pct),
                        "illiquid_pct": float(illiquid_pct),
                    },
                    potential_risks=[
                        "Rebalancing may trigger tax events on capital gains.",
                    ],
                    suggested_action="Review investment vehicles for liquidity characteristics.",
                    calculation_trace=f"Risk: {s.risk_label}. Liquid pct: {liquid_pct:.1f}%.",
                )
            )
        elif s.risk_label == "High" and liquid_pct > Decimal("70") and total_assets > 0:
            self._add(
                Recommendation(
                    id="inv_excess_liquidity",
                    category="investment",
                    title="High risk profile but most assets held in liquid form",
                    reason=(
                        f"Your ML risk classification is High, yet {liquid_pct:.1f}% of assets are liquid. "
                        "Holding most assets in cash-like instruments may not match a long-term growth goal."
                    ),
                    expected_impact=Decimal("0"),
                    impact_description="Review whether the allocation matches your stated risk profile and goals.",
                    priority="low",
                    supporting_figures={
                        "risk_label": s.risk_label,
                        "liquid_pct": float(liquid_pct),
                        "illiquid_pct": float(illiquid_pct),
                    },
                    potential_risks=[
                        "Higher-risk investments can lose money; no return is guaranteed.",
                        "Risk classification is an ML estimate, not personal investment advice.",
                    ],
                    suggested_action=(
                        "Review your goals and risk tolerance before changing allocation; keep an "
                        "emergency buffer in liquid assets."
                    ),
                    calculation_trace=(
                        f"Risk: {s.risk_label}. Liquid pct: {liquid_pct:.1f}% (>70% threshold)."
                    ),
                )
            )

        # Compare asset allocation / savings capacity against user-defined goals.
        goal_recs: list[Recommendation] = []
        today = date.today()
        for goal in s.goals:
            target = max(Decimal("0"), _d(goal.get("target")))
            funded = max(Decimal("0"), _d(goal.get("funded")))
            remaining = _money(max(Decimal("0"), target - funded))
            if target <= 0 or remaining <= 0:
                continue
            raw_target_date = goal.get("target_date")
            target_date: date | None = None
            if isinstance(raw_target_date, date):
                target_date = raw_target_date
            elif raw_target_date:
                try:
                    target_date = date.fromisoformat(str(raw_target_date)[:10])
                except ValueError:
                    target_date = None
            if target_date is not None:
                days_left = (target_date - today).days
                overdue = days_left < 0
                months_left = max(1, int((max(0, days_left) + 29) // 30))
            else:
                overdue = False
                months_left = 12
            required_monthly = _money(remaining / Decimal(months_left))
            completion_pct = self._pct(funded, target)
            annual_capacity = max(Decimal("0"), s.savings_monthly) * 12
            capacity_gap = _money(max(Decimal("0"), required_monthly - max(Decimal("0"), s.savings_monthly)))
            if not overdue and capacity_gap <= 0 and completion_pct >= Decimal("50"):
                continue
            name = str(goal.get("name") or "Goal")
            slug = _slug(name)
            priority: PRIORITY = (
                "high"
                if overdue or required_monthly > s.income_monthly * Decimal("0.25")
                else ("medium" if capacity_gap > 0 else "low")
            )
            goal_recs.append(
                Recommendation(
                    id=f"inv_goal_gap_{slug}",
                    category="investment",
                    title=f"Goal funding gap: {name}",
                    reason=(
                        f"{name} is {completion_pct:.0f}% funded with ₹{remaining:,.0f} remaining. "
                        + (
                            f"The target date {target_date} has passed."
                            if overdue and target_date
                            else f"Reaching it in {months_left} months requires about "
                            f"₹{required_monthly:,.0f}/month."
                        )
                    ),
                    expected_impact=required_monthly,
                    impact_description=(
                        f"Required monthly funding is ₹{required_monthly:,.0f}"
                        + (
                            f", which is ₹{capacity_gap:,.0f} above current monthly savings capacity."
                            if capacity_gap > 0
                            else "."
                        )
                    ),
                    priority=priority,
                    supporting_figures={
                        "goal_id": str(goal.get("id") or ""),
                        "goal_name": name,
                        "target_amount": float(target),
                        "funded_amount": float(funded),
                        "remaining_amount": float(remaining),
                        "completion_pct": float(completion_pct),
                        "target_date": str(target_date) if target_date else None,
                        "months_left": months_left,
                        "required_monthly_contribution": float(required_monthly),
                        "current_monthly_savings": float(max(Decimal("0"), s.savings_monthly)),
                        "capacity_gap": float(capacity_gap),
                        "annual_savings_capacity": float(annual_capacity),
                        "asset_allocation": [
                            {
                                "category": a["category"],
                                "percentage": float(a["percentage"]),
                                "liquidity": a["liquidity"],
                            }
                            for a in allocation
                        ],
                    },
                    potential_risks=[
                        "Investment returns are not guaranteed and can be negative.",
                        "Increasing monthly contributions may strain cash flow - keep an emergency buffer.",
                    ],
                    suggested_action=(
                        f"Review asset allocation against the {name} horizon and set up a monthly "
                        f"contribution of about ₹{required_monthly:,.0f}, or adjust the target date."
                    ),
                    calculation_trace=(
                        f"Remaining = ₹{target:,.0f} - ₹{funded:,.0f} = ₹{remaining:,.0f}. "
                        f"Required monthly = ₹{remaining:,.0f} / {months_left} months = "
                        f"₹{required_monthly:,.0f}."
                    ),
                    expected_monthly_savings=required_monthly,
                    suggested_target_amount=remaining,
                    suggested_monthly_contribution=required_monthly,
                    suggested_duration_months=months_left,
                    plan_expected_outcome={
                        "monthly_savings": float(required_monthly),
                        "target_amount": float(remaining),
                    },
                )
            )
        goal_recs.sort(
            key=lambda r: (
                {"high": 0, "medium": 1, "low": 2}[r.priority],
                -r.expected_impact,
                r.id,
            )
        )
        for rec in goal_recs[:3]:
            self._add(rec)

    # -- 5. Tax Optimisation ---------------------------------------------

    def _analyse_tax(self) -> None:
        s = self._s
        if s.income_monthly <= 0:
            return

        comparison = s.tax_comparison or {}
        estimated_tax = s.estimated_annual_tax
        if estimated_tax <= 0 and comparison.get("estimated_annual_tax") is not None:
            estimated_tax = _d(comparison.get("estimated_annual_tax"))
        tds = s.tds_deducted
        if tds <= 0 and comparison.get("tds_deducted") is not None:
            tds = _d(comparison.get("tds_deducted"))
        recommended_regime = s.recommended_regime
        if (not recommended_regime or recommended_regime == "Unknown") and comparison.get(
            "recommended_regime"
        ):
            recommended_regime = str(comparison["recommended_regime"])
        financial_year = str(comparison.get("financial_year") or "")

        # Underpayment risk - TDS significantly lower than estimated liability.
        if estimated_tax > 0 and tds < estimated_tax * Decimal("0.80"):
            shortfall = _money(estimated_tax - tds)
            self._add(
                Recommendation(
                    id="tax_underpayment_risk",
                    category="tax",
                    title="Potential advance tax shortfall",
                    reason=(
                        f"Estimated tax liability is ₹{estimated_tax:,.0f} but only "
                        f"₹{tds:,.0f} has been deducted as TDS."
                    ),
                    expected_impact=shortfall,
                    impact_description=(
                        f"₹{shortfall:,.0f} may need to be paid as advance tax to avoid interest."
                    ),
                    priority="high",
                    supporting_figures={
                        "estimated_tax": float(estimated_tax),
                        "tds_deducted": float(tds),
                        "shortfall": float(shortfall),
                        "financial_year": financial_year or None,
                    },
                    potential_risks=[
                        "Advance tax deferral attracts interest u/s 234B/234C.",
                        "Estimates depend on actual income and deductions for the full year.",
                    ],
                    suggested_action=(
                        "Consult your CA and pay advance tax before the next due date, or increase "
                        "TDS where possible."
                    ),
                    calculation_trace=(
                        f"Shortfall = ₹{estimated_tax:,.0f} - ₹{tds:,.0f} = ₹{shortfall:,.0f}."
                    ),
                )
            )

        # Regime comparison from Stage 10 tax engine.
        old_tax = comparison.get("old_regime_tax")
        new_tax = comparison.get("new_regime_tax")
        if recommended_regime and recommended_regime != "Unknown":
            saving = _d(comparison.get("tax_saving")) if comparison else Decimal("0")
            if saving <= 0 and old_tax is not None and new_tax is not None:
                saving = max(Decimal("0"), abs(_d(old_tax) - _d(new_tax)))
            saving = _money(saving)
            priority: PRIORITY = "medium" if saving >= Decimal("5000") else "low"
            reason = str(comparison.get("reason") or "").strip()
            if not reason:
                reason = "Based on your income and declared deductions."
            supporting = {
                "recommended_regime": recommended_regime,
                "financial_year": financial_year or None,
                "annual_tax_saving": float(saving),
                "estimated_annual_tax": float(estimated_tax),
                "tds_deducted": float(tds),
            }
            if old_tax is not None:
                supporting["old_regime_tax"] = float(_d(old_tax))
            if new_tax is not None:
                supporting["new_regime_tax"] = float(_d(new_tax))
            if comparison:
                supporting["calculation_note"] = "Deterministic Stage 10 tax engine estimate."
            self._add(
                Recommendation(
                    id="tax_regime",
                    category="tax",
                    title=(
                        f"Tax regime: {recommended_regime.capitalize()} regime saves "
                        f"₹{saving:,.0f}/year"
                        if saving > 0
                        else f"Tax regime: {recommended_regime.capitalize()} regime appears favourable"
                    ),
                    reason=reason,
                    expected_impact=saving,
                    impact_description=(
                        f"Estimated annual tax saving of ₹{saving:,.0f} under the "
                        f"{recommended_regime} regime. Verify with a qualified tax professional."
                    ),
                    priority=priority,
                    supporting_figures=supporting,
                    potential_risks=[
                        "Regime selection rules and irrevocability depend on your filing situation - verify before filing.",
                        "Tax calculations are estimates based on available income and deduction data.",
                    ],
                    suggested_action=(
                        "Use the Tax Centre calculator to verify both regimes with your final figures "
                        "before choosing at filing."
                    ),
                    calculation_trace=(
                        f"Stage 10 tax engine: old regime ₹{_d(old_tax):,.0f}, new regime "
                        f"₹{_d(new_tax):,.0f}; recommended {recommended_regime}; saving ₹{saving:,.0f}."
                        if old_tax is not None and new_tax is not None
                        else "Regime comparison computed deterministically in the Tax Engine."
                    ),
                    expected_monthly_savings=_money(saving / Decimal("12")) if saving > 0 else None,
                    suggested_target_amount=saving if saving > 0 else None,
                    suggested_monthly_contribution=_money(saving / Decimal("12")) if saving > 0 else None,
                    suggested_duration_months=12 if saving > 0 else None,
                    plan_expected_outcome=(
                        {"monthly_savings": float(_money(saving / Decimal("12")))} if saving > 0 else {}
                    ),
                )
            )

        # Potentially eligible deductions and possible tax savings.
        opportunities = comparison.get("deduction_opportunities") if comparison else None
        if not opportunities:
            opportunities = s.tax_deductions
        opportunities = [o for o in (opportunities or []) if _d(o.get("headroom")) > 0]
        total_saving = _money(_d(comparison.get("deduction_savings_estimate")))
        if opportunities:
            total_headroom = _money(sum((_d(o.get("headroom")) for o in opportunities), Decimal("0")))
            if total_saving <= 0:
                total_saving = _money(
                    sum((_d(o.get("potential_tax_saving")) for o in opportunities), Decimal("0"))
                )
        if opportunities and total_headroom > 0 and total_saving > 0:
            names = ", ".join(str(o.get("section") or o.get("name") or "Deduction") for o in opportunities)
            priority = "medium" if total_saving >= Decimal("10000") else "low"
            self._add(
                Recommendation(
                    id="tax_eligible_deductions",
                    category="tax",
                    title="Review potentially eligible tax deductions",
                    reason=(
                        f"Up to ₹{total_headroom:,.0f} of deduction headroom was identified "
                        f"({names}). Under the old regime this could reduce tax by about "
                        f"₹{total_saving:,.0f}/year."
                    ),
                    expected_impact=total_saving,
                    impact_description=(
                        f"Possible annual tax saving of up to ₹{total_saving:,.0f}; eligibility "
                        "depends on your circumstances and chosen regime."
                    ),
                    priority=priority,
                    supporting_figures={
                        "deduction_opportunities": [
                            {
                                "section": str(o.get("section") or ""),
                                "description": str(o.get("description") or ""),
                                "max_limit": float(_d(o.get("max_limit"))),
                                "current_used": float(_d(o.get("current_used"))),
                                "headroom": float(_d(o.get("headroom"))),
                            }
                            for o in opportunities
                        ],
                        "total_headroom": float(total_headroom),
                        "possible_annual_tax_saving": float(total_saving),
                        "deduction_saving_estimate": float(total_saving),
                        "financial_year": financial_year or None,
                    },
                    potential_risks=[
                        "Deduction eligibility, limits and proofs depend on individual circumstances.",
                        "Most Chapter VI-A deductions are not available under the new tax regime.",
                        "This is an estimate, not tax advice - consult a qualified tax professional.",
                    ],
                    suggested_action=(
                        "Review the identified deduction categories, keep supporting proofs, and "
                        "compare old vs new regime before making any tax-saving investments."
                    ),
                    calculation_trace=(
                        f"Stage 10 tax engine re-computed old-regime tax with additional deductions "
                        f"up to available headroom; possible annual saving = ₹{total_saving:,.0f}."
                    ),
                    expected_monthly_savings=(
                        _money(total_saving / Decimal("12")) if total_saving > 0 else None
                    ),
                    suggested_target_amount=total_saving if total_saving > 0 else None,
                    suggested_monthly_contribution=(
                        _money(total_saving / Decimal("12")) if total_saving > 0 else None
                    ),
                    suggested_duration_months=12 if total_saving > 0 else None,
                    plan_expected_outcome=(
                        {"monthly_savings": float(_money(total_saving / Decimal("12")))}
                        if total_saving > 0
                        else {}
                    ),
                )
            )

    # -- Feedback loop: verified outcomes influence prioritisation ------

    def _apply_history_feedback(self) -> None:
        history = self._s.historical_effectiveness or {}
        if not history:
            return
        priority_order = {"high": 0, "medium": 1, "low": 2}
        reverse = {0: "high", 1: "medium", 2: "low"}
        for rec in self._recs:
            stats = (
                history.get(rec.id)
                or history.get(f"category:{rec.category}")
                or history.get(rec.category)
            )
            if not stats:
                continue
            attempts = int(stats.get("attempts") or 0)
            if attempts <= 0:
                continue
            avg = _d(stats.get("average_achievement_pct"))
            achieved = int(stats.get("achieved_count") or 0)
            partially = int(stats.get("partially_achieved_count") or 0)
            not_achieved = int(stats.get("not_achieved_count") or 0)
            insufficient = int(stats.get("insufficient_count") or 0)
            rec.supporting_figures["historical_effectiveness"] = {
                "attempts": attempts,
                "achieved_count": achieved,
                "partially_achieved_count": partially,
                "not_achieved_count": not_achieved,
                "insufficient_count": insufficient,
                "average_achievement_pct": float(avg),
                "last_status": stats.get("last_status"),
                "last_verified_at": stats.get("last_verified_at"),
            }
            if avg < Decimal("50"):
                current = priority_order.get(rec.priority, 1)
                rec.priority = reverse[min(2, current + 1)]  # type: ignore[assignment]
                rec.supporting_figures["historical_feedback"] = "deprioritised_low_achievement"
                rec.potential_risks = [
                    *rec.potential_risks,
                    (
                        f"Previous similar actions averaged {avg:.0f}% verified achievement "
                        f"across {attempts} verification(s); this recommendation has been "
                        "deprioritised."
                    ),
                ]
            elif attempts >= 2 and avg >= Decimal("80"):
                current = priority_order.get(rec.priority, 1)
                rec.priority = reverse[max(0, current - 1)]  # type: ignore[assignment]
                rec.supporting_figures["historical_feedback"] = "promoted_high_achievement"

    # -- Public API ------------------------------------------------------

    def run(self) -> list[Recommendation]:
        self._analyse_expenses()
        self._analyse_debt()
        self._analyse_savings()
        self._analyse_investments()
        self._analyse_tax()
        self._apply_history_feedback()
        priority_order = {"high": 0, "medium": 1, "low": 2}
        self._recs.sort(
            key=lambda r: (
                priority_order.get(r.priority, 9),
                -r.expected_impact,
                r.id,
            )
        )
        return self._recs


def run_optimisation(snapshot: FinancialSnapshot) -> list[Recommendation]:
    return OptimisationEngine(snapshot).run()
