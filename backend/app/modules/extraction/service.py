import json
import os
import shutil
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.core.config import Settings
from app.core.exceptions import ResourceNotFoundError
from app.core.logging import get_logger
from app.core.pagination import PaginatedResponse, PaginationParams
from app.infrastructure.storage import LocalStorageProvider, StorageNotFoundError, StorageProvider
from app.modules.documents.repository import DocumentsRepository
from app.modules.extraction.exceptions import (
    ExtractionConflictError,
    ExtractionError,
    OCRUnavailableError,
)
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.extraction.registry import (
    detect_category_mismatch_warning,
    get_extractor,
    get_parser,
)
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.schemas import (
    ExtractedRecordDTO,
    ExtractionRunResponse,
    ExtractionTriggerResponse,
)
from sqlalchemy.orm import Session

logger = get_logger(__name__)


class ExtractionService:
    """HTTP-independent extraction orchestrator (reusable by Airflow in Checkpoint C)."""

    def __init__(
        self,
        session: Session,
        doc_repo: DocumentsRepository,
        extraction_repo: ExtractionRepository,
        storage: StorageProvider,
        settings: Settings,
    ) -> None:
        self._session = session
        self._doc_repo = doc_repo
        self._repo = extraction_repo
        self._storage = storage
        self._settings = settings

    def extract_document(self, user_id: UUID, document_id: UUID) -> ExtractionTriggerResponse:
        doc = self._doc_repo.get_document(user_id, document_id)
        if doc is None or not doc.storage_reference:
            raise ResourceNotFoundError("Document not found.")

        if doc.processing_status == "extracting" or self._repo.has_running_extraction(
            user_id, document_id
        ):
            raise ExtractionConflictError()

        if not self._storage.exists(doc.storage_reference):
            raise ResourceNotFoundError("Document binary not found in storage.")

        batch = self._doc_repo.get_latest_import_batch_for_document(user_id, doc.id)
        ext = (doc.file_extension or Path(doc.original_filename).suffix.lstrip(".")).lower()

        started_perf = time.perf_counter()
        doc.processing_status = "extracting"
        if batch is not None:
            batch.processing_status = "extracting"

        run = ExtractionRun(
            user_id=user_id,
            document_id=doc.id,
            import_batch_id=batch.id if batch else None,
            document_category=doc.document_type,
            file_format=ext,
            extraction_method="pending",
            extractor_version="1.0.0",
            parser_profile="pending",
            parser_version="1.0.0",
            extraction_status="running",
            document_metadata={},
            warnings=[],
            unmapped_fields=[],
            total_records=0,
            review_required_count=0,
            duration_ms=0,
        )
        self._session.add(run)
        self._session.flush()

        tmp_dir = (
            self._storage.root_dir / ".tmp"
            if isinstance(self._storage, LocalStorageProvider)
            else Path(tempfile.gettempdir())
        )
        tmp_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix="extract_", suffix=f".{ext}", dir=str(tmp_dir))
        os.close(fd)
        tmp_path = Path(tmp_name)

        try:
            try:
                with (
                    self._storage.open_stream(doc.storage_reference) as src,
                    tmp_path.open("wb") as dst,
                ):
                    shutil.copyfileobj(src, dst)
            except StorageNotFoundError as exc:
                raise ResourceNotFoundError(
                    "Document file could not be opened from storage."
                ) from exc

            extractor = get_extractor(ext)
            raw_output = extractor.extract(tmp_path, self._settings)

            parser = get_parser(doc.document_type)
            parsed = parser.parse(raw_output, doc.document_type)

            mismatch = detect_category_mismatch_warning(raw_output, doc.document_type)
            if mismatch:
                parsed.warnings.append(mismatch)
                if parsed.extraction_status == "extracted":
                    parsed.extraction_status = "review_required"

            duration_ms = max(1, int((time.perf_counter() - started_perf) * 1000))
            review_count = sum(1 for r in parsed.records if r.review_required)

            run.extraction_method = raw_output.extraction_method
            run.extractor_version = raw_output.extractor_version
            run.parser_profile = parsed.parser_profile
            run.parser_version = parsed.parser_version
            run.extraction_status = parsed.extraction_status
            run.document_metadata = parsed.document_metadata
            run.warnings = parsed.warnings
            run.unmapped_fields = parsed.unmapped_fields
            run.total_records = len(parsed.records)
            run.review_required_count = review_count
            run.duration_ms = duration_ms
            run.completed_at = datetime.now(UTC)

            record_rows: list[ExtractedRecord] = []
            for idx, item in enumerate(parsed.records, start=1):
                rec = ExtractedRecord(
                    user_id=user_id,
                    extraction_run_id=run.id,
                    sequence_number=idx,
                    record_type=item.record_type,
                    raw_values=item.raw_values,
                    candidate_values=item.candidate_values,
                    source_page=item.source_page,
                    source_row=item.source_row,
                    source_sheet=item.source_sheet,
                    quality_score=item.quality_score,
                    quality_status=item.quality_status,
                    missing_fields=item.missing_fields,
                    warnings=item.warnings,
                    review_required=item.review_required,
                )
                self._session.add(rec)
                record_rows.append(rec)

            # Update document & batch lifecycle (never 'completed' until ETL load)
            next_doc_status = (
                "review_required"
                if parsed.extraction_status
                in {"review_required", "unsupported_layout", "partially_extracted"}
                else "extracted"
            )
            doc.processing_status = next_doc_status
            if batch is not None:
                batch.processing_status = next_doc_status

            self._session.flush()
            if batch is not None:
                self._write_bronze_artifact(batch.id, run, record_rows)
            logger.info(
                "Extraction finished document_id=%s run_id=%s status=%s records=%s duration_ms=%s",
                doc.id,
                run.id,
                run.extraction_status,
                run.total_records,
                duration_ms,
            )
            return ExtractionTriggerResponse(
                run=ExtractionRunResponse.model_validate(run),
                records_preview=[ExtractedRecordDTO.model_validate(r) for r in record_rows[:50]],
            )

        except OCRUnavailableError as exc:
            self._mark_run_failed(doc, batch, run, "ocr_unavailable", exc.message, started_perf)
            raise
        except ExtractionError as exc:
            self._mark_run_failed(doc, batch, run, exc.code, exc.message, started_perf)
            raise
        except Exception as exc:
            self._mark_run_failed(
                doc,
                batch,
                run,
                "extraction_failed",
                f"Document extraction failed ({type(exc).__name__}).",
                started_perf,
            )
            raise ExtractionError(f"Document extraction failed ({type(exc).__name__}).") from exc
        finally:
            tmp_path.unlink(missing_ok=True)

    def _write_bronze_artifact(
        self, batch_id: UUID, run: ExtractionRun, record_rows: list[ExtractedRecord]
    ) -> None:
        artifact_dir = Path(self._settings.etl_artifacts_root) / str(batch_id)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        bronze_payload = {
            "import_batch_id": str(batch_id),
            "extraction_run_id": str(run.id),
            "document_id": str(run.document_id),
            "document_category": run.document_category,
            "file_format": run.file_format,
            "extraction_method": run.extraction_method,
            "extraction_status": run.extraction_status,
            "total_records": len(record_rows),
            "records": [
                {
                    "sequence_number": row.sequence_number,
                    "record_type": row.record_type,
                    "source_page": row.source_page,
                    "source_row": row.source_row,
                    "source_sheet": row.source_sheet,
                    "raw_values": row.raw_values,
                    "candidate_values": row.candidate_values,
                    "missing_fields": row.missing_fields,
                    "warnings": row.warnings,
                    "review_required": row.review_required,
                }
                for row in record_rows
            ],
        }
        (artifact_dir / "bronze_extracted.json").write_text(
            json.dumps(bronze_payload, indent=2, default=str),
            encoding="utf-8",
        )

    def _mark_run_failed(
        self,
        doc,
        batch,
        run: ExtractionRun,
        code: str,
        message: str,
        started_perf: float,
    ) -> None:
        run.extraction_status = "failed"
        run.error_code = code
        run.error_message = message[:500]
        run.duration_ms = max(1, int((time.perf_counter() - started_perf) * 1000))
        run.completed_at = datetime.now(UTC)
        doc.processing_status = "failed"
        if batch is not None:
            batch.processing_status = "failed"
            batch.error_summary = message[:500]
        self._session.flush()

    def list_runs(
        self, user_id: UUID, document_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ExtractionRunResponse]:
        if self._doc_repo.get_document(user_id, document_id) is None:
            raise ResourceNotFoundError("Document not found.")
        rows, total = self._repo.list_runs_for_document(
            user_id, document_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[ExtractionRunResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def list_run_records(
        self, user_id: UUID, run_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ExtractedRecordDTO]:
        if self._repo.get_run(user_id, run_id) is None:
            raise ResourceNotFoundError("Extraction run not found.")
        rows, total = self._repo.list_records_for_run(
            user_id, run_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[ExtractedRecordDTO.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
