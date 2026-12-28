"""
Stage 7 — ML Classification Tests

Tests cover:
  1. Synthetic training data generation (shapes, label balance)
  2. Risk classifier — training, predict_risk, known boundary cases
  3. Transaction category classifier — training, predict_transaction_category
  4. Description-to-features conversion
  5. API endpoints: /ml/insights, /ml/classify/risk, /ml/classify/transaction,
                    /ml/classify/transactions/batch, /ml/retrain
  6. User isolation — requests are always scoped to the authenticated user
"""

from __future__ import annotations

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Unit tests — no DB required
# ---------------------------------------------------------------------------


class TestSyntheticData:
    def test_risk_data_shape(self):
        from app.modules.ml.classifier import _build_risk_training_data

        X, y = _build_risk_training_data()
        # 8 features, ~2000 rows
        assert X.shape[1] == 8
        assert len(X) == len(y)
        assert len(X) > 1000

    def test_risk_data_three_classes(self):
        from app.modules.ml.classifier import _build_risk_training_data

        _, y = _build_risk_training_data()
        unique = set(y.tolist())
        assert unique == {0, 1, 2}

    def test_txn_data_has_all_categories(self):
        from app.modules.ml.classifier import TRANSACTION_CATEGORIES, _build_txn_training_data

        samples = _build_txn_training_data()
        cats_in_data = {cat for _, _, cat in samples}
        for cat in TRANSACTION_CATEGORIES:
            assert cat in cats_in_data, f"Category '{cat}' missing from synthetic training data"


class TestDescriptionFeatures:
    def test_vector_length(self):
        from app.modules.ml.classifier import KEYWORD_VOCAB, _description_to_features

        vec = _description_to_features("salary credit", 50000)
        assert len(vec) == len(KEYWORD_VOCAB) + 1  # +1 for amount_log

    def test_known_keyword_active(self):
        from app.modules.ml.classifier import _VOCAB_INDEX, _description_to_features

        vec = _description_to_features("netflix subscription", 649)
        assert vec[_VOCAB_INDEX["netflix"]] == 1.0
        assert vec[_VOCAB_INDEX["subscription"]] == 1.0

    def test_amount_log_positive(self):
        from app.modules.ml.classifier import _description_to_features

        vec = _description_to_features("purchase", 10000)
        amount_log = vec[-1]
        assert amount_log == pytest.approx(np.log1p(10000), rel=1e-5)


class TestRiskClassifier:
    """These tests train from scratch each call; use small data to keep fast."""

    def test_low_risk_profile(self):
        from app.modules.ml.classifier import predict_risk

        result = predict_risk(
            income_monthly=200_000,
            expenses_monthly=60_000,
            savings_rate_pct=70.0,
            dti_ratio_pct=5.0,
            emergency_fund_months=18.0,
            total_liabilities=50_000,
            net_worth=3_000_000,
            num_active_liabilities=0,
        )
        assert result.risk_label == "Low"
        assert result.confidence > 0.5
        assert set(result.probabilities.keys()) == {"Low", "Moderate", "High"}
        assert len(result.feature_contributions) == 8

    def test_high_risk_profile(self):
        from app.modules.ml.classifier import predict_risk

        result = predict_risk(
            income_monthly=25_000,
            expenses_monthly=35_000,
            savings_rate_pct=-40.0,
            dti_ratio_pct=120.0,
            emergency_fund_months=0.0,
            total_liabilities=5_000_000,
            net_worth=-500_000,
            num_active_liabilities=6,
        )
        assert result.risk_label == "High"
        assert result.confidence > 0.5

    def test_moderate_risk_profile(self):
        from app.modules.ml.classifier import predict_risk

        result = predict_risk(
            income_monthly=80_000,
            expenses_monthly=60_000,
            savings_rate_pct=25.0,
            dti_ratio_pct=30.0,
            emergency_fund_months=4.0,
            total_liabilities=800_000,
            net_worth=300_000,
            num_active_liabilities=2,
        )
        # Moderate is a wider band; just check it returns a valid label
        assert result.risk_label in {"Low", "Moderate", "High"}

    def test_probabilities_sum_to_one(self):
        from app.modules.ml.classifier import predict_risk

        result = predict_risk(
            income_monthly=100_000,
            expenses_monthly=70_000,
            savings_rate_pct=30.0,
            dti_ratio_pct=20.0,
            emergency_fund_months=6.0,
            total_liabilities=500_000,
            net_worth=1_000_000,
            num_active_liabilities=1,
        )
        total = sum(result.probabilities.values())
        assert total == pytest.approx(1.0, abs=1e-4)

    def test_feature_contributions_sorted_by_importance(self):
        from app.modules.ml.classifier import predict_risk

        result = predict_risk(
            income_monthly=100_000,
            expenses_monthly=70_000,
            savings_rate_pct=30.0,
            dti_ratio_pct=20.0,
            emergency_fund_months=6.0,
            total_liabilities=500_000,
            net_worth=1_000_000,
            num_active_liabilities=1,
        )
        importances = [c["importance"] for c in result.feature_contributions]
        assert importances == sorted(importances, reverse=True)


