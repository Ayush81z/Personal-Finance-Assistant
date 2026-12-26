"""CLI helper invoked by Airflow DAG tasks inside the isolated Fiscally Python 3.11 venv."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from uuid import UUID

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundError
from app.db import models as _models  # noqa: F401
from app.db.session import get_database_manager
from app.infrastructure.airflow import AirflowClient
from app.infrastructure.storage import LocalStorageProvider
from app.modules.documents.models import Document, ImportBatch, ImportRecord
from app.modules.documents.repository import DocumentsRepository
from app.modules.extraction.exceptions import ExtractionConflictError, ExtractionError
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.service import ExtractionService
from sqlalchemy import func, select


def _validate(batch_id: UUID, dag_run_id: str) -> dict[str, str]:
    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    storage = LocalStorageProvider(settings.local_storage_root)

    with manager.session_factory() as session:
        batch = session.get(ImportBatch, batch_id)
        if batch is None:
            raise ValueError(f"ImportBatch {batch_id} not found.")
        if batch.document_id is None:
            raise ValueError(f"ImportBatch {batch_id} has no associated document_id.")
        doc = session.get(Document, batch.document_id)
        if doc is None or not doc.storage_reference:
            raise ValueError(f"Document {batch.document_id} not found or missing storage reference.")
        if not storage.exists(doc.storage_reference):
            raise ValueError(f"Stored document binary missing at {doc.storage_reference}.")
        if (
            batch.processing_status in ("extracting", "transforming")
            and batch.airflow_dag_run_id
            and batch.airflow_dag_run_id != dag_run_id
        ):
            raise ValueError(
                f"ImportBatch {batch_id} is already being processed by {batch.airflow_dag_run_id}."
            )

        batch.airflow_dag_run_id = dag_run_id
        batch.dispatch_status = "dispatched"
        if batch.processing_status in ("uploaded", "failed"):
            batch.processing_status = "queued"
        session.commit()
        return {
            "import_batch_id": str(batch.id),
            "document_id": str(doc.id),
            "user_id": str(batch.user_id),
        }


def _extract(batch_id: UUID, document_id: UUID, user_id: UUID) -> dict[str, str]:
    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    storage = LocalStorageProvider(settings.local_storage_root)

    with manager.session_factory() as session:
        doc = session.get(Document, document_id)
        if doc is not None and doc.processing_status == "extracting":
            doc.processing_status = "pending_extraction"
            session.flush()

        service = ExtractionService(
            session=session,
            doc_repo=DocumentsRepository(session),
            extraction_repo=ExtractionRepository(session),
            storage=storage,
            settings=settings,
        )
        try:
            result = service.extract_document(user_id, document_id)
            session.commit()
        except (ExtractionError, ExtractionConflictError, ResourceNotFoundError) as exc:
            session.rollback()
            raise ValueError(f"Non-retryable extraction failure: {exc}") from exc

        return {
            "import_batch_id": str(batch_id),
            "document_id": str(document_id),
            "user_id": str(user_id),
            "extraction_run_id": str(result.run.id),
            "extraction_status": result.run.extraction_status,
        }


def _verify(batch_id: UUID) -> dict[str, object]:
    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with manager.session_factory() as session:
        batch = session.get(ImportBatch, batch_id)
        if batch is None:
            raise ValueError(f"ImportBatch {batch_id} disappeared during ETL.")
        staging_count = session.scalar(
            select(func.count(ImportRecord.id)).where(ImportRecord.import_id == batch_id)
        )
        if (staging_count or 0) != batch.total_records:
            raise RuntimeError(
                f"Staging count mismatch for {batch_id}: "
                f"import_records={staging_count}, batch.total_records={batch.total_records}"
            )

        artifact_dir = Path(settings.etl_artifacts_root) / str(batch_id)
        missing = [
            name
            for name in ("bronze_extracted.json", "reconciliation_report.json")
            if not (artifact_dir / name).exists()
        ]
        if missing:
            raise RuntimeError(f"Missing ETL artifacts in {artifact_dir}: {', '.join(missing)}")

        return {
            "import_batch_id": str(batch_id),
            "total_records": batch.total_records,
            "accepted_records": batch.accepted_records,
            "duplicate_records": batch.duplicate_records,
            "rejected_records": batch.rejected_records,
            "review_required_records": batch.review_required_records,
            "artifact_dir": str(artifact_dir),
        }


def _finalize(batch_id: UUID) -> dict[str, object]:
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with manager.session_factory() as session:
        batch = session.get(ImportBatch, batch_id)
        if batch is None:
            raise ValueError(f"ImportBatch {batch_id} not found at finalization.")

        if batch.rejected_records > 0 or batch.review_required_records > 0:
            final_status = "review_required"
        elif batch.accepted_records > 0 or batch.duplicate_records > 0:
            final_status = "ready_for_import"
        else:
            final_status = "review_required"

        batch.processing_status = final_status
        batch.dispatch_status = "completed"
        if batch.completed_at is None:
            batch.completed_at = datetime.now().astimezone()

        if batch.document_id is not None:
            doc = session.get(Document, batch.document_id)
            if doc is not None:
                doc.processing_status = "extracted"
        session.commit()
        return {
            "import_batch_id": str(batch_id),
            "final_status": final_status,
            "total_records": batch.total_records,
            "accepted_records": batch.accepted_records,
            "duplicate_records": batch.duplicate_records,
            "review_required_records": batch.review_required_records,
            "rejected_records": batch.rejected_records,
        }


def _mark_failed(batch_id: UUID, error_message: str) -> dict[str, str]:
    manager = get_database_manager()
    if manager.session_factory is None:
        return {"status": "skipped"}
    with manager.session_factory() as session:
        batch = session.get(ImportBatch, batch_id)
        if batch is not None:
            batch.processing_status = "failed"
            batch.error_summary = error_message[:2000]
            batch.completed_at = datetime.now().astimezone()
            if batch.document_id is not None:
                doc = session.get(Document, batch.document_id)
                if doc is not None:
                    doc.processing_status = "failed"
        session.commit()
    return {"status": "marked_failed"}


def _recover() -> dict[str, int]:
    settings = get_settings()
    manager = get_database_manager()
    if manager.session_factory is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    client = AirflowClient(settings)
    dispatched = 0
    failed = 0
    with manager.session_factory() as session:
        eligible = list(
            session.scalars(
                select(ImportBatch)
                .where(
                    ImportBatch.document_id.is_not(None),
                    ImportBatch.dispatch_status.in_(("pending_dispatch", "dispatch_failed")),
                    ImportBatch.processing_status.in_(("uploaded", "queued", "pending_extraction")),
                )
                .order_by(ImportBatch.started_at.asc())
                .limit(20)
            ).all()
        )
        for batch in eligible:
            try:
                dag_run_id = client.trigger_ingestion_dag(batch.id)
                batch.airflow_dag_run_id = dag_run_id
                batch.dispatch_status = "dispatched"
                batch.processing_status = "queued"
                dispatched += 1
            except Exception:
                batch.dispatch_status = "dispatch_failed"
                failed += 1
        session.commit()
    return {"dispatched": dispatched, "failed": failed}


def main() -> None:
    parser = argparse.ArgumentParser(description="Fiscally Airflow task CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("--import-batch-id", required=True)
    p_val.add_argument("--dag-run-id", required=True)

    p_ext = sub.add_parser("extract")
    p_ext.add_argument("--import-batch-id", required=True)
    p_ext.add_argument("--document-id", required=True)
    p_ext.add_argument("--user-id", required=True)

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("--import-batch-id", required=True)

    p_fin = sub.add_parser("finalize")
    p_fin.add_argument("--import-batch-id", required=True)

    p_fail = sub.add_parser("mark-failed")
    p_fail.add_argument("--import-batch-id", required=True)
    p_fail.add_argument("--error-message", required=True)

    sub.add_parser("recover")

    args = parser.parse_args()
    try:
        if args.command == "validate":
            out = _validate(UUID(args.import_batch_id), args.dag_run_id)
        elif args.command == "extract":
            out = _extract(UUID(args.import_batch_id), UUID(args.document_id), UUID(args.user_id))
        elif args.command == "verify":
            out = _verify(UUID(args.import_batch_id))
        elif args.command == "finalize":
            out = _finalize(UUID(args.import_batch_id))
        elif args.command == "mark-failed":
            out = _mark_failed(UUID(args.import_batch_id), args.error_message)
        elif args.command == "recover":
            out = _recover()
        else:
            raise RuntimeError(f"Unknown command: {args.command}")
        print(json.dumps(out))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
