"""Stage 11 — Optimisation Engine unit tests (no DB required)."""
from __future__ import annotations

from decimal import Decimal
import pytest
from app.modules.optimisation.engine import FinancialSnapshot, OptimisationEngine, run_optimisation


def _snapshot(**kwargs) -> FinancialSnapshot:
    defaults = dict(
        income_monthly=Decimal("100000"),
        expenses_monthly=Decimal("70000"),
        savings_monthly=Decimal("30000"),
        savings_rate_pct=Decimal("30"),
        available_cash=Decimal("200000"),
        reserved_cash=Decimal("50000"),
        liquid_assets=Decimal("200000"),
        total_liabilities=Decimal("0"),
        active_liabilities=[],
        dti_ratio_pct=Decimal("0"),
        emergency_fund_months=Decimal("6"),
        net_worth=Decimal("1000000"),
        total_assets=Decimal("1000000"),
        asset_allocation=[{"category": "Cash", "amount": 200000, "percentage": 100, "liquidity": "liquid"}],
        goals=[],
        estimated_annual_tax=Decimal("0"),
        tds_deducted=Decimal("0"),
        recommended_regime="new",
        risk_label="Low",
        cluster_label="Balanced",
    )
    defaults.update(kwargs)
    return FinancialSnapshot(**defaults)


class TestExpenseAnalysis:
    def test_low_savings_rate_generates_recommendation(self):
        s = _snapshot(savings_rate_pct=Decimal("5"), savings_monthly=Decimal("5000"))
        recs = run_optimisation(s)
        ids = [r.id for r in recs]
        assert "exp_savings_gap" in ids

    def test_adequate_savings_rate_no_gap_rec(self):
        s = _snapshot(savings_rate_pct=Decimal("30"), savings_monthly=Decimal("30000"))
        recs = run_optimisation(s)
        ids = [r.id for r in recs]
        assert "exp_savings_gap" not in ids

    def test_deficit_generates_high_priority(self):
        s = _snapshot(
            income_monthly=Decimal("50000"),
            expenses_monthly=Decimal("70000"),
            savings_monthly=Decimal("-20000"),
            savings_rate_pct=Decimal("-40"),
        )
        recs = run_optimisation(s)
        deficit_rec = next((r for r in recs if r.id == "exp_deficit"), None)
        assert deficit_rec is not None
        assert deficit_rec.priority == "high"

    def test_forecast_spike_generates_recommendation(self):
        s = _snapshot(
            forecasted_expenses_next_month=Decimal("85000"),
            expenses_monthly=Decimal("70000"),
        )
        recs = run_optimisation(s)
        ids = [r.id for r in recs]
        assert "exp_forecast_spike" in ids

    def test_no_forecast_no_spike_rec(self):
        s = _snapshot(forecasted_expenses_next_month=None)
        recs = run_optimisation(s)
        assert all(r.id != "exp_forecast_spike" for r in recs)


class TestDebtAnalysis:
    def test_high_dti_generates_recommendation(self):
        s = _snapshot(
            dti_ratio_pct=Decimal("55"),
            active_liabilities=[{"name": "Home Loan", "rate_pct": 8.5, "emi": 55000, "outstanding": 5000000}],
        )
        recs = run_optimisation(s)
        assert any(r.id == "debt_high_dti" for r in recs)

    def test_high_interest_loan_generates_recommendation(self):
        s = _snapshot(
            active_liabilities=[{"name": "Personal Loan", "rate_pct": 20.0, "emi": 10000, "outstanding": 500000}],
        )
        recs = run_optimisation(s)
        assert any(r.id == "debt_high_interest" for r in recs)

    def test_low_interest_loan_no_high_interest_rec(self):
        s = _snapshot(
            active_liabilities=[{"name": "Home Loan", "rate_pct": 7.5, "emi": 20000, "outstanding": 2000000}],
        )
        recs = run_optimisation(s)
        assert not any(r.id == "debt_high_interest" for r in recs)

    def test_no_liabilities_no_debt_recs(self):
        s = _snapshot(active_liabilities=[])
        recs = run_optimisation(s)
        assert not any(r.category == "debt" for r in recs)


class TestSavingsAnalysis:
    def test_low_emergency_fund_generates_recommendation(self):
        s = _snapshot(
            emergency_fund_months=Decimal("1"),
            available_cash=Decimal("70000"),
        )
        recs = run_optimisation(s)
        assert any(r.id == "savings_emergency_fund" for r in recs)

    def test_adequate_emergency_fund_no_rec(self):
        s = _snapshot(emergency_fund_months=Decimal("8"))
        recs = run_optimisation(s)
        assert not any(r.id == "savings_emergency_fund" for r in recs)

    def test_idle_cash_generates_recommendation(self):
        s = _snapshot(
            available_cash=Decimal("1000000"),
            emergency_fund_months=Decimal("12"),
            expenses_monthly=Decimal("70000"),
        )
        recs = run_optimisation(s)
        assert any(r.id == "savings_idle_cash" for r in recs)


class TestInvestmentAnalysis:
    def test_high_illiquid_generates_recommendation(self):
        s = _snapshot(
            asset_allocation=[
                {"category": "Real Estate", "amount": 8000000, "percentage": 80, "liquidity": "illiquid"},
                {"category": "Cash", "amount": 2000000, "percentage": 20, "liquidity": "liquid"},
            ],
            total_assets=Decimal("10000000"),
        )
        recs = run_optimisation(s)
        assert any(r.id == "inv_illiquidity" for r in recs)

    def test_all_liquid_no_illiquidity_rec(self):
        s = _snapshot(
            asset_allocation=[
                {"category": "Cash", "amount": 1000000, "percentage": 100, "liquidity": "liquid"},
            ],
        )
        recs = run_optimisation(s)
        assert not any(r.id == "inv_illiquidity" for r in recs)


class TestTaxAnalysis:
    def test_tds_shortfall_generates_recommendation(self):
        s = _snapshot(
            estimated_annual_tax=Decimal("200000"),
            tds_deducted=Decimal("50000"),  # less than 80% of 200k
        )
        recs = run_optimisation(s)
        assert any(r.id == "tax_underpayment_risk" for r in recs)

    def test_adequate_tds_no_shortfall_rec(self):
        s = _snapshot(
            estimated_annual_tax=Decimal("100000"),
            tds_deducted=Decimal("95000"),
        )
        recs = run_optimisation(s)
        assert not any(r.id == "tax_underpayment_risk" for r in recs)


class TestPriorityOrdering:
    def test_high_priority_before_low(self):
        s = _snapshot(
            savings_rate_pct=Decimal("5"),
            savings_monthly=Decimal("5000"),
            emergency_fund_months=Decimal("0.5"),
            available_cash=Decimal("30000"),
            dti_ratio_pct=Decimal("55"),
            active_liabilities=[{"name": "Loan", "rate_pct": 20, "emi": 10000, "outstanding": 300000}],
        )
        recs = run_optimisation(s)
        priority_order = {"high": 0, "medium": 1, "low": 2}
        priorities = [priority_order[r.priority] for r in recs]
        assert priorities == sorted(priorities)

    def test_calculation_trace_non_empty(self):
        s = _snapshot(savings_rate_pct=Decimal("5"), savings_monthly=Decimal("5000"))
        recs = run_optimisation(s)
        for r in recs:
            assert len(r.calculation_trace) > 0
