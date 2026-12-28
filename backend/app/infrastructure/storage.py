"""Storage adapters for uploaded financial documents.

Storage keys are relative POSIX-style paths scoped by user/document. The local
adapter keeps paths inside its configured root directory; the Azure adapter
maps the same relative keys to blobs inside a private container.
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

STREAM_CHUNK_SIZE = 64 * 1024


class StorageError(Exception):
    """Base error for storage operations."""


class StoragePathError(StorageError):
    """Raised when a storage key escapes the configured storage root."""


class StorageLimitExceededError(StorageError):
    """Raised when an upload exceeds the configured byte limit."""


class StorageNotFoundError(StorageError):
    """Raised when a stored object does not exist."""


@dataclass(frozen=True)
class StorageMetadata:
    provider: str
    storage_key: str
    size_bytes: int
    sha256_checksum: str


class StorageProvider(ABC):
    """Abstract object storage interface."""

    @abstractmethod
    def store_file(
        self,
        key: str,
        stream: BinaryIO,
        *,
        max_bytes: int | None = None,
    ) -> StorageMetadata:
        raise NotImplementedError

    @abstractmethod
    def store_from_path(self, key: str, source_path: str) -> StorageMetadata:
        raise NotImplementedError

    @abstractmethod
    def open_stream(self, key: str) -> BinaryIO:
        raise NotImplementedError

    @abstractmethod
    def exists(self, key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def find_orphaned_keys(self, referenced_keys: Iterable[str]) -> list[str]:
        raise NotImplementedError


def validate_storage_key(key: str) -> None:
    """Reject empty, absolute, traversal, or otherwise unsafe storage keys."""
    if not isinstance(key, str) or not key.strip():
        raise StoragePathError("Storage key must be a non-empty string.")
    if "\x00" in key or "\\" in key:
        raise StoragePathError("Storage key contains invalid characters.")
    if key.startswith("/") or key.endswith("/"):
        raise StoragePathError("Storage key must be a relative object path.")
    parts = key.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise StoragePathError("Storage key must not contain traversal segments.")


def _is_not_found_error(exc: Exception) -> bool:
    return getattr(exc, "status_code", None) == 404 or type(exc).__name__ == "ResourceNotFoundError"


def _write_stream_to_temp(
    stream: BinaryIO,
    *,
    max_bytes: int | None,
    suffix: str = ".upload",
) -> tuple[Path, str, int]:
    """Stream to a temporary file while hashing and enforcing a byte limit."""
    fd, tmp_name = tempfile.mkstemp(prefix="blob_", suffix=suffix)
    tmp_path = Path(tmp_name)
    hasher = hashlib.sha256()
    total = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = stream.read(STREAM_CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if max_bytes is not None and total > max_bytes:
                    raise StorageLimitExceededError(
                        f"File exceeds maximum allowed size of {max_bytes} bytes."
                    )
                hasher.update(chunk)
                out.write(chunk)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return tmp_path, hasher.hexdigest(), total


class AzureBlobStorageProvider(StorageProvider):
    """Azure Blob Storage adapter using connection string or account key auth."""

    provider_name = "azure_blob"

    def __init__(
        self,
        container_name: str,
        *,
        connection_string: str | None = None,
        account_url: str | None = None,
        account_key: str | None = None,
        prefix: str = "",
        container_client: Any | None = None,
    ) -> None:
        cleaned_container = (container_name or "").strip().lower()
        if not cleaned_container:
            raise StorageError("Azure Blob Storage container name is required.")
        if container_client is None and not connection_string and not account_url:
            raise StorageError(
                "Azure Blob Storage requires AZURE_STORAGE_CONNECTION_STRING "
                "or AZURE_STORAGE_ACCOUNT_URL."
            )
        self.container_name = cleaned_container
        self.prefix = (prefix or "").strip("/")
        self._connection_string = connection_string
        self._account_url = account_url
        self._account_key = account_key
        self._container_client = container_client

    def _client(self) -> Any:
        if self._container_client is not None:
            return self._container_client
        try:
            from azure.storage.blob import BlobServiceClient
        except ImportError as exc:  # pragma: no cover - exercised without SDK installed
            raise StorageError(
                "The azure-storage-blob package is required when STORAGE_PROVIDER=azure_blob."
            ) from exc
        try:
            if self._connection_string:
                service = BlobServiceClient.from_connection_string(self._connection_string)
            else:
                service = BlobServiceClient(
                    account_url=self._account_url,
                    credential=self._account_key,
                )
        except Exception as exc:
            raise StorageError("Could not initialise Azure Blob Storage client.") from exc
        self._container_client = service.get_container_client(self.container_name)
        return self._container_client

    def _blob_name(self, key: str) -> str:
        validate_storage_key(key)
        if self.prefix:
            return f"{self.prefix}/{key}"
        return key

    def _key_from_blob_name(self, blob_name: str) -> str:
        if self.prefix:
            prefix = f"{self.prefix}/"
            if blob_name.startswith(prefix):
                return blob_name[len(prefix) :]
            return ""
        return blob_name

    def _upload(self, key: str, tmp_path: Path) -> None:
        client = self._client()
        blob_name = self._blob_name(key)
        try:
            with tmp_path.open("rb") as data:
                client.upload_blob(name=blob_name, data=data, overwrite=True)
        except Exception as exc:
            raise StorageError("Failed to upload file to Azure Blob Storage.") from exc

    def store_file(
        self,
        key: str,
        stream: BinaryIO,
        *,
        max_bytes: int | None = None,
    ) -> StorageMetadata:
        validate_storage_key(key)
        tmp_path, checksum, total = _write_stream_to_temp(stream, max_bytes=max_bytes)
        try:
            self._upload(key, tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
        return StorageMetadata(
            provider=self.provider_name,
            storage_key=key,
            size_bytes=total,
            sha256_checksum=checksum,
        )

    def store_from_path(self, key: str, source_path: str) -> StorageMetadata:
        validate_storage_key(key)
        with Path(source_path).open("rb") as source:
            return self.store_file(key, source, max_bytes=None)

    def open_stream(self, key: str) -> BinaryIO:
        client = self._client()
        blob_name = self._blob_name(key)
        try:
            data = client.download_blob(blob_name).readall()
        except Exception as exc:
            if _is_not_found_error(exc):
                raise StorageNotFoundError("Stored object was not found.") from exc
            raise StorageError("Failed to download file from Azure Blob Storage.") from exc
        return io.BytesIO(data)

    def exists(self, key: str) -> bool:
        try:
            client = self._client()
            return bool(client.get_blob_client(self._blob_name(key)).exists())
        except StoragePathError:
            return False
        except Exception as exc:
            if _is_not_found_error(exc):
                return False
            raise StorageError("Failed to check Azure Blob Storage object.") from exc

    def delete(self, key: str) -> bool:
        validate_storage_key(key)
        if not self.exists(key):
            return False
        client = self._client()
        try:
            client.delete_blob(self._blob_name(key))
        except Exception as exc:
            if _is_not_found_error(exc):
                return False
            raise StorageError("Failed to delete Azure Blob Storage object.") from exc
        return True

    def find_orphaned_keys(self, referenced_keys: Iterable[str]) -> list[str]:
        referenced = set(referenced_keys)
        client = self._client()
        prefix = f"{self.prefix}/" if self.prefix else ""
        orphans: list[str] = []
        try:
            blobs = client.list_blobs(name_starts_with=prefix)
            for blob in blobs:
                key = self._key_from_blob_name(blob.name)
                if key and key not in referenced:
                    orphans.append(key)
        except Exception as exc:
            raise StorageError("Failed to list Azure Blob Storage objects.") from exc
        return sorted(orphans)


class LocalStorageProvider(StorageProvider):
    """Filesystem-backed storage rooted at ``root_dir``."""

    provider_name = "local"

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        (self.root_dir / ".tmp").mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        validate_storage_key(key)
        parts = key.split("/")
        candidate = (self.root_dir / Path(*parts)).resolve()
        try:
            candidate.relative_to(self.root_dir)
        except ValueError as exc:
            raise StoragePathError("Storage key escapes the storage root.") from exc
        if candidate == self.root_dir or self.root_dir / ".tmp" in candidate.parents:
            raise StoragePathError("Storage key targets a reserved location.")
        return candidate

    def _write_atomic(self, key: str, source: BinaryIO, max_bytes: int | None) -> StorageMetadata:
        destination = self._resolve_key(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = self.root_dir / ".tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix="store_", dir=str(tmp_dir))
        tmp_path = Path(tmp_name)
        hasher = hashlib.sha256()
        total = 0
        try:
            with os.fdopen(fd, "wb") as out:
                while True:
                    chunk = source.read(STREAM_CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    if max_bytes is not None and total > max_bytes:
                        raise StorageLimitExceededError(
                            f"File exceeds maximum allowed size of {max_bytes} bytes."
                        )
                    hasher.update(chunk)
                    out.write(chunk)
            os.replace(tmp_path, destination)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        return StorageMetadata(
            provider=self.provider_name,
            storage_key=key,
            size_bytes=total,
            sha256_checksum=hasher.hexdigest(),
        )

    def store_file(
        self,
        key: str,
        stream: BinaryIO,
        *,
        max_bytes: int | None = None,
    ) -> StorageMetadata:
        return self._write_atomic(key, stream, max_bytes)

    def store_from_path(self, key: str, source_path: str) -> StorageMetadata:
        with Path(source_path).open("rb") as source:
            return self._write_atomic(key, source, max_bytes=None)

    def open_stream(self, key: str) -> BinaryIO:
        path = self._resolve_key(key)
        if not path.is_file():
            raise StorageNotFoundError("Stored object was not found.")
        return path.open("rb")

    def exists(self, key: str) -> bool:
        try:
            return self._resolve_key(key).is_file()
        except StoragePathError:
            return False

    def delete(self, key: str) -> bool:
        path = self._resolve_key(key)
        if not path.is_file():
            return False
        path.unlink()
        return True

    def find_orphaned_keys(self, referenced_keys: Iterable[str]) -> list[str]:
        referenced = set(referenced_keys)
        orphans: list[str] = []
        if not self.root_dir.exists():
            return orphans
        for path in sorted(self.root_dir.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(self.root_dir).as_posix()
            if relative.startswith(".tmp/"):
                continue
            if relative not in referenced:
                orphans.append(relative)
        return orphans


__all__ = [
    "AzureBlobStorageProvider",
    "LocalStorageProvider",
    "StorageError",
    "StorageLimitExceededError",
    "StorageMetadata",
    "StorageNotFoundError",
    "StoragePathError",
    "StorageProvider",
    "validate_storage_key",
]