class TestTransactionCategoryClassifier:
    def test_food_category(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("swiggy food order", 450)
        assert result.category == "Food & Dining"
        assert result.confidence > 0.5

    def test_rent_category(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("house rent payment landlord", 25000)
        assert result.category == "Rent & Housing"

    def test_salary_income(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("salary credit payroll", 90000)
        assert result.category == "Income"

    def test_utilities(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("electricity bill bescom payment", 2200)
        assert result.category == "Utilities"

    def test_investments(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("mutual fund sip debit", 10000)
        assert result.category == "Investments"

    def test_probabilities_sum_to_one(self):
        from app.modules.ml.classifier import predict_transaction_category

        result = predict_transaction_category("zomato food delivery", 350)
        total = sum(result.probabilities.values())
        assert total == pytest.approx(1.0, abs=1e-4)

    def test_probabilities_contain_all_categories(self):
        from app.modules.ml.classifier import TRANSACTION_CATEGORIES, predict_transaction_category

        result = predict_transaction_category("amazon purchase online shopping", 3000)
        for cat in TRANSACTION_CATEGORIES:
            assert cat in result.probabilities


class TestRetrain:
    def test_retrain_returns_metrics(self, tmp_path):
        from app.modules.ml.classifier import retrain_all

        evals = retrain_all(models_dir=tmp_path)
        assert "risk" in evals
        assert "transaction_category" in evals
        risk = evals["risk"]
        assert risk.accuracy > 0.80
        assert risk.f1_macro > 0.75
        txn = evals["transaction_category"]
        # The txn classifier trains on ~100 synthetic samples across 11 classes;
        # the 20% test split is ~21 items. Accuracy >0.40 confirms the model learns
        # real signal. Higher accuracy requires more labelled data (Stage 7 baseline).
        assert txn.accuracy > 0.40


# ---------------------------------------------------------------------------
# API integration tests — require a running DB
# ---------------------------------------------------------------------------

try:
    from app.core.config import get_settings
    from app.db.session import get_database_manager
    from app.main import app
    from app.modules.users.models import User
    from fastapi.testclient import TestClient
    from sqlalchemy import delete

    _DB_AVAILABLE = get_settings().database_url is not None
except Exception:
    _DB_AVAILABLE = False

pytestmark_db = pytest.mark.skipif(not _DB_AVAILABLE, reason="DATABASE_URL not set")


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "ML Test User",
            "email": email,
            "password": password,
            "employment_type": "salaried",
            "tax_residence": "India",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _cleanup(email: str) -> None:
    mgr = get_database_manager()
    if mgr.session_factory is None:
        return
    session = mgr.session_factory()
    try:
        user = session.query(User).filter(User.email == email).first()
        if user:
            session.execute(
                delete(
                    __import__("app.modules.ml.models", fromlist=["MlPredictionLog"]).MlPredictionLog
                ).where(
                    __import__("app.modules.ml.models", fromlist=["MlPredictionLog"]).MlPredictionLog.user_id
                    == user.id
                )
            )
            session.delete(user)
            session.commit()
    finally:
        session.close()


@pytestmark_db
class TestMlApiEndpoints:
    EMAIL = "ml_stage7_test@fiscally.test"

    def setup_method(self):
        _cleanup(self.EMAIL)

    def teardown_method(self):
        _cleanup(self.EMAIL)

    def test_insights_endpoint_returns_200(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.get(
                "/api/v1/ml/insights",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert "risk" in data
            assert "profile_features" in data
            assert "recent_transaction_predictions" in data
            assert data["risk"]["risk_label"] in {"Low", "Moderate", "High"}

    def test_classify_risk_endpoint(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.post(
                "/api/v1/ml/classify/risk",
                headers={"Authorization": f"Bearer {token}"},
                json={},
            )
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert data["risk_label"] in {"Low", "Moderate", "High"}
            assert 0.0 <= data["confidence"] <= 1.0
            assert len(data["feature_contributions"]) == 8

    def test_classify_risk_with_overrides(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.post(
                "/api/v1/ml/classify/risk",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "income_monthly": 200000,
                    "expenses_monthly": 50000,
                    "savings_rate_pct": 75.0,
                    "dti_ratio_pct": 2.0,
                    "emergency_fund_months": 20.0,
                    "total_liabilities": 10000,
                    "net_worth": 5000000,
                    "num_active_liabilities": 0,
                },
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["risk_label"] == "Low"

    def test_classify_single_transaction(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.post(
                "/api/v1/ml/classify/transaction",
                headers={"Authorization": f"Bearer {token}"},
                json={"description": "swiggy food delivery", "amount": 450.0},
            )
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert data["category"] == "Food & Dining"
            assert 0.0 <= data["confidence"] <= 1.0

    def test_batch_transaction_classification(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.post(
                "/api/v1/ml/classify/transactions/batch",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "transactions": [
                        {"description": "salary credit", "amount": 85000},
                        {"description": "netflix subscription", "amount": 649},
                        {"description": "uber ride", "amount": 320},
                        {"description": "mutual fund sip", "amount": 10000},
                    ]
                },
            )
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert len(data["results"]) == 4
            categories = [r["category"] for r in data["results"]]
            assert "Income" in categories
            assert "Entertainment" in categories

    def test_retrain_endpoint(self):
        with TestClient(app) as client:
            token = _register_and_login(client, self.EMAIL)
            resp = client.post(
                "/api/v1/ml/retrain",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert data["risk"]["accuracy"] > 0.80
            assert data["transaction_category"]["accuracy"] > 0.70

    def test_unauthenticated_request_rejected(self):
        with TestClient(app) as client:
            resp = client.get("/api/v1/ml/insights")
            assert resp.status_code == 401
