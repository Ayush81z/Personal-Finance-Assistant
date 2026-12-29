"""Reusable document-processing worker invoked by Azure Functions blob trigger."""

from __future__ import annotations

from contextlib import suppress
from uuid import UUID

from app.core.config import Settings, get_settings
from app.db.session import DatabaseManager, get_database_manager
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.upload_service import get_storage_provider
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.service import ExtractionService


def process_uploaded_document(
    user_id: UUID | str,
    document_id: UUID | str,
    *,
    settings: Settings | None = None,
    db_manager: DatabaseManager | None = None,
) -> str:
    """Extract a newly uploaded document using the same service as the API.

    The session is obtained from ``DatabaseManager.create_session`` so dual
    database writes/mirroring and rollback behavior are preserved.
    """
    resolved_settings = settings or get_settings()
    manager = db_manager or get_database_manager()
    session_iter = manager.create_session()
    session = next(session_iter)
    try:
        storage = get_storage_provider(resolved_settings)
        service = ExtractionService(
            session,
            DocumentsRepository(session),
            ExtractionRepository(session),
            storage,
            resolved_settings,
        )
        result = service.extract_document(UUID(str(user_id)), UUID(str(document_id)))
        status = result.run.extraction_status
    except Exception as exc:
        with suppress(Exception):
            session_iter.throw(exc)
        raise
    with suppress(StopIteration):
        next(session_iter)
    return status


__all__ = ["process_uploaded_document"]
