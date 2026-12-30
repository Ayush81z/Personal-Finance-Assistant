"""Stage 16 - Final integration, financial correctness and security verification.

Runs without a live PostgreSQL database by exercising deterministic engines and
services with controlled fixtures/fake sessions. Live-DB end-to-end flows remain
covered by the existing integration test files when ``DATABASE_URL`` is set.
"""
from __future__ import annotations

import io
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.infrastructure.storage import LocalStorageProvider, StoragePathError
from app.main import create_app
from app.modules.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.finance.schemas import TransactionSummaryResponse
from app.modules.genai.service import GenAiService
from app.modules.genai.tools import (
    APPROVED_TOOL_NAMES,
    SOURCE_TOOL_TITLES,
    ApprovedFinancialToolService,
    DisallowedToolError,
)
from app.modules.intelligence.service import IntelligenceService
from app.modules.ml.classifier import predict_risk
from app.modules.ml.clustering import N_CLUSTERS, predict_cluster
from app.modules.ml.forecaster import MonthlyRecord, forecast_series
from app.modules.optimisation.engine import (
    FinancialSnapshot,
    run_optimisation,
    simulate_debt_payoff,
)
from app.modules.optimisation.service import evaluate_action_outcome
from app.modules.tax.calculator import calculate_tax, compare_regimes
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def _settings(**overrides) -> Settings:
    values = {
        "DATABASE_URL": "",
        "JWT_SECRET_KEY": "s" * 48,
    }
    values.update(overrides)
    return Settings(**values)


# ---------------------------------------------------------------------------
# Integration surface & security
# ---------------------------------------------------------------------------


def test_app_health_and_openapi_cover_all_fifteen_functional_areas():
    app = create_app()
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200

    paths = set(app.openapi()["paths"])
    required_route_groups = {
        "auth": ["/api/v1/auth/register", "/api/v1/auth/login"],
        "accounts": ["/api/v1/accounts"],
        "transactions": ["/api/v1/transactions", "/api/v1/transactions/summary"],
        "documents": [
            "/api/v1/documents",
            "/api/v1/documents/{document_id}/preview-import",
            "/api/v1/documents/{document_id}/confirm-import",
        ],
        "etl": ["/api/v1/analytics/monthly", "/api/v1/analytics/refresh"],
        "digital_twin": ["/api/v1/financial-twin/state"],
        "ml_classification": ["/api/v1/ml/insights", "/api/v1/ml/classify/risk"],
        "forecasting": ["/api/v1/ml/forecast"],
        "clustering": ["/api/v1/ml/cluster"],
        "tax": ["/api/v1/tax/calculate", "/api/v1/tax/compare"],
        "optimisation": ["/api/v1/recommendations"],
        "action_plans": [
            "/api/v1/action-plans",
            "/api/v1/action-plans/from-recommendation",
        ],
        "outcome_verification": [
            "/api/v1/outcome-verifications",
            "/api/v1/action-plans/{plan_id}/verify",
        ],
        "genai": [
            "/api/v1/ai/status",
            "/api/v1/ai/conversations",
            "/api/v1/ai/conversations/{conversation_id}/messages",
            "/api/v1/ai/conversations/{conversation_id}/actions/approve",
        ],
    }
    for area, expected_paths in required_route_groups.items():
        for path in expected_paths:
            assert path in paths, f"{area} route missing: {path}"

    # Deployment (15th area) is verified in test_stage15_deployment.py; ensure
    # the checked-in deployment artifacts exist alongside the live routes.
    for artifact in (
        ROOT / ".github/workflows/ci-cd.yml",
        ROOT / "docs/azure-deployment.md",
        ROOT / "docs/architecture-diagram.md",
        ROOT / "docs/demonstration-guide.md",
    ):
        assert artifact.is_file(), f"Missing presentation/deployment artifact: {artifact}"


