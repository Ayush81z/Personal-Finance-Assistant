import json
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from app.core.config import Settings
from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.logging import get_logger
from app.modules.documents.models import Document, ImportBatch, ImportRecord
from app.modules.etl.deduplication import deduplicate_records
from app.modules.etl.models import EtlRun
from app.modules.etl.reconciliation import reconcile_bank_statement
from app.modules.etl.schemas import (
    EXISTING_TXN_SCHEMA,
    EXTRACTION_INPUT_SCHEMA,
    PRIOR_STAGED_SCHEMA,
    EtlRunResponse,
    EtlTriggerResponse,
)
from app.modules.etl.spark_session import build_spark_session
from app.modules.etl.transforms import transform_extraction_records
from app.modules.etl.validation import validate_transformed_records
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.finance.models import Transaction
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

logger = get_logger(__name__)
PIPELINE_VERSION = "1.0.0"


def run_etl_for_import_batch(
    session: Session,
    import_batch_id: UUID,
    settings: Settings,
    *,
    user_id: UUID | None = None,
    spark: SparkSession | None = None,
) -> EtlTriggerResponse:
    """Execute PySpark batch ETL for an import batch and persist staging records."""
    batch = session.scalar(select(ImportBatch).where(ImportBatch.id == import_batch_id))
    if batch is None or (user_id is not None and batch.user_id != user_id):
        raise ResourceNotFoundError("Import batch not found.")

    if batch.document_id is None:
        raise InvalidRequestError("Import batch has no associated document.")

    doc = session.scalar(
        select(Document).where(Document.id == batch.document_id, Document.user_id == batch.user_id)
    )
    if doc is None:
        raise ResourceNotFoundError("Document for import batch not found.")

    ext_run = session.scalar(
        select(ExtractionRun)
        .where(
            ExtractionRun.document_id == doc.id,
            ExtractionRun.user_id == batch.user_id,
            ExtractionRun.extraction_status != "running",
        )
        .order_by(ExtractionRun.started_at.desc(), ExtractionRun.id.desc())
        .limit(1)
    )
    if ext_run is None:
        raise InvalidRequestError("Document has no completed extraction run for ETL.")

    ext_records = list(
        session.scalars(
            select(ExtractedRecord)
            .where(
                ExtractedRecord.extraction_run_id == ext_run.id,
                ExtractedRecord.user_id == batch.user_id,
            )
            .order_by(ExtractedRecord.sequence_number.asc())
        )
    )

    started_perf = time.perf_counter()
    etl_run = EtlRun(
        user_id=batch.user_id,
        import_batch_id=batch.id,
        pipeline_version=PIPELINE_VERSION,
        processing_status="running",
        input_record_count=0,
        accepted_count=0,
        duplicate_count=0,
        review_required_count=0,
        rejected_count=0,
        reconciliation_status="not_assessable",
        reconciliation_results={},
        validation_failures=[],
        duration_ms=0,
    )
    session.add(etl_run)
    session.flush()

    owns_spark = spark is None
    active_spark = spark or build_spark_session(settings)

    try:
        doc_meta = ext_run.document_metadata or {}
        stmt_start = doc_meta.get("statement_start_date")
        stmt_end = doc_meta.get("statement_end_date")
        account_id_str = str(doc.account_id) if doc.account_id else None

        input_rows = [
            (
                str(r.id),
                str(ext_run.id),
                str(doc.id),
                str(batch.id),
                int(r.sequence_number),
                r.record_type,
                r.source_page,
                r.source_row,
                r.source_sheet,
                json.dumps(r.raw_values),
                json.dumps(r.candidate_values),
                bool(r.review_required),
                json.dumps(r.warnings),
                account_id_str,
                stmt_start,
                stmt_end,
            )
            for r in ext_records
        ]

        # Prior staged records from OTHER batches of the same user (keeps current batch rerun idempotent)
        prior_rows_db = session.execute(
            select(
                ImportRecord.import_id,
                ImportRecord.raw_payload,
                ImportRecord.record_fingerprint,
            )
            .join(ImportBatch, ImportBatch.id == ImportRecord.import_id)
            .where(ImportBatch.user_id == batch.user_id, ImportRecord.import_id != batch.id)
        ).all()
        prior_rows = [
            (
                str(imp_id),
                raw_p.get("_source_record_id") if isinstance(raw_p, dict) else None,
                fp,
            )
            for imp_id, raw_p, fp in prior_rows_db
        ]

        existing_txns_db = session.scalars(
            select(Transaction).where(
                Transaction.user_id == batch.user_id,
                Transaction.archived_at.is_(None),
            )
        ).all()
        existing_txn_rows = [
            (
                str(t.id),
                str(t.account_id),
                t.transaction_date,
                t.direction,
                Decimal(str(t.amount)).quantize(Decimal("0.01")),
                t.external_reference,
            )
            for t in existing_txns_db
        ]

        input_df = active_spark.createDataFrame(input_rows, schema=EXTRACTION_INPUT_SCHEMA)
        prior_df = active_spark.createDataFrame(prior_rows, schema=PRIOR_STAGED_SCHEMA)
        existing_df = active_spark.createDataFrame(existing_txn_rows, schema=EXISTING_TXN_SCHEMA)

        transformed_df = transform_extraction_records(input_df)
        validated_df = validate_transformed_records(transformed_df)
        deduped_df = deduplicate_records(validated_df, prior_df, existing_df)

        reconciliation = reconcile_bank_statement(
            deduped_df,
            opening_balance_str=doc_meta.get("opening_balance"),
            reported_closing_str=doc_meta.get("closing_balance"),
            tolerance_str=settings.etl_reconciliation_tolerance,
        )

        # Aggregate disposition counts in Spark
        counts_rows = deduped_df.groupBy("disposition").agg(F.count("*").alias("cnt")).collect()
        counts_map = {r["disposition"]: int(r["cnt"]) for r in counts_rows}
        accepted_cnt = counts_map.get("accepted", 0)
        duplicate_cnt = counts_map.get("duplicate", 0)
        review_cnt = counts_map.get("review_required", 0)
        rejected_cnt = counts_map.get("rejected", 0)

        staged_rows = deduped_df.orderBy(F.col("sequence_number").asc()).collect()

        # Replace staging rows for this batch idempotently inside DB transaction
        session.execute(delete(ImportRecord).where(ImportRecord.import_id == batch.id))

        validation_failures: list[dict[str, Any]] = []
        for row in staged_rows:
            codes = (
                list(row["blocking_codes"] or [])
                + list(row["warning_codes"] or [])
                + list(row["dup_codes"] or [])
            )
            disp = row["disposition"]
            raw_payload = json.loads(row["raw_json"])
            raw_payload["_source_record_id"] = row["source_record_id"]
            raw_payload["_extraction_run_id"] = row["extraction_run_id"]

            transformed_payload = {
                "record_type": row["record_type"],
                "transaction_date": (
                    row["transaction_date"].isoformat() if row["transaction_date"] else None
                ),
                "description": row["description_clean"],
                "reference": row["reference_norm"],
                "direction": row["direction"],
                "amount": str(row["amount"]) if row["amount"] is not None else None,
                "debit_amount": str(row["debit_amount"])
                if row["debit_amount"] is not None
                else None,
                "credit_amount": str(row["credit_amount"])
                if row["credit_amount"] is not None
                else None,
                "running_balance": (
                    str(row["running_balance"]) if row["running_balance"] is not None else None
                ),
                "currency": row["currency"],
                "account_id": row["account_id"],
                "source_page": row["source_page"],
                "source_row": row["source_row"],
                "source_sheet": row["source_sheet"],
            }

            err_obj = {"codes": codes} if codes else None
            if disp in {"rejected", "review_required"} and codes:
                validation_failures.append(
                    {
                        "sequence_number": int(row["sequence_number"]),
                        "disposition": disp,
                        "codes": codes,
                    }
                )

            matched_txn_uuid = (
                UUID(row["existing_txn_id"])
                if row["existing_txn_id"] and disp in {"duplicate", "review_required"}
                else None
            )

            session.add(
                ImportRecord(
                    import_id=batch.id,
                    source_row_number=int(row["sequence_number"]),
                    raw_payload=raw_payload,
                    transformed_payload=transformed_payload,
                    record_fingerprint=row["record_fingerprint"],
                    validation_status=disp,
                    validation_errors=err_obj,
                    matched_transaction_id=matched_txn_uuid,
                )
            )

        recon_status = reconciliation["reconciliation_status"]
        if rejected_cnt > 0 or review_cnt > 0 or recon_status == "mismatched":
            batch_status = "awaiting_review"
            etl_status = (
                "review_required"
                if (review_cnt > 0 or recon_status == "mismatched")
                else "partially_completed"
            )
        else:
            batch_status = "ready_for_import"
            etl_status = "completed"

        duration_ms = max(1, int((time.perf_counter() - started_perf) * 1000))
        now_utc = datetime.now(UTC)

        batch.total_records = len(staged_rows)
        batch.accepted_records = accepted_cnt
        batch.duplicate_records = duplicate_cnt
        batch.rejected_records = rejected_cnt
        batch.review_required_records = review_cnt
        batch.processing_status = batch_status
        batch.completed_at = now_utc
        batch.error_summary = (
            "Statement reconciliation mismatch detected." if recon_status == "mismatched" else None
        )

        etl_run.processing_status = etl_status
        etl_run.input_record_count = len(staged_rows)
        etl_run.accepted_count = accepted_cnt
        etl_run.duplicate_count = duplicate_cnt
        etl_run.review_required_count = review_cnt
        etl_run.rejected_count = rejected_cnt
        etl_run.reconciliation_status = recon_status
        etl_run.reconciliation_results = reconciliation
        etl_run.validation_failures = validation_failures[:100]
        etl_run.duration_ms = duration_ms
        etl_run.completed_at = now_utc

        session.flush()
        _write_etl_artifacts(
            settings=settings,
            batch_id=batch.id,
            etl_run_id=etl_run.id,
            staged_df=deduped_df,
            staged_rows=staged_rows,
            reconciliation=reconciliation,
            validation_failures=validation_failures,
        )
        logger.info(
            "PySpark ETL finished batch_id=%s etl_run_id=%s status=%s total=%s accepted=%s dup=%s review=%s rejected=%s recon=%s duration_ms=%s",
            batch.id,
            etl_run.id,
            etl_status,
            len(staged_rows),
            accepted_cnt,
            duplicate_cnt,
            review_cnt,
            rejected_cnt,
            recon_status,
            duration_ms,
        )
        return EtlTriggerResponse(
            etl_run=EtlRunResponse.model_validate(etl_run),
            import_batch_status=batch.processing_status,
        )
    except Exception as exc:
        etl_run.processing_status = "failed"
        etl_run.error_summary = f"ETL execution failed ({type(exc).__name__})."
        etl_run.duration_ms = max(1, int((time.perf_counter() - started_perf) * 1000))
        etl_run.completed_at = datetime.now(UTC)
        batch.processing_status = "failed"
        batch.error_summary = etl_run.error_summary
        session.flush()
        raise
    finally:
        if owns_spark:
            active_spark.stop()


