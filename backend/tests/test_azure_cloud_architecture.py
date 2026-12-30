"""Tests for Azure cloud architecture additions (storage, dual DB, monitoring, deployment)."""

from __future__ import annotations

import io
import sys
import types
from pathlib import Path

import pytest
from app.core.config import Settings
from app.core.exceptions import InvalidRequestError
from app.db.session import DatabaseManager
from app.infrastructure.monitoring import configure_monitoring, monitoring_status
from app.infrastructure.storage import (
    AzureBlobStorageProvider,
    LocalStorageProvider,
    StorageError,
    StorageLimitExceededError,
    StorageNotFoundError,
    StoragePathError,
)
from app.modules.documents.upload_service import get_storage_provider
from sqlalchemy import create_engine, delete, select, update
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def test_dual_database_configuration_and_url_normalisation():
    settings = Settings(
        AZURE_DATABASE_URL="postgres://azure:pass@azure.example.com:5432/fiscally",
        SUPABASE_DATABASE_URL="postgresql://supabase:pass@db.supabase.co:5432/postgres",
        DATABASE_URL="postgresql://legacy:pass@legacy.example.com:5432/db",
    )
    assert settings.primary_database_url == (
        "postgresql+psycopg://azure:pass@azure.example.com:5432/fiscally"
    )
    assert settings.fallback_database_url == (
        "postgresql+psycopg://supabase:pass@db.supabase.co:5432/postgres"
    )
    assert len(settings.migration_database_urls) == 2

    # Legacy single DATABASE_URL alone remains unchanged for local development.
    single = Settings(DATABASE_URL="postgresql://user:pass@localhost:5432/db")
    assert single.primary_database_url == "postgresql+psycopg://user:pass@localhost:5432/db"
    assert single.fallback_database_url is None

    # If only Azure + legacy DATABASE_URL are present, legacy acts as fallback.
    legacy_fallback = Settings(
        AZURE_DATABASE_URL="postgresql://azure:pass@azure.example.com:5432/fiscally",
        DATABASE_URL="postgresql://supabase:pass@db.supabase.co:5432/postgres",
    )
    assert legacy_fallback.fallback_database_url == (
        "postgresql+psycopg://supabase:pass@db.supabase.co:5432/postgres"
    )


def test_storage_factory_selects_local_or_azure_blob():
    local = get_storage_provider(Settings(STORAGE_PROVIDER="local"))
    assert isinstance(local, LocalStorageProvider)

    azure = get_storage_provider(
        Settings(
            STORAGE_PROVIDER="azure_blob",
            AZURE_STORAGE_CONNECTION_STRING="DefaultEndpointsProtocol=https;AccountName=test;AccountKey=test;EndpointSuffix=core.windows.net",
            AZURE_STORAGE_CONTAINER="fiscally-documents",
        )
    )
    assert isinstance(azure, AzureBlobStorageProvider)
    assert azure.provider_name == "azure_blob"

    with pytest.raises(InvalidRequestError):
        get_storage_provider(Settings(STORAGE_PROVIDER="azure_blob"))


# ---------------------------------------------------------------------------
# Azure Blob Storage adapter (fake container client, no network)
# ---------------------------------------------------------------------------


class _FakeDownload:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def readall(self) -> bytes:
        return self._data


class _FakeBlobClient:
    def __init__(self, container: _FakeContainerClient, name: str) -> None:
        self._container = container
        self._name = name

    def exists(self) -> bool:
        return self._name in self._container.blobs


class _FakeContainerClient:
    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}

    def upload_blob(self, *, name: str, data, overwrite: bool = False) -> None:
        if name in self.blobs and not overwrite:
            raise RuntimeError("exists")
        self.blobs[name] = data.read()

    def download_blob(self, name: str) -> _FakeDownload:
        if name not in self.blobs:
            exc = RuntimeError("not found")
            exc.status_code = 404  # type: ignore[attr-defined]
            raise exc
        return _FakeDownload(self.blobs[name])

    def get_blob_client(self, name: str) -> _FakeBlobClient:
        return _FakeBlobClient(self, name)

    def delete_blob(self, name: str) -> None:
        if name not in self.blobs:
            exc = RuntimeError("not found")
            exc.status_code = 404  # type: ignore[attr-defined]
            raise exc
        del self.blobs[name]

    def list_blobs(self, *, name_starts_with: str = ""):
        for name, data in self.blobs.items():
            if name.startswith(name_starts_with):
                yield types.SimpleNamespace(name=name, data=data)


