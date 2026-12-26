from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.imports.repository import ImportsRepository
from app.modules.imports.schemas import (
    BulkImportDecisionRequest,
    ImportAppliedRecordResponse,
    ImportApprovalRequest,
    ImportApprovalResponse,
    ImportAuditEntryResponse,
    ImportBatchReviewDetail,
    ImportDuplicateResolutionRequest,
    ImportPreviewResponse,
    ImportRecordCorrectionRequest,
    ImportRecordDecisionRequest,
    ImportRecordReviewItem,
    ImportReversalRequest,
    ImportReversalResponse,
)
from app.modules.imports.service import ImportsService
from app.modules.users.models import User

router = APIRouter(tags=["import-review-and-loading"])


def _get_service(db: Annotated[Session, Depends(get_db)]) -> ImportsService:
    return ImportsService(db, ImportsRepository(db))


@router.get("/imports/{import_id}/review", response_model=ImportBatchReviewDetail)
def get_import_review(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportBatchReviewDetail:
    return service.get_review_detail(current_user.id, import_id)


@router.patch(
    "/imports/{import_id}/records/{record_id}/correct",
    response_model=ImportRecordReviewItem,
)
def correct_import_record(
    import_id: UUID,
    record_id: UUID,
    payload: ImportRecordCorrectionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportRecordReviewItem:
    return service.correct_record(current_user.id, import_id, record_id, payload)


@router.post(
    "/imports/{import_id}/records/{record_id}/resolve-duplicate",
    response_model=ImportRecordReviewItem,
)
def resolve_import_duplicate(
    import_id: UUID,
    record_id: UUID,
    payload: ImportDuplicateResolutionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportRecordReviewItem:
    return service.resolve_duplicate(current_user.id, import_id, record_id, payload)


@router.post(
    "/imports/{import_id}/records/{record_id}/decide",
    response_model=ImportRecordReviewItem,
)
def decide_import_record(
    import_id: UUID,
    record_id: UUID,
    payload: ImportRecordDecisionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportRecordReviewItem:
    return service.decide_record(current_user.id, import_id, record_id, payload)


@router.post(
    "/imports/{import_id}/records/bulk-decide",
    response_model=ImportBatchReviewDetail,
)
def bulk_decide_import_records(
    import_id: UUID,
    payload: BulkImportDecisionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportBatchReviewDetail:
    return service.bulk_decide(current_user.id, import_id, payload)


@router.get("/imports/{import_id}/preview", response_model=ImportPreviewResponse)
def preview_import(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportPreviewResponse:
    return service.preview_import(current_user.id, import_id)


@router.post("/imports/{import_id}/approve", response_model=ImportApprovalResponse)
def approve_import(
    import_id: UUID,
    payload: ImportApprovalRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportApprovalResponse:
    return service.approve_import(current_user.id, import_id, payload)


@router.post("/imports/{import_id}/reverse", response_model=ImportReversalResponse)
def reverse_import(
    import_id: UUID,
    payload: ImportReversalRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> ImportReversalResponse:
    return service.reverse_import(current_user.id, import_id, payload)


@router.get("/imports/{import_id}/audits", response_model=list[ImportAuditEntryResponse])
def list_import_audits(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> list[ImportAuditEntryResponse]:
    return service.list_audits(current_user.id, import_id)


@router.get(
    "/imports/{import_id}/applied-records",
    response_model=list[ImportAppliedRecordResponse],
)
def list_import_applied_records(
    import_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ImportsService, Depends(_get_service)],
) -> list[ImportAppliedRecordResponse]:
    return service.list_applied(current_user.id, import_id)