def test_protected_endpoints_reject_missing_or_invalid_token():
    from app.db.session import get_db

    app = create_app()

    def _fake_db():
        yield None

    # Override the DB dependency so the auth guard itself is tested without a
    # configured PostgreSQL instance.
    app.dependency_overrides[get_db] = _fake_db
    app.dependency_overrides[get_settings] = lambda: _settings()
    client = TestClient(app)
    protected = [
        "/api/v1/auth/me",
        "/api/v1/accounts",
        "/api/v1/transactions",
        "/api/v1/documents",
        "/api/v1/financial-twin/state",
        "/api/v1/ml/insights",
        "/api/v1/ml/forecast",
        "/api/v1/recommendations",
        "/api/v1/action-plans",
        "/api/v1/outcome-verifications",
        "/api/v1/ai/status",
        "/api/v1/ai/conversations",
    ]
    for path in protected:
        missing = client.get(path)
        assert missing.status_code == 401, (path, missing.status_code, missing.text)
        invalid = client.get(path, headers={"Authorization": "Bearer invalid.token.value"})
        assert invalid.status_code == 401, (path, invalid.status_code, invalid.text)


def test_password_hashing_and_jwt_roundtrip_with_tamper_rejection():
    hashed = hash_password("Correct-Horse-Battery-Staple-2026!")
    assert hashed != "Correct-Horse-Battery-Staple-2026!"
    assert verify_password("Correct-Horse-Battery-Staple-2026!", hashed)
    assert not verify_password("wrong-password", hashed)

    settings = _settings()
    user_id = uuid4()
    token = create_access_token(user_id, settings)
    payload = decode_access_token(token, settings)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"
    assert payload["iss"] == settings.jwt_issuer
    assert payload["aud"] == settings.jwt_audience

    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    with pytest.raises(AppException):
        decode_access_token(tampered, settings)


def test_ai_status_without_key_is_disabled_and_never_returns_secret():
    service = GenAiService(None, _settings())
    status = service.get_status()
    assert status.configured is False
    assert status.selected_model is None
    assert status.detail and "GROQ_API_KEY" in status.detail


def test_ai_tool_allowlist_is_read_only_plus_non_mutating_proposal():
    assert frozenset(SOURCE_TOOL_TITLES) == APPROVED_TOOL_NAMES
    forbidden_substrings = (
        "create",
        "update",
        "delete",
        "execute",
        "transfer",
        "pay",
        "withdraw",
        "invest",
    )
    for name in APPROVED_TOOL_NAMES:
        assert name.startswith(("get_", "propose_")), name
        assert not any(word in name for word in forbidden_substrings), name
    assert "propose_action_plan" in APPROVED_TOOL_NAMES

    tools = ApprovedFinancialToolService(None, uuid4())
    with pytest.raises(DisallowedToolError):
        tools.execute("delete_transaction", {})
    with pytest.raises(DisallowedToolError):
        tools.execute("execute_transfer", {})


def test_no_real_secrets_committed_in_source_or_client_artifacts():
    secret_pattern = re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")
    scan_roots = [
        ROOT / "backend/app",
        ROOT / "backend/tests",
        ROOT / "frontend/src",
        ROOT / "frontend/public",
        ROOT / "docs",
        ROOT / ".github",
    ]
    for root in scan_roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf", ".joblib"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert not secret_pattern.search(text), f"Potential Groq key committed in {path}"

    # Client code must never read server secrets through Vite/env variables.
    for path in (ROOT / "frontend/src").rglob("*"):
        if path.suffix not in {".ts", ".tsx", ".js", ".jsx"}:
            continue
        text = path.read_text(encoding="utf-8")
        assert not re.search(
            r"(VITE_|import\.meta\.env\.)[A-Z0-9_]*(GROQ|JWT|DATABASE|SECRET)", text
        ), path
        assert "JWT_SECRET_KEY" not in text
        assert "DATABASE_URL" not in text


