from app.modules.etl.schemas import MONEY_DECIMAL_TYPE
from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def transform_extraction_records(df: DataFrame) -> DataFrame:
    """Apply deterministic Spark SQL normalisations with explicit DecimalType precision."""
    cand_txn_date = F.get_json_object(F.col("candidate_json"), "$.transaction_date")
    cand_desc = F.get_json_object(F.col("candidate_json"), "$.description")
    cand_ref = F.get_json_object(F.col("candidate_json"), "$.reference")
    cand_debit = F.get_json_object(F.col("candidate_json"), "$.debit_amount")
    cand_credit = F.get_json_object(F.col("candidate_json"), "$.credit_amount")
    cand_bal = F.get_json_object(F.col("candidate_json"), "$.running_balance")
    cand_curr = F.get_json_object(F.col("candidate_json"), "$.currency")

    debit_dec = F.when(
        cand_debit.isNotNull() & (F.trim(cand_debit) != ""),
        F.regexp_replace(F.trim(cand_debit), ",", "").cast(MONEY_DECIMAL_TYPE),
    ).otherwise(F.lit(None).cast(MONEY_DECIMAL_TYPE))

    credit_dec = F.when(
        cand_credit.isNotNull() & (F.trim(cand_credit) != ""),
        F.regexp_replace(F.trim(cand_credit), ",", "").cast(MONEY_DECIMAL_TYPE),
    ).otherwise(F.lit(None).cast(MONEY_DECIMAL_TYPE))

    balance_dec = F.when(
        cand_bal.isNotNull() & (F.trim(cand_bal) != ""),
        F.regexp_replace(F.trim(cand_bal), ",", "").cast(MONEY_DECIMAL_TYPE),
    ).otherwise(F.lit(None).cast(MONEY_DECIMAL_TYPE))

    direction_col = (
        F.when(
            (credit_dec.isNotNull() & (credit_dec > 0)) & (debit_dec.isNull() | (debit_dec == 0)),
            F.lit("credit"),
        )
        .when(
            (debit_dec.isNotNull() & (debit_dec > 0)) & (credit_dec.isNull() | (credit_dec == 0)),
            F.lit("debit"),
        )
        .otherwise(F.lit("ambiguous"))
    )

    amount_dec = (
        F.when(direction_col == "credit", credit_dec)
        .when(direction_col == "debit", debit_dec)
        .otherwise(F.lit(None).cast(MONEY_DECIMAL_TYPE))
    )

    norm_desc = F.trim(F.regexp_replace(F.coalesce(cand_desc, F.lit("")), r"\s+", " "))
    norm_desc_upper = F.upper(norm_desc)
    norm_ref = F.when(
        cand_ref.isNotNull() & (F.trim(cand_ref) != ""),
        F.upper(F.trim(cand_ref)),
    ).otherwise(F.lit(None).cast("string"))

    norm_curr = F.upper(F.trim(F.coalesce(cand_curr, F.lit("INR"))))
    parsed_date = F.to_date(F.trim(cand_txn_date), "yyyy-MM-dd")
    stmt_start = F.to_date(F.trim(F.col("statement_start_date")), "yyyy-MM-dd")
    stmt_end = F.to_date(F.trim(F.col("statement_end_date")), "yyyy-MM-dd")

    fingerprint = F.sha2(
        F.concat_ws(
            "|",
            F.coalesce(F.col("account_id"), F.lit("NO_ACC")),
            F.coalesce(F.date_format(parsed_date, "yyyy-MM-dd"), F.lit("NO_DATE")),
            direction_col,
            F.coalesce(amount_dec.cast("string"), F.lit("NO_AMT")),
            F.coalesce(norm_ref, norm_desc_upper),
        ),
        256,
    )

    return (
        df.withColumn("transaction_date", parsed_date)
        .withColumn("statement_start_dt", stmt_start)
        .withColumn("statement_end_dt", stmt_end)
        .withColumn("description_clean", norm_desc)
        .withColumn("description_norm", norm_desc_upper)
        .withColumn("reference_norm", norm_ref)
        .withColumn("currency", norm_curr)
        .withColumn("debit_amount", debit_dec)
        .withColumn("credit_amount", credit_dec)
        .withColumn("direction", direction_col)
        .withColumn("amount", amount_dec)
        .withColumn("running_balance", balance_dec)
        .withColumn("record_fingerprint", fingerprint)
    )