def test_azure_blob_storage_provider_round_trip_prefix_and_cleanup():
    container = _FakeContainerClient()
    provider = AzureBlobStorageProvider(
        "Fiscally-Documents",
        prefix="uploads",
        container_client=container,
    )
    payload = b"%PDF-1.4 synthetic bank statement"
    meta = provider.store_file("raw/u/d/original.pdf", io.BytesIO(payload), max_bytes=1024)
    assert meta.provider == "azure_blob"
    assert meta.storage_key == "raw/u/d/original.pdf"
    assert meta.size_bytes == len(payload)
    assert container.blobs["uploads/raw/u/d/original.pdf"] == payload

    assert provider.exists("raw/u/d/original.pdf")
    with provider.open_stream("raw/u/d/original.pdf") as stream:
        assert stream.read() == payload

    container.blobs["uploads/orphan.pdf"] = b"orphan"
    assert provider.find_orphaned_keys(["raw/u/d/original.pdf"]) == ["orphan.pdf"]
    assert provider.delete("orphan.pdf") is True
    assert provider.delete("orphan.pdf") is False

    with pytest.raises(StorageLimitExceededError):
        provider.store_file("raw/u/d/big.pdf", io.BytesIO(b"x" * 100), max_bytes=50)
    with pytest.raises(StoragePathError):
        provider.store_file("../escape.pdf", io.BytesIO(b"x"), max_bytes=50)
    with pytest.raises(StorageNotFoundError):
        provider.open_stream("missing.pdf")


def test_azure_blob_provider_requires_configuration():
    with pytest.raises(StorageError):
        AzureBlobStorageProvider("docs")
    with pytest.raises(StorageError):
        AzureBlobStorageProvider("")


# ---------------------------------------------------------------------------
# Dual-write PostgreSQL manager with SQLite stand-ins for capture/replay
# ---------------------------------------------------------------------------


class _TestBase(DeclarativeBase):
    pass


class _Widget(_TestBase):
    __tablename__ = "widgets"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()


def _dual_manager():
    settings = Settings(
        APP_ENV="testing",
        AZURE_DATABASE_URL="postgresql://azure:pass@azure.example.com:5432/fiscally",
        SUPABASE_DATABASE_URL="postgresql://supabase:pass@db.supabase.co:5432/postgres",
        DB_PRIMARY_FAILURE_COOLDOWN_SECONDS=0,
    )
    manager = DatabaseManager(settings)
    primary_engine = create_engine("sqlite:///:memory:")
    fallback_engine = create_engine("sqlite:///:memory:")
    _TestBase.metadata.create_all(primary_engine)
    _TestBase.metadata.create_all(fallback_engine)
    manager.engine = primary_engine
    manager.session_factory = sessionmaker(bind=primary_engine, expire_on_commit=False)
    manager.fallback_engine = fallback_engine
    manager.fallback_session_factory = sessionmaker(
        bind=fallback_engine, expire_on_commit=False
    )
    return manager, primary_engine, fallback_engine


def _run_session(manager: DatabaseManager, action) -> None:
    gen = manager.create_session()
    session = next(gen)
    action(session)
    with pytest.raises(StopIteration):
        next(gen)


