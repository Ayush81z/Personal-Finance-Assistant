from datetime import UTC, datetime
from uuid import UUID

from app.core.config import Settings
from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.pagination import PaginatedResponse, PaginationParams
from app.modules.documents.models import (
    DataSource,
    DocumentAssetLink,
    DocumentCommitmentLink,
    DocumentGoalLink,
    DocumentIncomeSourceLink,
    DocumentLiabilityLink,
    DocumentTransactionLink,
)
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.schemas import (
    DataSourceCreate,
    DataSourceResponse,
    DataSourceUpdate,
    DocumentLinkCreate,
    DocumentLinkResponse,
    DocumentResponse,
    DocumentUpdate,
    ImportBatchResponse,
    ImportRecordResponse,
)
from app.modules.finance.repository import FinanceRepository
from app.modules.twin.repository import TwinRepository
from sqlalchemy.orm import Session


class DocumentsService:
    def __init__(
        self,
        session: Session,
        repo: DocumentsRepository,
        finance_repo: FinanceRepository,
        twin_repo: TwinRepository,
    ) -> None:
        self._session = session
        self._repo = repo
        self._finance_repo = finance_repo
        self._twin_repo = twin_repo

    # --- Documents ---
    def list_documents(
        self,
        user_id: UUID,
        params: PaginationParams,
        *,
        document_type: str | None = None,
        verification_status: str | None = None,
    ) -> PaginatedResponse[DocumentResponse]:
        rows, total = self._repo.list_documents(
            user_id,
            document_type=document_type,
            verification_status=verification_status,
            offset=params.offset,
            limit=params.page_size,
        )
        return PaginatedResponse.create(
            items=[DocumentResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get_document(self, user_id: UUID, document_id: UUID) -> DocumentResponse:
        doc = self._repo.get_document(user_id, document_id)
        if doc is None:
            raise ResourceNotFoundError("Document not found.")
        return DocumentResponse.model_validate(doc)

    def update_document(
        self, user_id: UUID, document_id: UUID, payload: DocumentUpdate
    ) -> DocumentResponse:
        doc = self._repo.get_document(user_id, document_id)
        if doc is None:
            raise ResourceNotFoundError("Document not found.")
        data = payload.model_dump(exclude_unset=True)
        p_start = data.get("period_start", doc.period_start)
        p_end = data.get("period_end", doc.period_end)
        if p_start and p_end and p_end < p_start:
            raise InvalidRequestError("period_end cannot precede period_start.")
        for field, value in data.items():
            setattr(doc, field, value.strip() if isinstance(value, str) else value)
        self._session.flush()
        return DocumentResponse.model_validate(doc)

    def archive_document(self, user_id: UUID, document_id: UUID) -> None:
        doc = self._repo.get_document(user_id, document_id)
        if doc is None:
            raise ResourceNotFoundError("Document not found.")
        doc.archived_at = datetime.now(UTC)
        doc.processing_status = "archived"
        self._session.flush()

    def list_document_links(self, user_id: UUID, document_id: UUID) -> list[DocumentLinkResponse]:
        if self._repo.get_document(user_id, document_id) is None:
            raise ResourceNotFoundError("Document not found.")
        return [
            DocumentLinkResponse(**item)
            for item in self._repo.list_all_links_for_document(user_id, document_id)
        ]

    def create_document_link(
        self, user_id: UUID, document_id: UUID, payload: DocumentLinkCreate
    ) -> DocumentLinkResponse:
        if self._repo.get_document(user_id, document_id) is None:
            raise ResourceNotFoundError("Document not found.")

        rec_id = payload.record_id
        link_row: object
        if payload.record_type == "transaction":
            if self._finance_repo.get_transaction(user_id, rec_id) is None:
                raise ResourceNotFoundError("Transaction not found.")
            link_row = DocumentTransactionLink(
                user_id=user_id, document_id=document_id, transaction_id=rec_id
            )
        elif payload.record_type == "income_source":
            if self._finance_repo.get_income_source(user_id, rec_id) is None:
                raise ResourceNotFoundError("Income source not found.")
            link_row = DocumentIncomeSourceLink(
                user_id=user_id, document_id=document_id, income_source_id=rec_id
            )
        elif payload.record_type == "commitment":
            if self._finance_repo.get_commitment(user_id, rec_id) is None:
                raise ResourceNotFoundError("Recurring commitment not found.")
            link_row = DocumentCommitmentLink(
                user_id=user_id, document_id=document_id, commitment_id=rec_id
            )
        elif payload.record_type == "asset":
            if self._twin_repo.get_asset(user_id, rec_id) is None:
                raise ResourceNotFoundError("Asset not found.")
            link_row = DocumentAssetLink(user_id=user_id, document_id=document_id, asset_id=rec_id)
        elif payload.record_type == "liability":
            if self._twin_repo.get_liability(user_id, rec_id) is None:
                raise ResourceNotFoundError("Liability not found.")
            link_row = DocumentLiabilityLink(
                user_id=user_id, document_id=document_id, liability_id=rec_id
            )
        else:
            if self._twin_repo.get_goal(user_id, rec_id) is None:
                raise ResourceNotFoundError("Financial goal not found.")
            link_row = DocumentGoalLink(user_id=user_id, document_id=document_id, goal_id=rec_id)

        self._session.add(link_row)
        self._session.flush()
        return DocumentLinkResponse(
            id=getattr(link_row, "id"),  # noqa: B009
            document_id=document_id,
            record_type=payload.record_type,
            record_id=rec_id,
            created_at=getattr(link_row, "created_at"),  # noqa: B009
        )

    def delete_document_link(self, user_id: UUID, document_id: UUID, link_id: UUID) -> None:
        if self._repo.get_document(user_id, document_id) is None:
            raise ResourceNotFoundError("Document not found.")
        deleted = self._repo.delete_link_by_id(user_id, document_id, link_id)
        if not deleted:
            raise ResourceNotFoundError("Document link not found.")

    # --- Data Sources & Imports ---
    def list_data_sources(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[DataSourceResponse]:
        rows, total = self._repo.list_data_sources(
            user_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[DataSourceResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def create_data_source(self, user_id: UUID, payload: DataSourceCreate) -> DataSourceResponse:
        if payload.linked_account_id:
            acc = self._finance_repo.get_account(user_id, payload.linked_account_id)
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")
        src = DataSource(
            user_id=user_id,
            source_name=payload.source_name.strip(),
            source_type=payload.source_type.strip(),
            linked_account_id=payload.linked_account_id,
            status="active",
        )
        self._session.add(src)
        self._session.flush()
        return DataSourceResponse.model_validate(src)

    def get_data_source(self, user_id: UUID, source_id: UUID) -> DataSourceResponse:
        src = self._repo.get_data_source(user_id, source_id)
        if src is None or src.status == "archived":
            raise ResourceNotFoundError("Data source not found.")
        return DataSourceResponse.model_validate(src)

    def update_data_source(
        self, user_id: UUID, source_id: UUID, payload: DataSourceUpdate
    ) -> DataSourceResponse:
        src = self._repo.get_data_source(user_id, source_id)
        if src is None or src.status == "archived":
            raise ResourceNotFoundError("Data source not found.")
        data = payload.model_dump(exclude_unset=True)
        if data.get("linked_account_id"):
            acc = self._finance_repo.get_account(user_id, data["linked_account_id"])
            if acc is None or acc.archived_at is not None:
                raise ResourceNotFoundError("Linked financial account not found.")
        for field, value in data.items():
            setattr(src, field, value.strip() if isinstance(value, str) else value)
        self._session.flush()
        return DataSourceResponse.model_validate(src)

    def archive_data_source(self, user_id: UUID, source_id: UUID) -> None:
        src = self._repo.get_data_source(user_id, source_id)
        if src is None or src.status == "archived":
            raise ResourceNotFoundError("Data source not found.")
        src.status = "archived"
        self._session.flush()

    def list_imports(
        self, user_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ImportBatchResponse]:
        rows, total = self._repo.list_import_batches(
            user_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[ImportBatchResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    def get_import(self, user_id: UUID, import_id: UUID) -> ImportBatchResponse:
        batch = self._repo.get_import_batch(user_id, import_id)
        if batch is None:
            raise ResourceNotFoundError("Import batch not found.")
        return ImportBatchResponse.model_validate(batch)

    def dispatch_import(
        self, user_id: UUID, import_id: UUID, settings: Settings | None = None
    ) -> ImportBatchResponse:
        from app.core.config import get_settings
        from app.core.exceptions import InvalidRequestError
        from app.infrastructure.airflow import AirflowClient, AirflowClientError

        batch = self._repo.get_import_batch(user_id, import_id)
        if batch is None:
            raise ResourceNotFoundError("Import batch not found.")
        if batch.document_id is None:
            raise InvalidRequestError("Import batch has no associated document to dispatch.")
        if batch.processing_status in ("extracting", "transforming", "importing", "completed"):
            raise InvalidRequestError(
                f"Import batch cannot be dispatched from status '{batch.processing_status}'."
            )

        active_settings = settings or get_settings()
        try:
            dag_run_id = AirflowClient(active_settings).trigger_ingestion_dag(batch.id)
        except AirflowClientError as exc:
            batch.dispatch_status = "dispatch_failed"
            self._session.flush()
            raise InvalidRequestError(f"Airflow is unavailable: {exc}") from exc

        batch.airflow_dag_run_id = dag_run_id
        batch.dispatch_status = "dispatched"
        batch.processing_status = "queued"
        self._session.flush()
        return ImportBatchResponse.model_validate(batch)

    def list_import_records(
        self, user_id: UUID, import_id: UUID, params: PaginationParams
    ) -> PaginatedResponse[ImportRecordResponse]:
        if self._repo.get_import_batch(user_id, import_id) is None:
            raise ResourceNotFoundError("Import batch not found.")
        rows, total = self._repo.list_import_records(
            import_id, offset=params.offset, limit=params.page_size
        )
        return PaginatedResponse.create(
            items=[ImportRecordResponse.model_validate(r) for r in rows],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