# ---------------------------------------------------------------------------
# Controlled portfolio - Digital Twin arithmetic
# ---------------------------------------------------------------------------


def _fake_intelligence_service(accounts, assets, liabilities, reserved_total=0):
    service = object.__new__(IntelligenceService)

    class _Session:
        def scalars(self, _stmt):
            return list(accounts)

        def scalar(self, _stmt):
            # Called once for goal allocations and once for tax allocations.
            return Decimal(reserved_total) / 2

    account_responses = {
        "Savings": SimpleNamespace(
            account_name="Savings",
            account_type="savings",
            calculated_balance=Decimal("250000.00"),
            recorded_balance=Decimal("250000.00"),
        ),
        "Investment": SimpleNamespace(
            account_name="Investment",
            account_type="investment",
            calculated_balance=Decimal("100000.00"),
            recorded_balance=Decimal("100000.00"),
        ),
        "Credit Card": SimpleNamespace(
            account_name="Credit Card",
            account_type="credit_card",
            calculated_balance=Decimal("-25000.00"),
            recorded_balance=Decimal("-25000.00"),
        ),
    }
    asset_responses = {
        "Equity": SimpleNamespace(
            asset_name="Equity",
            asset_type="real_estate",
            linked_account_id=None,
            current_effective_value=Decimal("500000.00"),
        )
    }
    liability_responses = {
        "Home Loan": SimpleNamespace(
            liability_name="Home Loan",
            linked_account_id=None,
            current_outstanding_principal=Decimal("300000.00"),
        )
    }

    service._session = _Session()
    service._finance_svc = SimpleNamespace(
        _to_account_response=lambda _uid, account: account_responses[account],
        _to_account_responses_batch=lambda _uid, accts: [account_responses[a] for a in accts],
    )
    service._twin_repo = SimpleNamespace(
        list_assets=lambda _uid, offset=0, limit=500: ([a for a in assets], len(assets)),
        list_liabilities=lambda _uid, offset=0, limit=500: (
            [liability for liability in liabilities],
            len(liabilities),
        ),
    )
    service._twin_svc = SimpleNamespace(
        _to_asset_response=lambda _uid, asset: asset_responses[asset],
        _to_asset_responses_batch=lambda _uid, asts: [asset_responses[a] for a in asts],
        _to_liability_response=lambda _uid, liability: liability_responses[liability],
        _to_liability_responses_batch=lambda _uid, liabs: [liability_responses[li] for li in liabs],
    )
    return service


def test_controlled_portfolio_net_worth_and_liquidity():
    service = _fake_intelligence_service(
        accounts=["Savings", "Investment", "Credit Card"],
        assets=["Equity"],
        liabilities=["Home Loan"],
        reserved_total=0,
    )
    totals = service._compute_position_totals(uuid4())

    assert totals["total_assets"] == Decimal("850000.00")
    assert totals["total_liabilities"] == Decimal("325000.00")
    assert totals["net_worth"] == Decimal("525000.00")
    assert totals["liquid_assets"] == Decimal("350000.00")
    assert totals["illiquid_assets"] == Decimal("500000.00")
    # Available cash excludes the investment account balance; only cash-type
    # accounts (savings) count as cash.
    assert totals["available_cash"] == Decimal("250000.00")

    # Goal / tax reserve allocations reduce available cash without changing assets.
    reserved = _fake_intelligence_service(
        accounts=["Savings", "Investment", "Credit Card"],
        assets=["Equity"],
        liabilities=["Home Loan"],
        reserved_total=Decimal("100000.00"),
    )
    totals_reserved = reserved._compute_position_totals(uuid4())
    assert totals_reserved["reserved_cash"] == Decimal("100000.00")
    assert totals_reserved["available_cash"] == Decimal("150000.00")
    assert totals_reserved["net_worth"] == totals["net_worth"]


