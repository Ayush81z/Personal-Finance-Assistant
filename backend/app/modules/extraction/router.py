from typing import Annotated
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.pagination import PaginatedResponse, PaginationParams
from app.db.session import get_db
from app.infrastructure.storage import StorageProvider
from app.modules.auth.dependencies import get_current_user
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.router import _get_storage
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.schemas import (
    ExtractedRecordDTO,
    ExtractionRunResponse,
    ExtractionTriggerResponse,
)
from app.modules.extraction.service import ExtractionService
from app.modules.users.models import User
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

router = APIRouter(tags=["extraction"])


def _get_extraction_service(
    db: Annotated[Session, Depends(get_db)],
    storage: Annotated[StorageProvider, Depends(_get_storage)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ExtractionService:
    return ExtractionService(
        db,
        DocumentsRepository(db),
        ExtractionRepository(db),
        storage,
        settings,
    )


@router.post(
    "/documents/{document_id}/extract",
    response_model=ExtractionTriggerResponse,
    status_code=status.HTTP_200_OK,
)
def extract_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ExtractionService, Depends(_get_extraction_service)],
) -> ExtractionTriggerResponse:
    return service.extract_document(current_user.id, document_id)


@router.get(
    "/documents/{document_id}/extractions",
    response_model=PaginatedResponse[ExtractionRunResponse],
)
def list_document_extractions(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ExtractionService, Depends(_get_extraction_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ExtractionRunResponse]:
    return service.list_runs(current_user.id, document_id, params)


@router.get(
    "/extractions/{run_id}/records",
    response_model=PaginatedResponse[ExtractedRecordDTO],
)
def list_extraction_records(
    run_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ExtractionService, Depends(_get_extraction_service)],
    params: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[ExtractedRecordDTO]:
    return service.list_run_records(current_user.id, run_id, params)
