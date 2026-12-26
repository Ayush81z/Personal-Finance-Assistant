from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.documents.models import Document, ImportBatch, ImportRecord
from app.modules.etl.models import EtlRun
from app.modules.imports.models import ImportAppliedRecord, ImportApprovalAudit


class ImportsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_batch(
        self, user_id: UUID, batch_id: UUID, *, for_update: bool = False
    ) -> ImportBatch | None:
        stmt = select(ImportBatch).where(
            ImportBatch.id == batch_id,
            ImportBatch.user_id == user_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self._session.scalar(stmt)

    def get_document(self, user_id: UUID, document_id: UUID) -> Document | None:
        return self._session.scalar(
            select(Document).where(Document.id == document_id, Document.user_id == user_id)
        )

    def list_records(self, batch_id: UUID) -> list[ImportRecord]:
        return list(
            self._session.scalars(
                select(ImportRecord)
                .where(ImportRecord.import_id == batch_id)
                .order_by(ImportRecord.source_row_number.asc())
            )
        )

    def get_record(self, user_id: UUID, batch_id: UUID, record_id: UUID) -> ImportRecord | None:
        return self._session.scalar(
            select(ImportRecord)
            .join(ImportBatch, ImportBatch.id == ImportRecord.import_id)
            .where(
                ImportRecord.id == record_id,
                ImportRecord.import_id == batch_id,
                ImportBatch.user_id == user_id,
            )
        )

    def get_latest_etl_run(self, user_id: UUID, batch_id: UUID) -> EtlRun | None:
        return self._session.scalar(
            select(EtlRun)
            .where(EtlRun.user_id == user_id, EtlRun.import_batch_id == batch_id)
            .order_by(EtlRun.started_at.desc())
            .limit(1)
        )

    def get_audit_by_idempotency(
        self, user_id: UUID, idempotency_key: str
    ) -> ImportApprovalAudit | None:
        return self._session.scalar(
            select(ImportApprovalAudit).where(
                ImportApprovalAudit.user_id == user_id,
                ImportApprovalAudit.idempotency_key == idempotency_key,
            )
        )

    def list_audits(self, user_id: UUID, batch_id: UUID) -> list[ImportApprovalAudit]:
        return list(
            self._session.scalars(
                select(ImportApprovalAudit)
                .where(
                    ImportApprovalAudit.user_id == user_id,
                    ImportApprovalAudit.import_batch_id == batch_id,
                )
                .order_by(ImportApprovalAudit.created_at.desc())
            )
        )

    def list_active_applied_records(
        self, user_id: UUID, batch_id: UUID
    ) -> list[ImportAppliedRecord]:
        return list(
            self._session.scalars(
                select(ImportAppliedRecord)
                .where(
                    ImportAppliedRecord.user_id == user_id,
                    ImportAppliedRecord.import_batch_id == batch_id,
                    ImportAppliedRecord.reversed_at.is_(None),
                )
                .order_by(ImportAppliedRecord.created_at.asc())
            )
        )
