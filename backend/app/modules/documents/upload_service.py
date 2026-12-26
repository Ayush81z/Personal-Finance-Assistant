import hashlib
import os
import tempfile
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from app.core.config import Settings
from app.core.exceptions import InvalidRequestError, ResourceNotFoundError
from app.core.logging import get_logger
from app.infrastructure.storage import (
    LocalStorageProvider,
    StorageNotFoundError,
    StorageProvider,
)
from app.modules.documents.models import Document, ImportBatch
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.schemas import DocumentStatusResponse, DocumentUploadResponse
from app.modules.documents.validators import (
    safe_content_disposition_filename,
    sanitise_original_filename,
    validate_declared_mime,
    validate_document_category,
    validate_extension,
    validate_file_signature_and_structure,
)
from app.modules.finance.repository import FinanceRepository
from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

logger = get_logger(__name__)
STREAM_CHUNK_SIZE = 64 * 1024  # 64 KB


def get_storage_provider(settings: Settings) -> StorageProvider:
    if settings.storage_provider == "local":
        return LocalStorageProvider(settings.local_storage_root)
    raise InvalidRequestError(
        f"Storage provider '{settings.storage_provider}' is not enabled in this checkpoint."
    )


class DocumentUploadService:
    def __init__(
        self,
        session: Session,
        repo: DocumentsRepository,
        finance_repo: FinanceRepository,
        storage: StorageProvider,
        settings: Settings,
    ) -> None:
        self._session = session
        self._repo = repo
        self._finance_repo = finance_repo
        self._storage = storage
        self._settings = settings

    def upload_document(
        self,
        *,
        user_id: UUID,
        upload_file: UploadFile,
        document_category: str,
        financial_period: str | None = None,
        data_source_id: UUID | None = None,
        account_id: UUID | None = None,
    ) -> DocumentUploadResponse:
        category = validate_document_category(document_category)
        safe_filename = sanitise_original_filename(upload_file.filename)
        ext = validate_extension(safe_filename, self._settings.allowed_upload_extensions)
        canonical_mime = validate_declared_mime(ext, upload_file.content_type)
        cleaned_period = (
            financial_period.strip()[:64] if financial_period and financial_period.strip() else None
        )

        if data_source_id is not None:
            source = self._repo.get_data_source(user_id, data_source_id)
            if source is None or source.status != "active":
                raise ResourceNotFoundError("Data source not found.")

        if account_id is not None:
            account = self._finance_repo.get_account(user_id, account_id)
            if account is None:
                raise ResourceNotFoundError("Financial account not found.")

        max_bytes = self._settings.max_upload_size_bytes
        tmp_dir = (
            self._storage.root_dir / ".tmp"
            if isinstance(self._storage, LocalStorageProvider)
            else Path(tempfile.gettempdir())
        )
        tmp_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix="upload_", suffix=f".{ext}", dir=str(tmp_dir))
        tmp_path = Path(tmp_name)

        stored_key: str | None = None
        try:
            hasher = hashlib.sha256()
            total_bytes = 0
            upload_file.file.seek(0)
            with os.fdopen(fd, "wb") as tmp_out:
                while True:
                    chunk = upload_file.file.read(STREAM_CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise InvalidRequestError(
                            f"Uploaded file exceeds maximum allowed size of {self._settings.max_upload_size_mb} MB."
                        )
                    hasher.update(chunk)
                    tmp_out.write(chunk)

            if total_bytes == 0:
                raise InvalidRequestError("Uploaded file is empty.")

            validate_file_signature_and_structure(tmp_path, ext)
            checksum = hasher.hexdigest()

            existing = self._repo.get_active_by_checksum(user_id, checksum)
            if existing is not None:
                latest_batch = self._repo.get_latest_import_batch_for_document(user_id, existing.id)
                logger.info(
                    "Duplicate document detected document_id=%s size=%s",
                    existing.id,
                    existing.file_size,
                )
                return DocumentUploadResponse(
                    document_id=existing.id,
                    import_batch_id=latest_batch.id if latest_batch else None,
                    original_filename=existing.original_filename,
                    file_size=existing.file_size,
                    document_category=existing.document_type,
                    mime_type=existing.mime_type,
                    file_extension=existing.file_extension,
                    file_checksum=checksum,
                    processing_status=existing.processing_status,
                    verification_status=existing.verification_status,
                    uploaded_at=existing.uploaded_at,
                    is_duplicate=True,
                )

            document_id = uuid4()
            stored_key = f"raw/{user_id}/{document_id}/original.{ext}"
            stored_meta = self._storage.store_from_path(stored_key, str(tmp_path))

            doc = Document(
                id=document_id,
                user_id=user_id,
                original_filename=safe_filename,
                document_type=category,
                mime_type=canonical_mime,
                file_extension=ext,
                file_size=stored_meta.size_bytes,
                file_checksum=stored_meta.sha256_checksum,
                storage_provider=stored_meta.provider,
                storage_reference=stored_meta.storage_key,
                financial_period=cleaned_period,
                data_source_id=data_source_id,
                account_id=account_id,
                processing_status="pending_extraction",
                verification_status="needs_review",
            )
            batch = ImportBatch(
                user_id=user_id,
                source_id=data_source_id,
                document_id=document_id,
                import_type="document_upload",
                processing_status="pending_extraction",
                total_records=0,
                accepted_records=0,
                duplicate_records=0,
                rejected_records=0,
                review_required_records=0,
            )

            try:
                with self._session.begin_nested():
                    self._session.add(doc)
                    self._session.flush()
                    self._session.add(batch)
                    self._session.flush()
            except IntegrityError:
                # Concurrent duplicate upload race: clean up newly stored file & return existing
                if stored_key:
                    self._storage.delete(stored_key)
                    stored_key = None
                concurrent_existing = self._repo.get_active_by_checksum(user_id, checksum)
                if concurrent_existing is not None:
                    latest_batch = self._repo.get_latest_import_batch_for_document(
                        user_id, concurrent_existing.id
                    )
                    return DocumentUploadResponse(
                        document_id=concurrent_existing.id,
                        import_batch_id=latest_batch.id if latest_batch else None,
                        original_filename=concurrent_existing.original_filename,
                        file_size=concurrent_existing.file_size,
                        document_category=concurrent_existing.document_type,
                        mime_type=concurrent_existing.mime_type,
                        file_extension=concurrent_existing.file_extension,
                        file_checksum=checksum,
                        processing_status=concurrent_existing.processing_status,
                        verification_status=concurrent_existing.verification_status,
                        uploaded_at=concurrent_existing.uploaded_at,
                        is_duplicate=True,
                    )
                raise

            if self._settings.airflow_enabled:
                from app.infrastructure.airflow import AirflowClient

                # Commit Document & ImportBatch before triggering Airflow so worker containers can read them.
                self._session.commit()
                try:
                    dag_run_id = AirflowClient(self._settings).trigger_ingestion_dag(batch.id)
                    batch.airflow_dag_run_id = dag_run_id
                    batch.dispatch_status = "dispatched"
                    batch.processing_status = "queued"
                    self._session.commit()
                except Exception as exc:
                    batch.dispatch_status = "dispatch_failed"
                    self._session.commit()
                    logger.warning(
                        "Airflow dispatch failed for batch_id=%s; preserved pending batch: %s",
                        batch.id,
                        exc,
                    )

            logger.info(
                "Document ingested document_id=%s batch_id=%s size=%s status=%s",
                doc.id,
                batch.id,
                doc.file_size,
                doc.processing_status,
            )
            return DocumentUploadResponse(
                document_id=doc.id,
                import_batch_id=batch.id,
                original_filename=doc.original_filename,
                file_size=doc.file_size,
                document_category=doc.document_type,
                mime_type=doc.mime_type,
                file_extension=doc.file_extension,
                file_checksum=checksum,
                processing_status=doc.processing_status,
                verification_status=doc.verification_status,
                uploaded_at=doc.uploaded_at,
                is_duplicate=False,
            )
        except Exception:
            if stored_key:
                try:
                    self._storage.delete(stored_key)
                except Exception:
                    logger.warning("Compensating cleanup failed for stored_key=%s", stored_key)
            raise
        finally:
            tmp_path.unlink(missing_ok=True)

    def open_download_stream(
        self, user_id: UUID, document_id: UUID
    ) -> tuple[Document, BinaryIO, str]:
        doc = self._repo.get_document(user_id, document_id)
        if doc is None or not doc.storage_reference:
            raise ResourceNotFoundError("Document not found.")
        try:
            stream = self._storage.open_stream(doc.storage_reference)
        except StorageNotFoundError as exc:
            raise ResourceNotFoundError("Document file is unavailable in storage.") from exc
        safe_name = safe_content_disposition_filename(doc.original_filename)
        return doc, stream, safe_name

    def get_document_status(self, user_id: UUID, document_id: UUID) -> DocumentStatusResponse:
        doc = self._repo.get_document(user_id, document_id)
        if doc is None:
            raise ResourceNotFoundError("Document not found.")
        latest_batch = self._repo.get_latest_import_batch_for_document(user_id, doc.id)
        return DocumentStatusResponse(
            document_id=doc.id,
            processing_status=doc.processing_status,
            verification_status=doc.verification_status,
            is_archived=doc.archived_at is not None,
            latest_import_batch_id=latest_batch.id if latest_batch else None,
            latest_import_status=latest_batch.processing_status if latest_batch else None,
            uploaded_at=doc.uploaded_at,
        )
