"""Local filesystem storage adapter for uploaded financial documents.

Storage keys are relative POSIX-style paths scoped by user/document. All
resolved paths must remain inside the configured root directory.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterable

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


class LocalStorageProvider(StorageProvider):
    """Filesystem-backed storage rooted at ``root_dir``."""

    provider_name = "local"

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        (self.root_dir / ".tmp").mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        if not isinstance(key, str) or not key.strip():
            raise StoragePathError("Storage key must be a non-empty string.")
        if "\x00" in key or "\\" in key:
            raise StoragePathError("Storage key contains invalid characters.")
        if key.startswith("/") or key.endswith("/"):
            raise StoragePathError("Storage key must be a relative object path.")
        parts = key.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise StoragePathError("Storage key must not contain traversal segments.")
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
    "LocalStorageProvider",
    "StorageError",
    "StorageLimitExceededError",
    "StorageMetadata",
    "StorageNotFoundError",
    "StoragePathError",
    "StorageProvider",
]
