"""ML service — extracts features from the user's live Digital Twin data and runs classifiers."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.pagination import round_money
from app.modules.finance.models import Transaction
from app.modules.finance.service import CONSUMPTION_TYPES
from app.modules.intelligence.service import IntelligenceService
from app.modules.ml import classifier as clf_module
from app.modules.ml.models import MlPredictionLog
from app.modules.ml.schemas import (
    BatchTransactionCategoryResponse,
    FinancialProfileFeaturesResponse,
    FullMlInsightsResponse,
    ModelMetricsResponse,
    RetrainResponse,
    RiskClassificationResponse,
    RiskFeatureContribution,
    TransactionCategoryResponse,
)
from sqlalchemy import select
from sqlalchemy.orm import Session


def _decimal_to_float(value: Decimal | None, default: float = 0.0) -> float:
    if value is None:
        return default
    return float(value)


class MlService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._intelligence = IntelligenceService(session)

    # ------------------------------------------------------------------
    # Feature extraction from live Digital Twin data
    # ------------------------------------------------------------------

    def _extract_profile_features(self, user_id: UUID) -> FinancialProfileFeaturesResponse:
        """Derive ML features from the user's actual financial data."""
        twin = self._intelligence.get_financial_twin_state(user_id)

        # Monthly income
        income_monthly = _decimal_to_float(twin.monthly_cashflow.actual_income)
        if income_monthly == 0:
            income_monthly = _decimal_to_float(twin.monthly_cashflow.expected_income)

        # Monthly expenses
        expenses_monthly = _decimal_to_float(twin.monthly_cashflow.actual_expenditure)
        if expenses_monthly == 0:
            expenses_monthly = _decimal_to_float(twin.monthly_cashflow.expected_commitments)

        # Savings rate
        if income_monthly > 0:
            surplus = _decimal_to_float(twin.monthly_cashflow.monthly_surplus)
            if surplus == 0:
                surplus = income_monthly - expenses_monthly
            savings_rate_pct = (surplus / income_monthly) * 100.0
        else:
            savings_rate_pct = 0.0

        # DTI from health indicators
        dti_ratio_pct = 0.0
        emergency_fund_months = 0.0
        for ind in twin.health_indicators:
            if ind.key == "debt_to_income_ratio" and ind.value is not None:
                dti_ratio_pct = float(ind.value)
            if ind.key == "emergency_fund_coverage" and ind.value is not None:
                emergency_fund_months = float(ind.value)

        # Liabilities
        total_liabilities = _decimal_to_float(twin.recorded_total_liabilities)
        active_liabs = [l for l in twin.liabilities if l.status == "active"]
        num_active_liabilities = len(active_liabs)

        # Net worth
        net_worth = _decimal_to_float(twin.recorded_net_worth)

        note = "Features derived from the user's live PostgreSQL financial data."
        if income_monthly == 0 and expenses_monthly == 0:
            note += " No observed transactions found — using zero defaults where data is absent."

        return FinancialProfileFeaturesResponse(
            income_monthly=round(income_monthly, 2),
            expenses_monthly=round(expenses_monthly, 2),
            savings_rate_pct=round(savings_rate_pct, 2),
            dti_ratio_pct=round(dti_ratio_pct, 2),
            emergency_fund_months=round(emergency_fund_months, 2),
            total_liabilities=round(total_liabilities, 2),
            net_worth=round(net_worth, 2),
            num_active_liabilities=num_active_liabilities,
            data_note=note,
        )

    # ------------------------------------------------------------------
    # Risk classification
    # ------------------------------------------------------------------

    def classify_risk(
        self, user_id: UUID, overrides: dict[str, Any] | None = None
    ) -> RiskClassificationResponse:
        features = self._extract_profile_features(user_id)

        # Allow caller to override individual feature values (for what-if analysis)
        if overrides:
            for k, v in overrides.items():
                if hasattr(features, k) and v is not None:
                    setattr(features, k, float(v))

        prediction = clf_module.predict_risk(
            income_monthly=features.income_monthly,
            expenses_monthly=features.expenses_monthly,
            savings_rate_pct=features.savings_rate_pct,
            dti_ratio_pct=features.dti_ratio_pct,
            emergency_fund_months=features.emergency_fund_months,
            total_liabilities=features.total_liabilities,
            net_worth=features.net_worth,
            num_active_liabilities=features.num_active_liabilities,
        )

        # Log prediction
        self._session.add(
            MlPredictionLog(
                user_id=user_id,
                prediction_type="risk",
                input_data=prediction.input_features,
                predicted_label=prediction.risk_label,
                confidence=prediction.confidence,
                model_version=prediction.model_version,
            )
        )
        self._session.flush()

        return RiskClassificationResponse(
            risk_label=prediction.risk_label,
            confidence=prediction.confidence,
            probabilities=prediction.probabilities,
            feature_contributions=[
                RiskFeatureContribution(**c) for c in prediction.feature_contributions
            ],
            input_features=prediction.input_features,
            model_version=prediction.model_version,
            data_note=prediction.data_note,
        )

    # ------------------------------------------------------------------
    # Transaction category prediction
    # ------------------------------------------------------------------

    def classify_transaction(
        self, description: str, amount: float
    ) -> TransactionCategoryResponse:
        pred = clf_module.predict_transaction_category(description, amount)
        return TransactionCategoryResponse(
            description=description,
            amount=amount,
            category=pred.category,
            confidence=pred.confidence,
            probabilities=pred.probabilities,
            model_version=pred.model_version,
            data_note=pred.data_note,
        )

    def classify_transactions_batch(
        self, items: list[tuple[str, float]]
    ) -> list[TransactionCategoryResponse]:
        return [self.classify_transaction(desc, amt) for desc, amt in items]

    # ------------------------------------------------------------------
    # Combined insights (main endpoint)
    # ------------------------------------------------------------------

    def get_full_ml_insights(self, user_id: UUID) -> FullMlInsightsResponse:
        """Return risk classification + profile features + recent transaction predictions."""
        profile = self._extract_profile_features(user_id)

        risk_resp = self.classify_risk(user_id)

        # Fetch the user's most recent 20 non-simulated, non-transfer transactions
        recent_txns = list(
            self._session.execute(
                select(Transaction.description, Transaction.amount)
                .where(
                    Transaction.user_id == user_id,
                    Transaction.archived_at.is_(None),
                    Transaction.provenance != "simulated",
                    Transaction.transaction_type.in_(CONSUMPTION_TYPES + ("income",)),
                )
                .order_by(Transaction.transaction_date.desc())
                .limit(20)
            ).all()
        )

        txn_predictions: list[TransactionCategoryResponse] = []
        for desc, amt in recent_txns:
            txn_predictions.append(
                self.classify_transaction(str(desc), float(amt))
            )

        return FullMlInsightsResponse(
            profile_features=profile,
            risk=risk_resp,
            recent_transaction_predictions=txn_predictions,
            generated_at=datetime.now(UTC).isoformat(),
        )

    # ------------------------------------------------------------------
    # Training / evaluation
    # ------------------------------------------------------------------

    @staticmethod
    def retrain_models() -> RetrainResponse:
        evals = clf_module.retrain_all()
        risk_e = evals["risk"]
        txn_e = evals["transaction_category"]
        return RetrainResponse(
            risk=ModelMetricsResponse(
                model_name=risk_e.model_name,
                accuracy=risk_e.accuracy,
                precision_macro=risk_e.precision_macro,
                recall_macro=risk_e.recall_macro,
                f1_macro=risk_e.f1_macro,
                confusion_matrix=risk_e.confusion,
                classification_report=risk_e.class_report,
            ),
            transaction_category=ModelMetricsResponse(
                model_name=txn_e.model_name,
                accuracy=txn_e.accuracy,
                precision_macro=txn_e.precision_macro,
                recall_macro=txn_e.recall_macro,
                f1_macro=txn_e.f1_macro,
                confusion_matrix=txn_e.confusion,
                classification_report=txn_e.class_report,
            ),
        )


