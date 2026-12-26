from uuid import UUID

from app.modules.documents.models import (
    DataSource,
    Document,
    DocumentAssetLink,
    DocumentCommitmentLink,
    DocumentGoalLink,
    DocumentIncomeSourceLink,
    DocumentLiabilityLink,
    DocumentTransactionLink,
    ImportBatch,
    ImportRecord,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session


class DocumentsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_documents(
        self,
        user_id: UUID,
        *,
        document_type: str | None = None,
        verification_status: str | None = None,
        include_archived: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Document], int]:
        base = select(Document).where(Document.user_id == user_id)
        if not include_archived:
            base = base.where(Document.archived_at.is_(None))
        if document_type:
            base = base.where(Document.document_type == document_type)
        if verification_status:
            base = base.where(Document.verification_status == verification_status)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(Document.uploaded_at.desc(), Document.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_document(self, user_id: UUID, document_id: UUID) -> Document | None:
        return self._session.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
                Document.archived_at.is_(None),
            )
        )

    def get_active_by_checksum(self, user_id: UUID, file_checksum: str) -> Document | None:
        return self._session.scalar(
            select(Document).where(
                Document.user_id == user_id,
                Document.file_checksum == file_checksum,
                Document.archived_at.is_(None),
            )
        )

    def get_latest_import_batch_for_document(
        self, user_id: UUID, document_id: UUID
    ) -> ImportBatch | None:
        return self._session.scalar(
            select(ImportBatch)
            .where(ImportBatch.user_id == user_id, ImportBatch.document_id == document_id)
            .order_by(ImportBatch.started_at.desc(), ImportBatch.id.desc())
            .limit(1)
        )

    def list_all_links_for_document(self, user_id: UUID, document_id: UUID) -> list[dict]:
        links: list[dict] = []
        mapping = [
            ("transaction", DocumentTransactionLink, "transaction_id"),
            ("income_source", DocumentIncomeSourceLink, "income_source_id"),
            ("commitment", DocumentCommitmentLink, "commitment_id"),
            ("asset", DocumentAssetLink, "asset_id"),
            ("liability", DocumentLiabilityLink, "liability_id"),
            ("goal", DocumentGoalLink, "goal_id"),
        ]
        for rec_type, model, col_name in mapping:
            rows = self._session.scalars(
                select(model).where(model.user_id == user_id, model.document_id == document_id)
            )
            for row in rows:
                links.append(
                    {
                        "id": row.id,
                        "document_id": row.document_id,
                        "record_type": rec_type,
                        "record_id": getattr(row, col_name),
                        "created_at": row.created_at,
                    }
                )
        return links

    def delete_link_by_id(self, user_id: UUID, document_id: UUID, link_id: UUID) -> bool:
        models = [
            DocumentTransactionLink,
            DocumentIncomeSourceLink,
            DocumentCommitmentLink,
            DocumentAssetLink,
            DocumentLiabilityLink,
            DocumentGoalLink,
        ]
        for model in models:
            row = self._session.scalar(
                select(model).where(
                    model.id == link_id,
                    model.document_id == document_id,
                    model.user_id == user_id,
                )
            )
            if row is not None:
                self._session.delete(row)
                self._session.flush()
                return True
        return False

    # --- Data Sources & Imports ---
    def list_data_sources(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[DataSource], int]:
        base = select(DataSource).where(
            DataSource.user_id == user_id, DataSource.status == "active"
        )
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(DataSource.created_at.desc(), DataSource.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_data_source(self, user_id: UUID, source_id: UUID) -> DataSource | None:
        return self._session.scalar(
            select(DataSource).where(DataSource.id == source_id, DataSource.user_id == user_id)
        )

    def list_import_batches(
        self, user_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[ImportBatch], int]:
        base = select(ImportBatch).where(ImportBatch.user_id == user_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ImportBatch.started_at.desc(), ImportBatch.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total

    def get_import_batch(self, user_id: UUID, import_id: UUID) -> ImportBatch | None:
        return self._session.scalar(
            select(ImportBatch).where(ImportBatch.id == import_id, ImportBatch.user_id == user_id)
        )

    def list_import_records(
        self, import_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[ImportRecord], int]:
        base = select(ImportRecord).where(ImportRecord.import_id == import_id)
        total = self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        rows = list(
            self._session.scalars(
                base.order_by(ImportRecord.source_row_number.asc(), ImportRecord.id.asc())
                .offset(offset)
                .limit(limit)
            )
        )
        return rows, total
