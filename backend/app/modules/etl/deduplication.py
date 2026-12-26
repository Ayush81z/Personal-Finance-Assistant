from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def deduplicate_records(
    validated_df: DataFrame,
    prior_staged_df: DataFrame,
    existing_txns_df: DataFrame,
) -> DataFrame:
    """Three-level Spark deduplication: prior staged, within-batch window, and existing ledger."""
    # Level 1: Repeated processing of same source_record_id across prior staged runs
    prior_src_match = (
        prior_staged_df.filter(F.col("prior_source_record_id").isNotNull())
        .select("prior_source_record_id")
        .dropDuplicates()
    )
    df = validated_df.join(
        prior_src_match,
        validated_df["source_record_id"] == prior_src_match["prior_source_record_id"],
        how="left",
    ).withColumn("dup_prior_source", F.col("prior_source_record_id").isNotNull())

    # Level 2: Within-batch duplicates via Window on fingerprint
    w_fp = Window.partitionBy("record_fingerprint").orderBy(F.col("sequence_number").asc())
    df = df.withColumn("fp_row_num", F.row_number().over(w_fp))
    df = df.withColumn(
        "dup_in_batch_confirmed",
        (F.col("fp_row_num") > 1) & F.col("reference_norm").isNotNull(),
    ).withColumn(
        "dup_in_batch_possible",
        (F.col("fp_row_num") > 1) & F.col("reference_norm").isNull(),
    )

    # Level 3: Existing authoritative transactions overlap
    existing_clean = existing_txns_df.select(
        "existing_txn_id",
        "existing_account_id",
        "existing_txn_date",
        "existing_direction",
        "existing_amount",
        F.upper(F.trim(F.col("existing_reference"))).alias("existing_ref_norm"),
    )

    # Join by account + date + direction + amount
    joined = df.join(
        existing_clean,
        (df["account_id"] == existing_clean["existing_account_id"])
        & (df["transaction_date"] == existing_clean["existing_txn_date"])
        & (df["direction"] == existing_clean["existing_direction"])
        & (df["amount"] == existing_clean["existing_amount"]),
        how="left",
    )

    # Collapse multiple matches deterministically per source_record_id
    w_src = Window.partitionBy("source_record_id").orderBy(
        F.col("existing_txn_id").asc_nulls_last()
    )
    joined = (
        joined.withColumn(
            "ref_exact_match",
            F.col("existing_txn_id").isNotNull()
            & F.col("reference_norm").isNotNull()
            & (F.col("reference_norm") == F.col("existing_ref_norm")),
        )
        .withColumn(
            "possible_existing_match",
            F.col("existing_txn_id").isNotNull() & (~F.col("ref_exact_match")),
        )
        .withColumn("_match_rn", F.row_number().over(w_src))
        .filter(F.col("_match_rn") == 1)
        .drop("_match_rn")
    )

    disposition = (
        F.when(F.col("has_blocking_error"), F.lit("rejected"))
        .when(
            F.col("dup_prior_source") | F.col("dup_in_batch_confirmed") | F.col("ref_exact_match"),
            F.lit("duplicate"),
        )
        .when(
            F.col("has_review_warning")
            | F.col("dup_in_batch_possible")
            | F.col("possible_existing_match"),
            F.lit("review_required"),
        )
        .otherwise(F.lit("accepted"))
    )

    dup_codes = F.array_compact(
        F.array(
            F.when(F.col("dup_prior_source"), F.lit("DUPLICATE_SOURCE_RECORD")),
            F.when(F.col("dup_in_batch_confirmed"), F.lit("DUPLICATE_IN_BATCH_REFERENCE")),
            F.when(F.col("ref_exact_match"), F.lit("DUPLICATE_EXISTING_TRANSACTION_REF")),
            F.when(F.col("dup_in_batch_possible"), F.lit("POSSIBLE_DUPLICATE_IN_BATCH")),
            F.when(F.col("possible_existing_match"), F.lit("POSSIBLE_DUPLICATE_EXISTING")),
        )
    )

    return joined.withColumn("dup_codes", dup_codes).withColumn("disposition", disposition)