def test_controlled_portfolio_monthly_surplus_and_savings_rate():
    service = object.__new__(IntelligenceService)

    class _Result:
        def all(self):
            return []

    class _Session:
        def execute(self, _stmt):
            return _Result()

    summary = TransactionSummaryResponse(
        received_income=Decimal("100000.00"),
        consumption_expenditure=Decimal("60000.00"),
        interest_expenditure=Decimal("5000.00"),
        investment_contributions=Decimal("10000.00"),
        investment_withdrawals=Decimal("0.00"),
        credit_card_repayments=Decimal("0.00"),
        debt_principal_repayments=Decimal("5000.00"),
        internal_transfers=Decimal("0.00"),
        refunds=Decimal("0.00"),
        net_cash_movement=Decimal("35000.00"),
        transaction_count=12,
    )

    service._session = _Session()
    service._finance_svc = SimpleNamespace(get_transactions_summary=lambda *a, **k: summary)

    result = service.get_cashflow_summary(
        uuid4(),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
    )
    assert result.savings_amount == Decimal("35000.00")
    assert result.savings_rate == Decimal("35.00")
    assert result.received_income == Decimal("100000.00")
    assert result.consumption_expenditure == Decimal("60000.00")


# ---------------------------------------------------------------------------
# Deterministic financial engines
# ---------------------------------------------------------------------------


def test_debt_payoff_is_deterministic_and_avalanche_beats_snowball_interest():
    # Highest-rate debt (Card, 24%) has the larger balance, so avalanche targets
    # Card first while snowball targets the smaller Car balance first.
    liabilities = [
        {"name": "Card", "rate_pct": 24, "emi": 15000, "outstanding": 500000},
        {"name": "Car", "rate_pct": 10, "emi": 12000, "outstanding": 300000},
    ]
    avalanche_a = simulate_debt_payoff(
        liabilities, extra_monthly_payment=Decimal("5000"), strategy="avalanche"
    )
    avalanche_b = simulate_debt_payoff(
        liabilities, extra_monthly_payment=Decimal("5000"), strategy="avalanche"
    )
    snowball = simulate_debt_payoff(
        liabilities, extra_monthly_payment=Decimal("5000"), strategy="snowball"
    )
    accelerated = simulate_debt_payoff(
        liabilities, extra_monthly_payment=Decimal("10000"), strategy="avalanche"
    )

    assert avalanche_a == avalanche_b
    assert avalanche_a["paid_off"] is True
    assert snowball["paid_off"] is True
    assert avalanche_a["strategy"] == "avalanche"
    assert snowball["strategy"] == "snowball"
    assert avalanche_a["total_interest"] < snowball["total_interest"]
    assert accelerated["total_interest"] < avalanche_a["total_interest"]
    assert accelerated["months"] < avalanche_a["months"]
    for run in (avalanche_a, snowball, accelerated):
        assert run["total_paid"] == pytest.approx(
            Decimal("800000.00") + run["total_interest"], abs=Decimal("0.05")
        )


def test_tax_calculation_bounds_cess_and_regime_comparison():
    zero = calculate_tax("FY2026-27", "new", 775_000, 0, 0, 0, {})
    assert zero.taxable_income == 700_000.0
    assert zero.total_tax_liability == 0.0

    estimated = calculate_tax("FY2026-27", "new", 1_200_000, 0, 0, 0, {})
    assert estimated.taxable_income == 1_125_000.0
    assert estimated.total_tax_liability > 0
    assert estimated.health_education_cess == pytest.approx(
        round(estimated.tax_after_rebate * 4 / 100, 2), abs=1.0
    )
    assert estimated.is_estimate is True

    with_tds = calculate_tax("FY2026-27", "new", 1_200_000, 0, 50_000, 0, {})
    assert with_tds.net_tax_payable == pytest.approx(
        estimated.total_tax_liability - 50_000, abs=1.0
    )

    old, new, recommended, savings, reason = compare_regimes(
        "FY2026-27", 1_200_000, 0, 0, 0, {}
    )
    assert old.regime == "old" and new.regime == "new"
    assert recommended in {"old", "new"}
    assert savings >= 0
    assert len(reason) > 10


