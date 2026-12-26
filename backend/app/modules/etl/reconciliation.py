from decimal import Decimal
from typing import Any

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def reconcile_bank_statement(
    df: DataFrame,
    *,
    opening_balance_str: str | None,
    reported_closing_str: str | None,
    tolerance_str: str,
) -> dict[str, Any]:
    """Compute statement reconciliation and running balance continuity using Spark."""
    bank_df = df.filter(F.col("record_type") == F.lit("bank_transaction_candidate"))
    totals_row = bank_df.agg(
        F.coalesce(F.sum("credit_amount"), F.lit(0)).alias("total_credits"),
        F.coalesce(F.sum("debit_amount"), F.lit(0)).alias("total_debits"),
    ).collect()[0]

    total_credits = Decimal(str(totals_row["total_credits"])).quantize(Decimal("0.01"))
    total_debits = Decimal(str(totals_row["total_debits"])).quantize(Decimal("0.01"))

    # Running balance continuity via Spark Window (supports ascending & descending order)
    inconsistent_rows: list[int] = []
    bal_df = bank_df.filter(F.col("running_balance").isNotNull())
    if bal_df.count() >= 2:
        w = Window.orderBy(F.col("sequence_number").asc())
        checked = bal_df.withColumn("prev_balance", F.lag("running_balance").over(w)).withColumn(
            "signed_delta",
            F.coalesce(F.col("credit_amount"), F.lit(0))
            - F.coalesce(F.col("debit_amount"), F.lit(0)),
        )
        # Check ascending continuity: prev_balance + signed_delta == running_balance
        tol = Decimal(tolerance_str)
        asc_mismatches = [
            int(r["sequence_number"])
            for r in checked.filter(F.col("prev_balance").isNotNull())
            .filter(
                F.abs((F.col("prev_balance") + F.col("signed_delta")) - F.col("running_balance"))
                > F.lit(tol)
            )
            .select("sequence_number")
            .collect()
        ]
        # Check descending continuity: running_balance + prev_signed_delta == prev_balance
        desc_checked = checked.withColumn("prev_delta", F.lag("signed_delta").over(w))
        desc_mismatches = [
            int(r["sequence_number"])
            for r in desc_checked.filter(F.col("prev_balance").isNotNull())
            .filter(
                F.abs((F.col("running_balance") + F.col("prev_delta")) - F.col("prev_balance"))
                > F.lit(tol)
            )
            .select("sequence_number")
            .collect()
        ]
        inconsistent_rows = (
            asc_mismatches if len(asc_mismatches) <= len(desc_mismatches) else desc_mismatches
        )

    if opening_balance_str is None or reported_closing_str is None:
        return {
            "reconciliation_status": "not_assessable",
            "opening_balance": opening_balance_str,
            "total_credits": f"{total_credits:.2f}",
            "total_debits": f"{total_debits:.2f}",
            "expected_closing_balance": None,
            "reported_closing_balance": reported_closing_str,
            "reconciliation_difference": None,
            "inconsistent_balance_rows": inconsistent_rows,
        }

    opening = Decimal(opening_balance_str).quantize(Decimal("0.01"))
    reported = Decimal(reported_closing_str).quantize(Decimal("0.01"))
    expected = (opening + total_credits - total_debits).quantize(Decimal("0.01"))
    diff = abs(expected - reported).quantize(Decimal("0.01"))
    tol = Decimal(tolerance_str)

    status = "matched" if (diff <= tol and not inconsistent_rows) else "mismatched"
    return {
        "reconciliation_status": status,
        "opening_balance": f"{opening:.2f}",
        "total_credits": f"{total_credits:.2f}",
        "total_debits": f"{total_debits:.2f}",
        "expected_closing_balance": f"{expected:.2f}",
        "reported_closing_balance": f"{reported:.2f}",
        "reconciliation_difference": f"{diff:.2f}",
        "inconsistent_balance_rows": inconsistent_rows,
    }