def test_dual_database_primary_writes_are_mirrored_to_supabase():
    manager, primary_engine, fallback_engine = _dual_manager()
    manager._ping_engine = lambda engine: engine is primary_engine  # type: ignore[method-assign]
    try:
        _run_session(manager, lambda s: s.add(_Widget(id=1, name="created")))
        with sessionmaker(bind=primary_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 1)).name == "created"
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 1)).name == "created"

        _run_session(
            manager,
            lambda s: setattr(s.get(_Widget, 1), "name", "updated"),
        )
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 1)).name == "updated"

        _run_session(manager, lambda s: s.delete(s.get(_Widget, 1)))
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 1)) is None
        assert manager.pending_mirror_count() == 0
    finally:
        manager.dispose()


def test_dual_database_falls_back_to_supabase_and_syncs_when_azure_returns():
    manager, primary_engine, fallback_engine = _dual_manager()
    primary_available = {"value": False}
    manager._ping_engine = (  # type: ignore[method-assign]
        lambda engine: engine is primary_engine and primary_available["value"]
    )
    try:
        # Azure unavailable -> request uses Supabase; write is queued for Azure.
        _run_session(manager, lambda s: s.add(_Widget(id=2, name="fallback-write")))
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 2)).name == "fallback-write"
        with sessionmaker(bind=primary_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 2)) is None
        assert manager.pending_mirror_count("primary") == 1

        # Azure recovers -> next request flushes queued operations and uses Azure.
        primary_available["value"] = True
        manager._primary_failed_until = 0.0
        _run_session(manager, lambda s: s.add(_Widget(id=3, name="azure-write")))
        with sessionmaker(bind=primary_engine)() as s:
            ids = {row.id for row in s.scalars(select(_Widget))}
            assert ids == {2, 3}
        with sessionmaker(bind=fallback_engine)() as s:
            ids = {row.id for row in s.scalars(select(_Widget))}
            assert ids == {2, 3}
        assert manager.pending_mirror_count() == 0
    finally:
        manager.dispose()


# ---------------------------------------------------------------------------
# Monitoring integration
# ---------------------------------------------------------------------------


def test_configure_monitoring_is_optional_and_uses_connection_string(monkeypatch):
    settings = Settings(APPLICATIONINSIGHTS_CONNECTION_STRING="")
    assert configure_monitoring(settings) is False
    assert monitoring_status(settings) == {"azure_monitor_configured": False}

    calls: list[str] = []
    fake_module = types.ModuleType("azure.monitor.opentelemetry")

    def _fake_configure(*, connection_string: str) -> None:
        calls.append(connection_string)

    fake_module.configure_azure_monitor = _fake_configure  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "azure.monitor.opentelemetry", fake_module)
    settings = Settings(APPLICATIONINSIGHTS_CONNECTION_STRING="InstrumentationKey=test-key")
    assert configure_monitoring(settings) is True
    assert configure_monitoring(settings) is True  # idempotent second call
    assert calls == ["InstrumentationKey=test-key"]
    assert "test-key" not in str(monitoring_status(settings))


def test_dual_database_replays_core_update_and_delete_statements():
    manager, primary_engine, fallback_engine = _dual_manager()
    manager._ping_engine = lambda engine: engine is primary_engine  # type: ignore[method-assign]
    try:
        _run_session(manager, lambda s: s.add(_Widget(id=10, name="before")))
        _run_session(
            manager,
            lambda s: s.execute(
                update(_Widget).where(_Widget.id == 10).values(name="after")
            ),
        )
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 10)).name == "after"

        _run_session(
            manager,
            lambda s: s.execute(delete(_Widget).where(_Widget.id == 10)),
        )
        with sessionmaker(bind=fallback_engine)() as s:
            assert s.scalar(select(_Widget).where(_Widget.id == 10)) is None
        assert manager.pending_mirror_count() == 0
    finally:
        manager.dispose()