def test_forecast_tracks_linear_expenditure_trend():
    records = []
    year, month = 2024, 1
    for i in range(24):
        records.append(
            MonthlyRecord(
                month_key=f"{year:04d}-{month:02d}",
                income=120_000 + i * 500,
                expenditure=50_000 + i * 1_000,
                savings=(120_000 + i * 500) - (50_000 + i * 1_000),
            )
        )
        month += 1
        if month > 12:
            month = 1
            year += 1

    result = forecast_series(records, "expenses", horizon_months=3)
    assert result.insufficient_data is False
    assert len(result.points) == 3
    expected_next = 50_000 + 24 * 1_000
    assert result.points[0].predicted == pytest.approx(expected_next, rel=0.05)
    for point in result.points:
        assert point.lower_bound <= point.predicted <= point.upper_bound
    assert result.mae >= 0 and result.rmse >= 0
    assert result.model_used in {"LinearRegression", "RandomForest", "GradientBoosting"}

    short = forecast_series(records[:2], "expenses", horizon_months=3)
    assert short.insufficient_data is True
    assert short.points == []


def test_ml_risk_classification_and_behaviour_clustering_are_deterministic():
    risk = predict_risk(
        income_monthly=200_000,
        expenses_monthly=60_000,
        savings_rate_pct=70.0,
        dti_ratio_pct=5.0,
        emergency_fund_months=18.0,
        total_liabilities=50_000,
        net_worth=3_000_000,
        num_active_liabilities=0,
    )
    assert risk.risk_label == "Low"
    assert sum(risk.probabilities.values()) == pytest.approx(1.0, abs=1e-4)
    assert len(risk.feature_contributions) == 8

    cluster = predict_cluster(
        savings_rate_pct=42.0,
        expense_ratio_pct=50.0,
        dti_ratio_pct=5.0,
        emergency_fund_months=18.0,
        net_worth_to_income=3.0,
        num_active_liabilities=0,
    )
    assert cluster.label == "Savings-Oriented"
    assert 0 <= cluster.cluster_id < N_CLUSTERS
    assert len(cluster.all_profiles) == N_CLUSTERS
    assert cluster.improvement_areas


def test_optimisation_recommendations_match_controlled_calculations():
    snapshot = FinancialSnapshot(
        income_monthly=Decimal("100000"),
        expenses_monthly=Decimal("70000"),
        savings_monthly=Decimal("30000"),
        savings_rate_pct=Decimal("30"),
        available_cash=Decimal("70000"),
        reserved_cash=Decimal("0"),
        liquid_assets=Decimal("70000"),
        total_liabilities=Decimal("800000"),
        active_liabilities=[
            {"name": "Card", "rate_pct": 24, "emi": 10000, "outstanding": 300000},
            {"name": "Car", "rate_pct": 10, "emi": 12000, "outstanding": 500000},
        ],
        dti_ratio_pct=Decimal("30"),
        emergency_fund_months=Decimal("1"),
        target_emergency_fund_months=Decimal("6"),
        emergency_fund_build_months=12,
        net_worth=Decimal("500000"),
        total_assets=Decimal("1300000"),
        asset_allocation=[
            {"category": "Cash", "amount": 70000, "percentage": 100, "liquidity": "liquid"}
        ],
        goals=[],
        estimated_annual_tax=Decimal("0"),
        tds_deducted=Decimal("0"),
        recommended_regime="new",
        risk_label="Moderate",
        cluster_label="Balanced",
    )
    recs = {rec.id: rec for rec in run_optimisation(snapshot)}

    emergency = recs["savings_emergency_fund"]
    assert emergency.suggested_target_amount == Decimal("420000.00")
    assert emergency.supporting_figures["shortfall"] == 350000.0
    assert emergency.supporting_figures["monthly_requirement"] == pytest.approx(
        29166.67, abs=0.01
    )
    assert emergency.suggested_monthly_contribution == Decimal("29166.67")

    debt = recs["debt_repayment_strategy"]
    assert debt.supporting_figures["recommended_strategy"] in {"avalanche", "snowball"}
    assert debt.supporting_figures["avalanche_priority_order"] == ["Card", "Car"]
    assert debt.supporting_figures["estimated_interest_saved"] > 0

    # Running the engine twice on identical inputs is deterministic.
    recs_second = {rec.id: rec for rec in run_optimisation(snapshot)}
    assert set(recs) == set(recs_second)
    assert recs_second["savings_emergency_fund"].suggested_target_amount == (
        emergency.suggested_target_amount
    )


