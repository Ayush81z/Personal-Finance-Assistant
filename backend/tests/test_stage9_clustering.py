"""Stage 9 — Clustering unit tests (no DB required)."""
from __future__ import annotations

import pytest
from app.modules.ml.clustering import (
    CLUSTER_PROFILES,
    N_CLUSTERS,
    predict_cluster,
    _build_cluster_training_data,
)


class TestClusterTrainingData:
    def test_shape(self):
        X, y = _build_cluster_training_data()
        assert X.shape[1] == 6
        assert len(X) == len(y)

    def test_all_clusters_represented(self):
        _, y = _build_cluster_training_data()
        assert set(y.tolist()) == set(range(N_CLUSTERS))


class TestPredictCluster:
    def test_savings_oriented_profile(self):
        result = predict_cluster(
            savings_rate_pct=42.0,
            expense_ratio_pct=50.0,
            dti_ratio_pct=5.0,
            emergency_fund_months=18.0,
            net_worth_to_income=3.0,
            num_active_liabilities=0,
        )
        assert result.label == "Savings-Oriented"
        assert 0 <= result.cluster_id < N_CLUSTERS

    def test_high_spending_profile(self):
        result = predict_cluster(
            savings_rate_pct=3.0,
            expense_ratio_pct=95.0,
            dti_ratio_pct=12.0,
            emergency_fund_months=0.5,
            net_worth_to_income=0.1,
            num_active_liabilities=1,
        )
        assert result.label == "High-Spending"

    def test_debt_heavy_profile(self):
        result = predict_cluster(
            savings_rate_pct=10.0,
            expense_ratio_pct=78.0,
            dti_ratio_pct=75.0,
            emergency_fund_months=1.5,
            net_worth_to_income=0.3,
            num_active_liabilities=5,
        )
        assert result.label == "Debt-Heavy"

    def test_all_profiles_returned(self):
        result = predict_cluster(
            savings_rate_pct=22.0,
            expense_ratio_pct=68.0,
            dti_ratio_pct=22.0,
            emergency_fund_months=5.0,
            net_worth_to_income=1.2,
            num_active_liabilities=2,
        )
        assert len(result.all_profiles) == N_CLUSTERS

    def test_improvement_areas_non_empty(self):
        result = predict_cluster(
            savings_rate_pct=5.0,
            expense_ratio_pct=90.0,
            dti_ratio_pct=15.0,
            emergency_fund_months=1.0,
            net_worth_to_income=0.2,
            num_active_liabilities=1,
        )
        assert len(result.improvement_areas) > 0

    def test_input_features_present(self):
        result = predict_cluster(
            savings_rate_pct=22.0,
            expense_ratio_pct=68.0,
            dti_ratio_pct=22.0,
            emergency_fund_months=5.0,
            net_worth_to_income=1.2,
            num_active_liabilities=2,
        )
        assert "savings_rate_pct" in result.input_features
        assert "dti_ratio_pct" in result.input_features

    def test_cluster_id_in_range(self):
        result = predict_cluster(
            savings_rate_pct=30.0,
            expense_ratio_pct=62.0,
            dti_ratio_pct=12.0,
            emergency_fund_months=4.0,
            net_worth_to_income=4.5,
            num_active_liabilities=2,
        )
        assert 0 <= result.cluster_id < N_CLUSTERS