def test_azure_function_parses_container_prefixed_blob_names():
    import importlib.util
    from uuid import UUID

    spec = importlib.util.spec_from_file_location(
        "fiscally_function_app",
        ROOT / "backend/azure_functions/function_app.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    user_id = UUID("11111111-1111-1111-1111-111111111111")
    doc_id = UUID("22222222-2222-2222-2222-222222222222")

    # Azure Functions v2 passes "<container>/<blob_path>"
    assert module.parse_upload_blob_name(
        f"fiscally-documents/raw/{user_id}/{doc_id}/original.pdf",
        container_name="fiscally-documents",
        prefix="",
    ) == (user_id, doc_id)
    assert module.parse_upload_blob_name(
        f"fiscally-documents/uploads/raw/{user_id}/{doc_id}/original.csv",
        container_name="fiscally-documents",
        prefix="uploads",
    ) == (user_id, doc_id)
    # Bare key without container prefix still parses cleanly
    assert module.parse_upload_blob_name(
        f"raw/{user_id}/{doc_id}/original.pdf",
        container_name="fiscally-documents",
        prefix="",
    ) == (user_id, doc_id)
    # Non-upload / temp / wrong prefix / invalid UUID blobs are ignored
    assert module.parse_upload_blob_name(
        f"fiscally-documents/temp/{user_id}/{doc_id}/part.tmp",
        container_name="fiscally-documents",
        prefix="",
    ) is None
    assert module.parse_upload_blob_name(
        f"fiscally-documents/other/raw/{user_id}/{doc_id}/original.pdf",
        container_name="fiscally-documents",
        prefix="uploads",
    ) is None
    assert module.parse_upload_blob_name(
        "fiscally-documents/raw/not-a-uuid/also-bad/original.pdf",
        container_name="fiscally-documents",
        prefix="",
    ) is None


# ---------------------------------------------------------------------------
# Deployment artifacts
# ---------------------------------------------------------------------------


def test_azure_cloud_deployment_artifacts_present_and_wired():
    expected = [
        ROOT / "backend/Dockerfile",
        ROOT / "backend/.dockerignore",
        ROOT / "docker-compose.yml",
        ROOT / "backend/scripts/azure_container_setup.sh",
        ROOT / "backend/scripts/package_azure_function.sh",
        ROOT / "backend/scripts/azure_cost_budget.json",
        ROOT / "backend/azure_functions/function_app.py",
        ROOT / "backend/azure_functions/host.json",
        ROOT / "backend/app/db/dual_write.py",
        ROOT / "backend/app/infrastructure/monitoring.py",
    ]
    for path in expected:
        assert path.is_file(), f"Missing Azure cloud artifact: {path}"

    setup = (ROOT / "backend/scripts/azure_setup.sh").read_text(encoding="utf-8")
    for token in (
        "az storage account create",
        "az storage container create",
        "STORAGE_PROVIDER=azure_blob",
        "az monitor log-analytics workspace create",
        "az monitor app-insights component create",
        "az keyvault create",
        "az keyvault secret set",
        "applicationinsights-connection-string",
        "az deployment group create",
        "azure_cost_budget.json",
        "AZURE_DATABASE_URL",
        "SUPABASE_DATABASE_URL",
    ):
        assert token in setup
    assert "az role assignment" not in setup
    assert "az ad sp" not in setup

    container_setup = (ROOT / "backend/scripts/azure_container_setup.sh").read_text(
        encoding="utf-8"
    )
    assert "AZURE_KEY_VAULT_NAME=" in container_setup
    assert "PORT=8000" in container_setup
    assert "must point to different databases" in container_setup
    assert "az role assignment" not in container_setup
    assert "az ad sp" not in container_setup

    import json

    budget_template = json.loads(
        (ROOT / "backend/scripts/azure_cost_budget.json").read_text(encoding="utf-8")
    )
    assert budget_template["resources"][0]["type"] == "Microsoft.Consumption/budgets"

    workflow = (ROOT / ".github/workflows/ci-cd.yml").read_text(encoding="utf-8")
    assert "deploy-container" in workflow
    assert "docker/build-push-action" in workflow
    assert "azure/container-apps-deploy" in workflow
    assert "AZURE_DATABASE_URL" not in workflow

    function_app = (ROOT / "backend/azure_functions/function_app.py").read_text(encoding="utf-8")
    assert "blob_trigger" in function_app
    assert "process_uploaded_document" in function_app
    assert "raw/{name}" in function_app
    assert "original\\.(?P<ext>" in function_app
