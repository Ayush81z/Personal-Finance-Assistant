"""Extended deterministic tests for Stage 11 optimisation, Stage 12 schemas and Stage 13 verification."""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.modules.optimisation.engine import FinancialSnapshot, run_optimisation
from app.modules.optimisation.schemas import (
    ActionPlanCreate,
    ActionPlanFromRecommendationRequest,
    ActionPlanUpdate,
    OutcomeVerificationRequest,
)
from app.modules.optimisation.service import (
    ATTRIBUTION_NOTE,
    build_tax_context,
    evaluate_action_outcome,
)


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
        asset_allocation=[
            {"category": "Cash", "amount": 200000, "percentage": 100, "liquidity": "liquid"}
        ],
        goals=[],
        estimated_annual_tax=Decimal("0"),
        tds_deducted=Decimal("0"),
        recommended_regime="new",
        risk_label="Low",
        cluster_label="Balanced",
    )
    defaults.update(kwargs)
    return FinancialSnapshot(**defaults)


def _by_id(recs):
    return {r.id: r for r in recs}


class TestStage11ExpandedEngine:
    def test_unnecessary_discretionary_spending_recommendation(self):
        snap = _snapshot(
            discretionary_spending=Decimal("20000"),
            expense_categories=[
                {
                    "category": "Dining",
                    "category_type": "discretionary_expense",
                    "amount": 15000,
                    "previous_amount": 15000,
                },
                {
                    "category": "Shopping",
                    "category_type": "discretionary_expense",
                    "amount": 5000,
                    "previous_amount": 5000,
                },
            ],
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["exp_unnecessary_spending"]
        assert rec.expected_impact == Decimal("4000.00")
        assert rec.supporting_figures["potential_monthly_savings"] == 4000.0
        assert rec.plan_expected_outcome["monthly_savings"] == 4000.0
        assert rec.suggested_target_amount == Decimal("48000.00")

    def test_unusual_category_increase_recommendation(self):
        snap = _snapshot(
            expense_categories=[
                {
                    "category": "Dining",
                    "category_type": "discretionary_expense",
                    "amount": 15000,
                    "previous_amount": 5000,
                }
            ]
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["exp_unusual_dining"]
        assert rec.expected_impact == Decimal("10000.00")
        assert rec.priority == "high"
        assert rec.supporting_figures["increase_pct"] == 200.0
        assert rec.plan_expected_outcome["monthly_expenses"] == 60000.0

    def test_immaterial_category_increase_ignored(self):
        snap = _snapshot(
            expense_categories=[
                {
                    "category": "Coffee",
                    "category_type": "discretionary_expense",
                    "amount": 140,
                    "previous_amount": 100,
                }
            ]
        )
        ids = [r.id for r in run_optimisation(snap)]
        assert "exp_unusual_coffee" not in ids

    def test_emergency_fund_target_and_monthly_requirement(self):
        snap = _snapshot(
            emergency_fund_months=Decimal("1"),
            available_cash=Decimal("70000"),
            expenses_monthly=Decimal("70000"),
            target_emergency_fund_months=Decimal("6"),
            emergency_fund_build_months=12,
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["savings_emergency_fund"]
        assert rec.suggested_target_amount == Decimal("420000.00")
        assert rec.supporting_figures["shortfall"] == 350000.0
        assert rec.supporting_figures["monthly_requirement"] == pytest.approx(29166.67, abs=0.01)
        assert rec.suggested_monthly_contribution == Decimal("29166.67")
        assert rec.suggested_duration_months == 12

    def test_idle_cash_excludes_reserved_cash(self):
        snap = _snapshot(
            available_cash=Decimal("1000000"),
            reserved_cash=Decimal("100000"),
            emergency_fund_months=Decimal("12"),
            expenses_monthly=Decimal("70000"),
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["savings_idle_cash"]
        assert rec.category == "investment"
        assert rec.expected_impact == Decimal("480000.00")

    def test_debt_strategy_comparison_and_interest_savings(self):
        snap = _snapshot(
            active_liabilities=[
                {"name": "Card", "rate_pct": 24, "emi": 10000, "outstanding": 300000},
                {"name": "Car", "rate_pct": 10, "emi": 12000, "outstanding": 500000},
            ],
            total_liabilities=Decimal("800000"),
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["debt_repayment_strategy"]
        figs = rec.supporting_figures
        assert figs["recommended_strategy"] in ("avalanche", "snowball")
        assert figs["estimated_interest_saved"] > 0
        assert "avalanche_total_interest" in figs
        assert "snowball_total_interest" in figs
        assert figs["avalanche_priority_order"] == ["Card", "Car"]

    def test_investment_goal_concentration_and_risk_mismatch(self):
        snap = _snapshot(
            asset_allocation=[
                {"category": "Equity", "amount": 700000, "percentage": 70, "liquidity": "illiquid"},
                {"category": "Cash", "amount": 300000, "percentage": 30, "liquidity": "liquid"},
            ],
            total_assets=Decimal("1000000"),
            risk_label="High",
            goals=[
                {
                    "id": "g1",
                    "name": "Retirement",
                    "target": 1000000,
                    "funded": 100000,
                    "target_date": "2027-12-31",
                }
            ],
        )
        recs = _by_id(run_optimisation(snap))
        assert "inv_concentration" in recs
        assert "inv_goal_gap_retirement" in recs
        assert recs["inv_goal_gap_retirement"].supporting_figures["remaining_amount"] == 900000.0
        # High risk with 30% liquid is not the >70% excess liquidity case.
        assert "inv_excess_liquidity" not in recs

    def test_high_risk_excess_liquidity_recommendation(self):
        snap = _snapshot(
            asset_allocation=[
                {"category": "Cash", "amount": 800000, "percentage": 80, "liquidity": "liquid"},
                {"category": "Equity", "amount": 200000, "percentage": 20, "liquidity": "illiquid"},
            ],
            total_assets=Decimal("1000000"),
            risk_label="High",
        )
        recs = _by_id(run_optimisation(snap))
        assert "inv_excess_liquidity" in recs

    def test_tax_context_and_tax_recommendations(self):
        tax = build_tax_context(
            financial_year="FY2026-27",
            gross_salary_income=2_000_000,
            other_income=0,
            tds_already_deducted=150_000,
        )
        assert tax["recommended_regime"] in ("old", "new")
        assert tax["old_regime_tax"] > 0
        assert tax["new_regime_tax"] > 0
        sections = {o["section"] for o in tax["deduction_opportunities"]}
        assert {"80C", "80D", "80CCD(1B)", "80TTA"}.issubset(sections)
        assert tax["total_deduction_headroom"] == 235000.0
        assert tax["deduction_savings_estimate"] > 0

        snap = _snapshot(
            tax_comparison=tax,
            estimated_annual_tax=Decimal(str(tax["estimated_annual_tax"])),
            tds_deducted=Decimal(str(tax["tds_deducted"])),
            recommended_regime=tax["recommended_regime"],
        )
        recs = _by_id(run_optimisation(snap))
        assert "tax_regime" in recs
        assert "tax_eligible_deductions" in recs
        assert recs["tax_eligible_deductions"].expected_impact > 0

    def test_verified_history_deprioritises_low_achievement(self):
        snap = _snapshot(
            discretionary_spending=Decimal("30000"),
            historical_effectiveness={
                "exp_unnecessary_spending": {
                    "attempts": 2,
                    "achieved_count": 0,
                    "partially_achieved_count": 0,
                    "not_achieved_count": 2,
                    "insufficient_count": 0,
                    "average_achievement_pct": Decimal("20"),
                    "last_status": "not_achieved",
                }
            },
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["exp_unnecessary_spending"]
        assert rec.priority == "medium"
        assert rec.supporting_figures["historical_feedback"] == "deprioritised_low_achievement"
        assert any("deprioritised" in risk for risk in rec.potential_risks)

    def test_verified_history_promotes_consistent_high_achievement(self):
        snap = _snapshot(
            available_cash=Decimal("1000000"),
            emergency_fund_months=Decimal("12"),
            expenses_monthly=Decimal("70000"),
            historical_effectiveness={
                "savings_idle_cash": {
                    "attempts": 2,
                    "achieved_count": 2,
                    "partially_achieved_count": 0,
                    "not_achieved_count": 0,
                    "insufficient_count": 0,
                    "average_achievement_pct": Decimal("90"),
                    "last_status": "achieved",
                }
            },
        )
        recs = _by_id(run_optimisation(snap))
        rec = recs["savings_idle_cash"]
        assert rec.priority == "medium"
        assert rec.supporting_figures["historical_feedback"] == "promoted_high_achievement"


class TestStage12Schemas:
    def test_plan_requires_identity(self):
        with pytest.raises(ValueError):
            ActionPlanCreate()

    def test_plan_from_recommendation_can_rely_on_recommendation_id(self):
        payload = ActionPlanCreate(recommendation_id="savings_emergency_fund")
        assert payload.recommendation_id == "savings_emergency_fund"

    def test_plan_edits_amounts_and_deadlines(self):
        update = ActionPlanUpdate(
            target_amount=Decimal("60000"),
            monthly_contribution=Decimal("5000"),
            duration_months=12,
        )
        data = update.model_dump(exclude_unset=True)
        assert data["target_amount"] == Decimal("60000")
        assert data["duration_months"] == 12

    def test_from_recommendation_schema_defaults(self):
        payload = ActionPlanFromRecommendationRequest(recommendation_id="tax_regime")
        assert payload.target_amount is None
        assert payload.tasks is None


class TestStage13OutcomeEvaluation:
    def test_partially_achieved_example(self):
        result = evaluate_action_outcome(
            expected_outcome={"monthly_savings": 5000},
            actual_metrics={"monthly_savings": Decimal("4000")},
            task_completed=0,
            task_total=0,
            baseline_position={"monthly_savings": 3000},
            transaction_count=10,
        )
        assert result["overall_status"] == "partially_achieved"
        metric = result["metrics"][0]
        assert metric.metric == "Monthly Savings"
        assert metric.difference == Decimal("-1000.00")
        assert metric.achieved is False
        assert metric.achievement_pct == Decimal("80.00")
        assert result["achievement_score"] == Decimal("80.00")
        assert result["financial_improvement"] == Decimal("1000.00")
        assert any("1,000" in reason for reason in result["failure_reasons"])

    def test_achieved_target_with_no_failure_reasons(self):
        result = evaluate_action_outcome(
            expected_outcome={"monthly_savings": 5000},
            actual_metrics={"monthly_savings": Decimal("5200")},
            task_completed=2,
            task_total=2,
            baseline_position={"monthly_savings": 3000},
            transaction_count=8,
        )
        assert result["overall_status"] == "achieved"
        assert result["achievement_score"] == Decimal("100.00")
        assert result["failure_reasons"] == []
        assert all(m.achieved for m in result["metrics"])
        assert result["financial_improvement"] == Decimal("2200.00")

    def test_not_achieved_records_reasons(self):
        result = evaluate_action_outcome(
            expected_outcome={"monthly_savings": 5000},
            actual_metrics={"monthly_savings": Decimal("1000")},
            task_completed=0,
            task_total=0,
            baseline_position={"monthly_savings": 2000},
            transaction_count=5,
        )
        assert result["overall_status"] == "not_achieved"
        assert result["achievement_score"] == Decimal("20.00")
        assert any("below the" in reason for reason in result["failure_reasons"])
        assert any("did not improve" in reason for reason in result["failure_reasons"])

    def test_expenses_metric_lower_is_better(self):
        expected = {"monthly_expenses": 60000}
        met = evaluate_action_outcome(
            expected_outcome=expected,
            actual_metrics={"monthly_expenses": Decimal("55000")},
            task_completed=0,
            task_total=0,
            baseline_position={},
            transaction_count=12,
        )
        assert met["overall_status"] == "achieved"
        assert met["metrics"][0].difference == Decimal("-5000.00")

        missed = evaluate_action_outcome(
            expected_outcome=expected,
            actual_metrics={"monthly_expenses": Decimal("70000")},
            task_completed=0,
            task_total=0,
            baseline_position={},
            transaction_count=12,
        )
        assert missed["metrics"][0].achieved is False
        assert any("exceeded the target" in reason for reason in missed["failure_reasons"])

    def test_task_completion_and_missed_tasks(self):
        partial = evaluate_action_outcome(
            expected_outcome={},
            actual_metrics={},
            task_completed=1,
            task_total=4,
            baseline_position={},
            transaction_count=0,
        )
        assert partial["overall_status"] == "not_achieved"
        assert partial["metrics"][0].metric == "Task Completion"
        assert partial["achievement_score"] == Decimal("25.00")
        assert any("3 of 4 tasks" in reason for reason in partial["failure_reasons"])

        most_done = evaluate_action_outcome(
            expected_outcome={},
            actual_metrics={},
            task_completed=3,
            task_total=4,
            baseline_position={},
            transaction_count=0,
        )
        assert most_done["overall_status"] == "partially_achieved"
        assert most_done["achievement_score"] == Decimal("75.00")

    def test_no_transactions_is_insufficient_data(self):
        result = evaluate_action_outcome(
            expected_outcome={"monthly_savings": 5000},
            actual_metrics={"monthly_savings": Decimal("0")},
            task_completed=0,
            task_total=0,
            baseline_position={"monthly_savings": 3000},
            transaction_count=0,
        )
        assert result["overall_status"] == "insufficient_data"
        assert result["achievement_score"] == Decimal("0.00")
        assert any("No transactions" in reason for reason in result["failure_reasons"])

    def test_no_expected_outcome_or_tasks_is_insufficient_data(self):
        result = evaluate_action_outcome(
            expected_outcome={},
            actual_metrics={},
            task_completed=0,
            task_total=0,
            baseline_position={},
            transaction_count=4,
        )
        assert result["overall_status"] == "insufficient_data"

    def test_investment_and_debt_metrics(self):
        result = evaluate_action_outcome(
            expected_outcome={"monthly_investments": 10000, "monthly_debt_principal": 5000},
            actual_metrics={
                "monthly_investments": Decimal("10000"),
                "monthly_debt_principal": Decimal("3000"),
            },
            task_completed=0,
            task_total=0,
            baseline_position={},
            transaction_count=12,
        )
        metrics = {m.metric: m for m in result["metrics"]}
        assert metrics["Monthly Investments"].achieved is True
        assert metrics["Monthly Debt Principal"].achieved is False
        assert result["overall_status"] == "partially_achieved"

    def test_verification_request_allows_path_plan_id(self):
        body = OutcomeVerificationRequest(
            verification_period_start=__import__("datetime").date(2026, 1, 1),
            verification_period_end=__import__("datetime").date(2026, 1, 31),
        )
        assert body.action_plan_id is None

    def test_attribution_note_does_not_claim_causation(self):
        assert "does not establish" in ATTRIBUTION_NOTE
        assert "caused" in ATTRIBUTION_NOTE
