from uuid import UUID

from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from sqlalchemy import func, select
from sqlalchemy.orm import Session


class ExtractionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def has_running_extraction(self, user_id: UUID, document_id: UUID) -> bool:
        existing = self._session.scalar(
            select(ExtractionRun.id)
            .where(
                ExtractionRun.user_id == user_id,
                ExtractionRun.document_id == document_id,
                ExtractionRun.extraction_status == "running",
            )
            .limit(1)
        )
        return existing is not None

    def list_runs_for_document(
        self, user_id: UUID, document_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[ExtractionRun], int]:
        base = select(ExtractionRun).where(
            ExtractionRun.user_id == user_id,
            ExtractionRun.document_id == document_id,
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ExtractionRun.started_at.desc(), ExtractionRun.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_run(self, user_id: UUID, run_id: UUID) -> ExtractionRun | None:
        return self._session.scalar(
            select(ExtractionRun).where(
                ExtractionRun.id == run_id,
                ExtractionRun.user_id == user_id,
            )
        )

    def list_records_for_run(
        self, user_id: UUID, run_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[ExtractedRecord], int]:
        base = select(ExtractedRecord).where(
            ExtractedRecord.user_id == user_id,
            ExtractedRecord.extraction_run_id == run_id,
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ExtractedRecord.sequence_number.asc(), ExtractedRecord.id.asc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total
