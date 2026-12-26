# Fiscally — Document Ingestion Infrastructure (Stage 3, Checkpoint A)

## 1. Ingestion Architecture
- **Entry point**: `POST /api/v1/documents/upload` (`multipart/form-data`) in `app/modules/documents/router.py`.
- **Validation**: `app/modules/documents/validators.py` (category, sanitised filename, extension, declared MIME compatibility, file signature & structure).
- **Streaming & Persistence**: `app/modules/documents/upload_service.py` streams uploads in 64 KB chunks to a temporary file while computing SHA-256 and enforcing `MAX_UPLOAD_SIZE_MB` during streaming.
- **Database**: Reuses `fiscally.documents` and `fiscally.import_batches` (migration `20261225_0004`).

## 2. Storage Abstraction (`app/infrastructure/storage/`)
- `base.py`: `StorageProvider` abstract interface (`store_file`, `store_from_path`, `open_stream`, `exists`, `delete`, `get_metadata`).
- `local.py`: `LocalStorageProvider` stores files outside public directories under `LOCAL_STORAGE_ROOT` (`./storage`) using server-generated keys:
  `raw/{user_uuid}/{document_uuid}/original.{extension}`
- Path traversal (`..`, absolute paths, drive prefixes, NUL bytes) is rejected by `_resolve_safe_path`.
- Future production provider: `AzureBlobStorageProvider` will implement `StorageProvider` without changing `DocumentUploadService`.

## 3. Supported Formats, Categories & Limits
- **Extensions**: `pdf`, `csv`, `xlsx`, `png`, `jpg`, `jpeg`.
- **Categories** (explicit user selection): `bank_statement`, `payslip`, `investment_statement`, `credit_card_statement`, `loan_statement`, `tax_document`, `other_financial_document`.
- **Limits**: `MAX_UPLOAD_SIZE_MB=20`, `MAX_FILES_PER_UPLOAD=5`.
- **Signature checks**: PDF (`%PDF-`, rejects `/Encrypt` password-protected PDFs), PNG (`\x89PNG\r\n\x1a\n`), JPEG (`\xff\xd8\xff`), XLSX (`PK\x03\x04` + ZIP-bomb limits: max 500 entries, max 50 MB uncompressed, max 100x compression ratio, no path traversal), CSV (bounded UTF-8/Latin-1 text check, no NUL bytes).
- **Security note**: Format signature validation is **not** equivalent to malware/antivirus scanning.

## 4. Checksum Duplicate Detection & Lifecycle
- SHA-256 is computed while streaming.
- Partial unique index `uq_documents_user_active_checksum` (`WHERE archived_at IS NULL AND file_checksum IS NOT NULL`) prevents concurrent duplicate active documents per user while keeping users isolated.
- Exact duplicate uploads by the same user return **HTTP 200** with `is_duplicate: true` and the existing `document_id` without creating a second stored file or import batch.
- Newly accepted documents return **HTTP 201** with `is_duplicate: false`, `processing_status="pending_extraction"`, `verification_status="needs_review"`, and a linked `ImportBatch` with all record counts initialized to `0`.
- `PATCH /api/v1/documents/{document_id}` cannot mutate `processing_status` or `verification_status`.

## 5. Storage & Database Consistency
- Failed validation deletes temporary files immediately.
- Failed database transactions trigger compensating deletion of any newly stored file.
- Residual case: process termination between `store_from_path` and DB commit can leave an unreferenced file under `raw/`. Use `LocalStorageProvider.find_orphaned_keys(known_keys)` to inspect orphaned files safely without auto-deleting.

## 6. Swagger Testing Instructions
1. Start backend: `.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`
2. Open `http://localhost:8000/docs`, register/login via `/api/v1/auth/register` and `/api/v1/auth/login`, and click **Authorize**.
3. Call `POST /api/v1/documents/upload` with a synthetic `.pdf` and `document_category=bank_statement` -> `201 Created` (`document_id`, `import_batch_id`).
4. Call `GET /api/v1/documents/{document_id}`, `GET /api/v1/documents/{document_id}/status`, and `GET /api/v1/documents/{document_id}/download`.
5. Re-upload the same file -> `200 OK` with `is_duplicate: true` and the same `document_id`.
6. Authenticate as a second user and verify `GET /api/v1/documents/{document_id}` and `/download` return `404 Not Found`.
