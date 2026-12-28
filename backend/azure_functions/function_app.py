"""Azure Functions blob trigger for uploaded financial documents.

Deploy this function app alongside the backend package (see
``backend/scripts/package_azure_function.sh``). When a new upload lands in the
configured Azure Blob Storage container under
``raw/{user_id}/{document_id}/original.{ext}``, the trigger runs the same
``ExtractionService`` used by ``POST /api/v1/documents/{id}/extract``.

Required function app settings:
- ``AZURE_STORAGE_CONNECTION_STRING`` (also used as the blob trigger connection)
- ``AZURE_STORAGE_CONTAINER`` (must match the backend)
- ``AZURE_STORAGE_PREFIX`` (optional)
- database settings (``AZURE_DATABASE_URL`` / ``SUPABASE_DATABASE_URL``)
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from uuid import UUID

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.core.logging import get_logger  # noqa: E402
from app.modules.extraction.worker import process_uploaded_document  # noqa: E402

try:
    import azure.functions as func
except ImportError:  # pragma: no cover - allows import without azure-functions installed
    func = None  # type: ignore[assignment]

logger = get_logger(__name__)

_CONTAINER = os.getenv("AZURE_STORAGE_CONTAINER", "fiscally-documents").strip().strip("/")
_PREFIX = os.getenv("AZURE_STORAGE_PREFIX", "").strip().strip("/")
_UPLOAD_PATTERN = re.compile(
    r"raw/(?P<user_id>[^/]+)/(?P<document_id>[^/]+)/original\.(?P<ext>[A-Za-z0-9]+)$"
)


def parse_upload_blob_name(
    blob_name: str,
    *,
    container_name: str | None = None,
    prefix: str | None = None,
) -> tuple[UUID, UUID] | None:
    """Extract ``(user_id, document_id)`` from an upload blob name.

    Azure Functions v2 BlobTrigger supplies ``blob.name`` as
    ``<container>/<blob_path>``. This parser strips the container prefix when
    present, then strips any configured ``AZURE_STORAGE_PREFIX``, and finally
    matches ``raw/{user_id}/{document_id}/original.{ext}``. Returns ``None``
    for blobs outside the expected upload layout so temporary/intermediate
    files are ignored safely.
    """
    normalized = (blob_name or "").strip().lstrip("/")
    if not normalized:
        return None
    resolved_container = _CONTAINER if container_name is None else container_name.strip().strip("/")
    if resolved_container:
        container_prefix = f"{resolved_container}/"
        if normalized.startswith(container_prefix) or normalized.lower().startswith(
            container_prefix.lower()
        ):
            normalized = normalized[len(container_prefix) :]
    resolved_prefix = _PREFIX if prefix is None else prefix.strip().strip("/")
    if resolved_prefix:
        path_prefix = f"{resolved_prefix}/"
        if not normalized.startswith(path_prefix):
            return None
        normalized = normalized[len(path_prefix) :]
    match = _UPLOAD_PATTERN.fullmatch(normalized)
    if match is None:
        return None
    try:
        return UUID(match.group("user_id")), UUID(match.group("document_id"))
    except ValueError:
        return None


def handle_upload_blob(blob_name: str) -> str | None:
    """Process a newly uploaded blob when its name matches the upload layout."""
    coords = parse_upload_blob_name(blob_name)
    if coords is None:
        logger.info("Ignoring blob outside upload layout name=%s", blob_name)
        return None
    user_id, document_id = coords
    return process_uploaded_document(user_id, document_id)


if func is not None:
    app = func.FunctionApp()
    _blob_path = "/".join(
        part
        for part in (
            _CONTAINER,
            _PREFIX,
            "raw/{name}",
        )
        if part
    )

    @app.blob_trigger(
        arg_name="blob",
        path=_blob_path,
        connection="AZURE_STORAGE_CONNECTION_STRING",
    )
    def process_uploaded_document_blob(blob: func.InputStream) -> None:
        """Run extraction when a new document blob is created."""
        status = handle_upload_blob(blob.name)
        if status is not None:
            logger.info("Azure Function extraction finished status=%s", status)
else:  # pragma: no cover
    app = None

__all__ = ["app", "handle_upload_blob", "parse_upload_blob_name"]