def _write_etl_artifacts(
    *,
    settings: Settings,
    batch_id: UUID,
    etl_run_id: UUID,
    staged_df: Any,
    staged_rows: list[Any],
    reconciliation: dict[str, Any],
    validation_failures: list[dict[str, Any]],
) -> None:
    """Persist Silver Parquet, quarantined JSON, and reconciliation report for inspection."""
    artifact_dir = Path(settings.etl_artifacts_root) / str(batch_id)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    silver_path = artifact_dir / "silver_transformed.parquet"
    try:
        staged_df.write.mode("overwrite").parquet(str(silver_path))
    except Exception as exc:
        # Windows local runs without Hadoop winutils.exe cannot write native Parquet; Linux/Docker succeeds.
        logger.warning(
            "Unable to write Silver Parquet at %s (%s); continuing with JSON artifacts.",
            silver_path,
            type(exc).__name__,
        )

    quarantined = [
        {
            "sequence_number": int(row["sequence_number"]),
            "disposition": row["disposition"],
            "validation_codes": (
                list(row["blocking_codes"] or [])
                + list(row["warning_codes"] or [])
                + list(row["dup_codes"] or [])
            ),
            "transaction_date": row["transaction_date"].isoformat()
            if row["transaction_date"] is not None
            else None,
            "direction": row["direction"],
            "debit_amount": str(row["debit_amount"]) if row["debit_amount"] is not None else None,
            "credit_amount": str(row["credit_amount"]) if row["credit_amount"] is not None else None,
            "record_fingerprint": row["record_fingerprint"],
        }
        for row in staged_rows
        if row["disposition"] in {"rejected", "review_required"}
    ]
    (artifact_dir / "quarantined_records.json").write_text(
        json.dumps(
            {
                "import_batch_id": str(batch_id),
                "etl_run_id": str(etl_run_id),
                "quarantined_count": len(quarantined),
                "records": quarantined,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    (artifact_dir / "reconciliation_report.json").write_text(
        json.dumps(
            {
                "import_batch_id": str(batch_id),
                "etl_run_id": str(etl_run_id),
                "reconciliation": reconciliation,
                "validation_failures": validation_failures[:100],
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