# ---------------------------------------------------------------------------
# Stage 8 — Forecasting
# ---------------------------------------------------------------------------

from app.modules.ml import forecaster as fc_module
from app.modules.ml.forecaster import MonthlyRecord
from app.modules.ml.schemas import ForecastResultSchema, ForecastPointSchema, FullForecastResponse
from app.modules.etl.models import MonthlyAnalytics
from datetime import UTC, datetime


class ForecastingService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _load_monthly_records(self, user_id: UUID) -> list[MonthlyRecord]:
        rows = list(
            self._session.scalars(
                select(MonthlyAnalytics)
                .where(MonthlyAnalytics.user_id == user_id)
                .order_by(MonthlyAnalytics.month_key.asc())
            )
        )
        return [
            MonthlyRecord(
                month_key=r.month_key,
                income=float(r.total_income),
                expenditure=float(r.total_expenditure),
                savings=float(r.net_savings),
                net_worth=None,  # not stored in monthly_analytics
            )
            for r in rows
        ]

    @staticmethod
    def _result_to_schema(result: fc_module.ForecastResult) -> ForecastResultSchema:
        return ForecastResultSchema(
            target=result.target,
            horizon_months=result.horizon_months,
            model_used=result.model_used,
            mae=result.mae,
            rmse=result.rmse,
            r2=result.r2,
            train_months=result.train_months,
            test_months=result.test_months,
            points=[
                ForecastPointSchema(
                    month_key=p.month_key,
                    predicted=p.predicted,
                    lower_bound=p.lower_bound,
                    upper_bound=p.upper_bound,
                )
                for p in result.points
            ],
            insufficient_data=result.insufficient_data,
            data_note=result.data_note,
        )

    def get_full_forecast(self, user_id: UUID, horizon_months: int = 3) -> FullForecastResponse:
        records = self._load_monthly_records(user_id)
        results = fc_module.forecast_all(records, horizon_months=horizon_months)

        EMPTY = fc_module.ForecastResult(
            target="unknown", horizon_months=horizon_months,
            model_used="none", mae=0, rmse=0, r2=None,
            train_months=0, test_months=0, points=[],
            insufficient_data=True,
            data_note="No data available.",
        )

        return FullForecastResponse(
            expenses=self._result_to_schema(results.get("expenses", EMPTY)),
            income=self._result_to_schema(results.get("income", EMPTY)),
            savings=self._result_to_schema(results.get("savings", EMPTY)),
            cash_flow=self._result_to_schema(results.get("cash_flow", EMPTY)),
            net_worth=self._result_to_schema(results["net_worth"]) if "net_worth" in results else None,
            history_months=len(records),
            generated_at=datetime.now(UTC).isoformat(),
        )


