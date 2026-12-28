"""Stage 8 — Forecasting unit tests (no DB required)."""
from __future__ import annotations

import pytest
from app.modules.ml.forecaster import (
    MIN_HISTORY_MONTHS,
    MonthlyRecord,
    ForecastResult,
    forecast_series,
    forecast_all,
    _build_features,
    _next_month_key,
)


def _make_records(n: int, income=100_000, expenditure=70_000) -> list[MonthlyRecord]:
    records = []
    year, month = 2025, 1
    for i in range(n):
        mk = f"{year:04d}-{month:02d}"
        records.append(MonthlyRecord(
            month_key=mk,
            income=income + i * 500,
            expenditure=expenditure + i * 200,
            savings=(income + i * 500) - (expenditure + i * 200),
        ))
        month += 1
        if month > 12:
            month = 1
            year += 1
    return records


class TestNextMonthKey:
    def test_normal(self):
        assert _next_month_key("2025-11") == "2025-12"

    def test_year_rollover(self):
        assert _next_month_key("2025-12") == "2026-01"

    def test_mid_year(self):
        assert _next_month_key("2025-06") == "2025-07"


class TestBuildFeatures:
    def test_shape(self):
        values = [float(i) for i in range(10)]
        X, y = _build_features(values)
        assert X.shape[1] == 6
        assert len(X) == len(y) == 7  # 10 - 3

    def test_minimum_points(self):
        values = [1.0, 2.0, 3.0, 4.0]
        X, y = _build_features(values)
        assert len(X) == 1


class TestInsufficientData:
    def test_too_few_records(self):
        records = _make_records(2)
        result = forecast_series(records, "expenses", horizon_months=3)
        assert result.insufficient_data is True
        assert result.points == []
        assert "Insufficient" in result.data_note

    def test_zero_records(self):
        result = forecast_series([], "expenses")
        assert result.insufficient_data is True


class TestForecastSeries:
    def test_expenses_produces_points(self):
        records = _make_records(12)
        result = forecast_series(records, "expenses", horizon_months=3)
        assert result.insufficient_data is False
        assert len(result.points) == 3

    def test_income_produces_points(self):
        records = _make_records(8)
        result = forecast_series(records, "income", horizon_months=2)
        assert len(result.points) == 2

    def test_savings_produces_points(self):
        records = _make_records(6)
        result = forecast_series(records, "savings", horizon_months=1)
        assert len(result.points) == 1

    def test_cash_flow_produces_points(self):
        records = _make_records(6)
        result = forecast_series(records, "cash_flow", horizon_months=3)
        assert not result.insufficient_data

    def test_month_keys_are_sequential(self):
        records = _make_records(12)
        result = forecast_series(records, "expenses", horizon_months=3)
        keys = [p.month_key for p in result.points]
        for i in range(len(keys) - 1):
            assert _next_month_key(keys[i]) == keys[i + 1]

    def test_uncertainty_band_ordered(self):
        records = _make_records(12)
        result = forecast_series(records, "expenses", horizon_months=3)
        for p in result.points:
            assert p.lower_bound <= p.predicted <= p.upper_bound

    def test_metrics_non_negative(self):
        records = _make_records(12)
        result = forecast_series(records, "income", horizon_months=3)
        assert result.mae >= 0
        assert result.rmse >= 0

    def test_model_name_is_known(self):
        records = _make_records(12)
        result = forecast_series(records, "expenses", horizon_months=3)
        assert result.model_used in {"LinearRegression", "RandomForest", "GradientBoosting"}

    def test_minimum_viable_history(self):
        records = _make_records(MIN_HISTORY_MONTHS)
        result = forecast_series(records, "expenses", horizon_months=1)
        # With exactly MIN_HISTORY_MONTHS records, may or may not have enough for lag features
        # Just check it doesn't crash
        assert isinstance(result, ForecastResult)


class TestForecastAll:
    def test_returns_all_targets(self):
        records = _make_records(8)
        results = forecast_all(records, horizon_months=2)
        assert "expenses" in results
        assert "income" in results
        assert "savings" in results
        assert "cash_flow" in results

    def test_net_worth_absent_when_none(self):
        records = _make_records(8)  # net_worth=None in all records
        results = forecast_all(records)
        assert "net_worth" not in results

    def test_net_worth_present_when_set(self):
        records = _make_records(8)
        records[0].net_worth = 1_000_000.0  # At least one has net_worth
        results = forecast_all(records)
        assert "net_worth" in results
