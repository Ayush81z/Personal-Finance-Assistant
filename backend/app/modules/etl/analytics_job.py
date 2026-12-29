"""Independent PySpark analytics ETL job reading from PostgreSQL and loading monthly_analytics."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.config import Settings
from app.core.logging import get_logger
from app.modules.etl.models import MonthlyAnalytics
from app.modules.etl.spark_session import build_spark_session, get_shared_spark_session
from app.modules.finance.models import Transaction, TransactionCategory
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DateType,
    DecimalType,
    StringType,
    StructField,
    StructType,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

logger = get_logger(__name__)

TXN_ANALYTICS_SCHEMA = StructType(
    [
        StructField("user_id", StringType(), False),
        StructField("transaction_date", DateType(), False),
        StructField("direction", StringType(), False),
        StructField("transaction_type", StringType(), False),
        StructField("amount", DecimalType(19, 2), False),
        StructField("category_name", StringType(), False),
    ]
)

CONSUMPTION_TYPES = ("essential_expense", "discretionary_expense", "recurring_commitment")


def run_monthly_analytics_etl(
    session: Session,
    settings: Settings,
    *,
    user_id: UUID | None = None,
    spark: SparkSession | None = None,
    verbose: bool = False,
    keep_ui_seconds: int = 0,
) -> list[MonthlyAnalytics]:
    """Extract transactions from PostgreSQL, transform with PySpark DataFrames, and load monthly_analytics."""
    stmt = (
        select(
            Transaction.user_id,
            Transaction.transaction_date,
            Transaction.direction,
            Transaction.transaction_type,
            Transaction.amount,
            TransactionCategory.name,
        )
        .outerjoin(TransactionCategory, Transaction.category_id == TransactionCategory.id)
        .where(
            Transaction.archived_at.is_(None),
            Transaction.provenance != "simulated",
        )
    )
    if user_id is not None:
        stmt = stmt.where(Transaction.user_id == user_id)

    rows = [
        (
            str(uid),
            t_date,
            direction,
            txn_type,
            Decimal(str(amt)).quantize(Decimal("0.01")),
            cat_name or "Uncategorised",
        )
        for uid, t_date, direction, txn_type, amt, cat_name in session.execute(stmt).all()
    ]

    if not rows:
        if verbose:
            print("No transactions found in PostgreSQL for PySpark analytics ETL.")
        return []

    owns_spark = spark is None and (verbose or keep_ui_seconds > 0)
    if spark is not None:
        active_spark = spark
    elif owns_spark:
        active_spark = build_spark_session(settings, enable_ui=True)
    else:
        active_spark = get_shared_spark_session(settings)

    try:
        raw_df = active_spark.createDataFrame(rows, schema=TXN_ANALYTICS_SCHEMA)
        if verbose:
            print("\n=== Input PostgreSQL Transactions Schema ===")
            raw_df.printSchema()
            print("\n=== Input Transactions Sample ===")
            raw_df.show(20, truncate=False)

        enriched_df = raw_df.withColumn(
            "month_key", F.date_format(F.col("transaction_date"), "yyyy-MM")
        )

        # Monthly income, expenditure, savings & savings rate
        monthly_df = enriched_df.groupBy("user_id", "month_key").agg(
            F.coalesce(
                F.sum(
                    F.when(
                        (F.col("direction") == "credit") & (F.col("transaction_type") == "income"),
                        F.col("amount"),
                    )
                ),
                F.lit(Decimal("0.00")),
            ).alias("total_income"),
            F.coalesce(
                F.sum(
                    F.when(
                        (F.col("direction") == "debit")
                        & (F.col("transaction_type").isin(*CONSUMPTION_TYPES)),
                        F.col("amount"),
                    )
                ),
                F.lit(Decimal("0.00")),
            ).alias("total_expenditure"),
            F.count("*").alias("transaction_count"),
        )

        monthly_df = monthly_df.withColumn(
            "net_savings", F.col("total_income") - F.col("total_expenditure")
        ).withColumn(
            "savings_rate",
            F.when(
                F.col("total_income") > 0,
                F.round((F.col("net_savings") / F.col("total_income")) * 100, 2),
            ).otherwise(F.lit(Decimal("0.00"))),
        )

        # Window transformations for financial trends & ML-ready features
        user_win = Window.partitionBy("user_id").orderBy("month_key")
        rolling_win = user_win.rowsBetween(-2, 0)
        features_df = (
            monthly_df.withColumn("prev_month_expenditure", F.lag("total_expenditure", 1).over(user_win))
            .withColumn(
                "rolling_3m_avg_expenditure",
                F.round(F.avg("total_expenditure").over(rolling_win), 2),
            )
            .withColumn(
                "mom_expenditure_change_pct",
                F.when(
                    F.col("prev_month_expenditure").isNotNull() & (F.col("prev_month_expenditure") > 0),
                    F.round(
                        (
                            (F.col("total_expenditure") - F.col("prev_month_expenditure"))
                            / F.col("prev_month_expenditure")
                        )
                        * 100,
                        2,
                    ),
                ).otherwise(F.lit(None)),
            )
            .orderBy("user_id", "month_key")
        )

        # Category-wise spending per month
        cat_df = (
            enriched_df.filter(F.col("direction") == "debit")
            .groupBy("user_id", "month_key", "category_name")
            .agg(F.sum("amount").alias("category_spend"))
        )

        if verbose:
            print("\n=== Transformed Monthly Analytics & ML Features ===")
            features_df.show(20, truncate=False)
            print("\n=== Category-Wise Spending ===")
            cat_df.show(20, truncate=False)
            print("\n=== Physical Execution Plan ===")
            features_df.explain()

        cat_map: dict[tuple[str, str], dict[str, str]] = {}
        for crow in cat_df.collect():
            key = (str(crow["user_id"]), str(crow["month_key"]))
            cat_map.setdefault(key, {})[str(crow["category_name"])] = str(crow["category_spend"])

        feature_rows = features_df.collect()
        affected_users = {UUID(str(r["user_id"])) for r in feature_rows}

        for uid in affected_users:
            session.execute(delete(MonthlyAnalytics).where(MonthlyAnalytics.user_id == uid))

        now_utc = datetime.now(UTC)
        loaded: list[MonthlyAnalytics] = []
        for frow in feature_rows:
            uid_str = str(frow["user_id"])
            mkey = str(frow["month_key"])
            cats = cat_map.get((uid_str, mkey), {})
            top_cat = max(cats.items(), key=lambda kv: Decimal(kv[1]))[0] if cats else None
            ml_feats: dict[str, Any] = {
                "prev_month_expenditure": (
                    str(frow["prev_month_expenditure"])
                    if frow["prev_month_expenditure"] is not None
                    else None
                ),
                "rolling_3m_avg_expenditure": (
                    str(frow["rolling_3m_avg_expenditure"])
                    if frow["rolling_3m_avg_expenditure"] is not None
                    else None
                ),
                "mom_expenditure_change_pct": (
                    float(frow["mom_expenditure_change_pct"])
                    if frow["mom_expenditure_change_pct"] is not None
                    else None
                ),
            }
            entity = MonthlyAnalytics(
                user_id=UUID(uid_str),
                month_key=mkey,
                total_income=Decimal(str(frow["total_income"])),
                total_expenditure=Decimal(str(frow["total_expenditure"])),
                net_savings=Decimal(str(frow["net_savings"])),
                savings_rate=Decimal(str(frow["savings_rate"])),
                transaction_count=int(frow["transaction_count"]),
                top_category=top_cat,
                category_breakdown=cats,
                ml_features=ml_feats,
                computed_at=now_utc,
            )
            session.add(entity)
            loaded.append(entity)

        session.flush()
        logger.info("Loaded %s monthly_analytics rows via PySpark ETL.", len(loaded))

        if keep_ui_seconds > 0:
            print(f"\nSpark Web UI active at http://localhost:{settings.spark_ui_port} for {keep_ui_seconds}s...")
            time.sleep(keep_ui_seconds)

        return loaded
    finally:
        if owns_spark:
            active_spark.stop()
