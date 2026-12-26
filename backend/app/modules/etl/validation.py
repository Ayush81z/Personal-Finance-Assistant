from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def validate_transformed_records(df: DataFrame) -> DataFrame:
    """Attach machine-readable validation codes, messages, and blocking vs reviewable flags."""
    is_bank = F.col("record_type") == F.lit("bank_transaction_candidate")

    err_missing_date = is_bank & F.col("transaction_date").isNull()
    err_invalid_amount = is_bank & (F.col("amount").isNull() | (F.col("amount") <= 0))
    err_ambig_dir = is_bank & (F.col("direction") == F.lit("ambiguous"))
    err_invalid_curr = is_bank & (~F.col("currency").isin("INR", "USD", "EUR"))

    warn_missing_acc = is_bank & (
        F.col("account_id").isNull() | (F.trim(F.col("account_id")) == "")
    )
    warn_outside_period = (
        is_bank
        & F.col("transaction_date").isNotNull()
        & (
            (
                F.col("statement_start_dt").isNotNull()
                & (F.col("transaction_date") < F.col("statement_start_dt"))
            )
            | (
                F.col("statement_end_dt").isNotNull()
                & (F.col("transaction_date") > F.col("statement_end_dt"))
            )
        )
    )
    warn_ext_review = F.col("extraction_review_required") == F.lit(True)

    blocking_codes = F.array_compact(
        F.array(
            F.when(err_missing_date, F.lit("MISSING_OR_INVALID_DATE")),
            F.when(err_invalid_amount, F.lit("MISSING_OR_INVALID_AMOUNT")),
            F.when(err_ambig_dir, F.lit("AMBIGUOUS_DIRECTION")),
            F.when(err_invalid_curr, F.lit("UNSUPPORTED_CURRENCY")),
        )
    )

    warning_codes = F.array_compact(
        F.array(
            F.when(warn_missing_acc, F.lit("MISSING_ACCOUNT_ASSOCIATION")),
            F.when(warn_outside_period, F.lit("DATE_OUTSIDE_STATEMENT_PERIOD")),
            F.when(warn_ext_review, F.lit("EXTRACTION_REVIEW_REQUIRED")),
        )
    )

    return (
        df.withColumn("blocking_codes", blocking_codes)
        .withColumn("warning_codes", warning_codes)
        .withColumn("has_blocking_error", F.size("blocking_codes") > 0)
        .withColumn("has_review_warning", F.size("warning_codes") > 0)
    )
