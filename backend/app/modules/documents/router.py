from typing import Annotated
from uuid import UUID

from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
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
from app.modules.documents.service import DocumentsService
from app.modules.finance.repository import FinanceRepository
from app.modules.twin.repository import TwinRepository
from app.modules.users.models import User
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter(tags=["documents-and-sources"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> DocumentsService:
    return DocumentsService(
        db,
        DocumentsRepository(db),
        FinanceRepository(db),
        TwinRepository(db),
    )


# --- Documents ---


@router.get("/documents", response_model=PaginatedResponse[DocumentResponse])
def list_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
    document_type: str | None = None,
    verification_status: str | None = None,
) -> PaginatedResponse[DocumentResponse]:
    return service.list_documents(
        current_user.id,
        params,
        document_type=document_type,
        verification_status=verification_status,
    )


@router.get("/documents/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DocumentResponse:
    return service.get_document(current_user.id, document_id)


@router.patch("/documents/{document_id}", response_model=DocumentResponse)
def update_document(
    document_id: UUID,
    payload: DocumentUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DocumentResponse:
    return service.update_document(current_user.id, document_id, payload)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> None:
    service.archive_document(current_user.id, document_id)


@router.get("/documents/{document_id}/links", response_model=list[DocumentLinkResponse])
def list_document_links(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> list[DocumentLinkResponse]:
    return service.list_document_links(current_user.id, document_id)


@router.post(
    "/documents/{document_id}/links",
    response_model=DocumentLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_document_link(
    document_id: UUID,
    payload: DocumentLinkCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DocumentLinkResponse:
    return service.create_document_link(current_user.id, document_id, payload)


@router.delete(
    "/documents/{document_id}/links/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document_link(
    document_id: UUID,
    link_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> None:
    service.delete_document_link(current_user.id, document_id, link_id)


# --- Data Sources & Imports ---


@router.get("/data-sources", response_model=PaginatedResponse[DataSourceResponse])
def list_data_sources(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[DataSourceResponse]:
    return service.list_data_sources(current_user.id, params)


@router.post(
    "/data-sources",
    response_model=DataSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_data_source(
    payload: DataSourceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DataSourceResponse:
    return service.create_data_source(current_user.id, payload)


@router.get("/data-sources/{source_id}", response_model=DataSourceResponse)
def get_data_source(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DataSourceResponse:
    return service.get_data_source(current_user.id, source_id)


@router.patch("/data-sources/{source_id}", response_model=DataSourceResponse)
def update_data_source(
    source_id: UUID,
    payload: DataSourceUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> DataSourceResponse:
    return service.update_data_source(current_user.id, source_id, payload)


@router.delete("/data-sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_data_source(
    source_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> None:
    service.archive_data_source(current_user.id, source_id)


@router.get("/imports", response_model=PaginatedResponse[ImportBatchResponse])
def list_imports(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ImportBatchResponse]:
    return service.list_imports(current_user.id, params)


@router.get("/imports/{import_id}", response_model=ImportBatchResponse)
def get_import(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
) -> ImportBatchResponse:
    return service.get_import(current_user.id, import_id)


@router.get("/imports/{import_id}/records", response_model=PaginatedResponse[ImportRecordResponse])
def list_import_records(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DocumentsService, Depends(_get_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ImportRecordResponse]:
    return service.list_import_records(current_user.id, import_id, params)