def test_outcome_verification_compares_expected_actual_and_baseline():
    partial = evaluate_action_outcome(
        expected_outcome={"monthly_savings": 5000},
        actual_metrics={"monthly_savings": Decimal("4000")},
        task_completed=0,
        task_total=0,
        baseline_position={"monthly_savings": 3000},
        transaction_count=10,
    )
    assert partial["overall_status"] == "partially_achieved"
    assert partial["metrics"][0].difference == Decimal("-1000.00")
    assert partial["metrics"][0].achievement_pct == Decimal("80.00")
    assert partial["achievement_score"] == Decimal("80.00")
    assert partial["financial_improvement"] == Decimal("1000.00")
    assert partial["failure_reasons"]

    achieved = evaluate_action_outcome(
        expected_outcome={"monthly_savings": 5000},
        actual_metrics={"monthly_savings": Decimal("5200")},
        task_completed=2,
        task_total=2,
        baseline_position={"monthly_savings": 3000},
        transaction_count=8,
    )
    assert achieved["overall_status"] == "achieved"
    assert achieved["achievement_score"] == Decimal("100.00")
    assert achieved["failure_reasons"] == []
    assert achieved["financial_improvement"] == Decimal("2200.00")


# ---------------------------------------------------------------------------
# Document storage & ETL surface
# ---------------------------------------------------------------------------


def test_document_storage_and_import_inference(tmp_path: Path):
    storage = LocalStorageProvider(tmp_path)
    with pytest.raises(StoragePathError):
        storage.store_file("../escape.pdf", io.BytesIO(b"%PDF-1.4"), max_bytes=1024)

    meta = storage.store_file(
        "raw/user/doc/original.pdf", io.BytesIO(b"%PDF-1.4 controlled"), max_bytes=1024
    )
    assert meta.size_bytes == len(b"%PDF-1.4 controlled")
    assert storage.exists("raw/user/doc/original.pdf")

    from app.modules.documents.simple_import import _infer_txn_type

    assert _infer_txn_type("bank_statement", "credit", "Monthly Salary") == "income"
    assert _infer_txn_type("bank_statement", "debit", "Groceries") == "essential_expense"
    assert _infer_txn_type("credit_card_statement", "debit", "Card purchase") == (
        "discretionary_expense"
    )
    assert _infer_txn_type("investment_statement", "debit", "SIP") == "investment_allocation"
    assert _infer_txn_type("bank_statement", "debit", "Self transfer") == "internal_transfer"


def test_pyspark_etl_job_surface_is_importable():
    pytest.importorskip("pyspark")
    from app.modules.etl.analytics_job import (
        TXN_ANALYTICS_SCHEMA,
        run_monthly_analytics_etl,
    )

    assert callable(run_monthly_analytics_etl)
    field_names = set(TXN_ANALYTICS_SCHEMA.fieldNames())
    assert {
        "user_id",
        "transaction_date",
        "direction",
        "transaction_type",
        "amount",
        "category_name",
    }.issubset(field_names)