# ---------------------------------------------------------------------------
# Stage 9 — Clustering
# ---------------------------------------------------------------------------

from app.modules.ml import clustering as cl_module
from app.modules.ml.schemas import ClusteringResultResponse, ClusterProfileSchema


class ClusteringService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._intelligence = IntelligenceService(session)

    def get_cluster(self, user_id: UUID) -> ClusteringResultResponse:
        twin = self._intelligence.get_financial_twin_state(user_id)

        # Extract features
        income_monthly = float(twin.monthly_cashflow.actual_income or twin.monthly_cashflow.expected_income or 0)
        expenses_monthly = float(twin.monthly_cashflow.actual_expenditure or twin.monthly_cashflow.expected_commitments or 0)

        savings_rate_pct = 0.0
        if income_monthly > 0:
            surplus = float(twin.monthly_cashflow.monthly_surplus or 0)
            savings_rate_pct = (surplus / income_monthly) * 100

        expense_ratio_pct = (expenses_monthly / income_monthly * 100) if income_monthly > 0 else 100.0

        dti_ratio_pct = 0.0
        emergency_fund_months = 0.0
        for ind in twin.health_indicators:
            if ind.key == "debt_to_income_ratio" and ind.value is not None:
                dti_ratio_pct = float(ind.value)
            if ind.key == "emergency_fund_coverage" and ind.value is not None:
                emergency_fund_months = float(ind.value)

        net_worth = float(twin.recorded_net_worth or 0)
        annual_income = income_monthly * 12
        net_worth_to_income = (net_worth / annual_income) if annual_income > 0 else 0.0

        active_liabs = [l for l in twin.liabilities if l.status == "active"]
        num_active_liabilities = len(active_liabs)

        pred = cl_module.predict_cluster(
            savings_rate_pct=savings_rate_pct,
            expense_ratio_pct=expense_ratio_pct,
            dti_ratio_pct=dti_ratio_pct,
            emergency_fund_months=emergency_fund_months,
            net_worth_to_income=net_worth_to_income,
            num_active_liabilities=num_active_liabilities,
        )

        return ClusteringResultResponse(
            assigned_cluster_id=pred.cluster_id,
            assigned_label=pred.label,
            assigned_description=pred.description,
            improvement_areas=pred.improvement_areas,
            silhouette_score=pred.silhouette_score,
            all_profiles=[ClusterProfileSchema(**p) for p in pred.all_profiles],
            input_features=pred.input_features,
            model_version=pred.model_version,
            data_note=pred.data_note,
        )
