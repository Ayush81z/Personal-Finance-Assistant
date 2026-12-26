import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import httpx
import pytest
from app.core.config import Settings, get_settings
from app.db.session import get_database_manager, get_db
from app.infrastructure.airflow.client import AirflowClient, AirflowClientError
from app.infrastructure.storage import LocalStorageProvider
from app.main import create_app
from app.modules.auth.security import hash_password
from app.modules.documents.models import Document, ImportBatch, ImportRecord
from app.modules.documents.repository import DocumentsRepository
from app.modules.documents.router import _get_storage
from app.modules.etl.models import EtlRun
from app.modules.etl.pipeline import run_etl_for_import_batch
from app.modules.etl.spark_session import build_spark_session
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.extraction.repository import ExtractionRepository
from app.modules.extraction.service import ExtractionService
from app.modules.users.models import User, UserPreference
from fastapi.testclient import TestClient

_db_ready, _db_reason = get_database_manager().check_connectivity()


def test_spark_event_log_configuration(tmp_path: Path) -> None:
    event_dir = tmp_path / "spark-events"
    settings = Settings(
        SPARK_EVENT_LOG_ENABLED=True,
        SPARK_EVENT_LOG_DIR=str(event_dir),
    )
    spark = build_spark_session(settings)
    try:
        assert event_dir.exists()
        if os.name != "nt" or os.environ.get("HADOOP_HOME"):
            assert spark.conf.get("spark.eventLog.enabled") == "true"
            assert spark.conf.get("spark.eventLog.dir") == event_dir.resolve().as_uri()
    finally:
        spark.stop()


def test_airflow_client_idempotent_trigger_and_failure() -> None:
    settings = Settings(
        airflow_api_base_url="http://airflow-test:8080",
        airflow_api_username="airflow",
        airflow_api_password="secret",
        airflow_ingestion_dag_id="financial_document_ingestion",
    )
    client = AirflowClient(settings)
    batch_id = uuid4()
    expected_run_id = f"fiscally_batch_{batch_id}"

    mock_http = MagicMock()
    mock_http.__enter__.return_value = mock_http
    mock_http.__exit__.return_value = None

    token_resp = MagicMock(status_code=200)
    token_resp.json.return_value = {"access_token": "jwt-token"}
    conflict_resp = MagicMock(status_code=409, text="Already exists")
    mock_http.post.side_effect = [token_resp, conflict_resp]

    with patch("app.infrastructure.airflow.client.httpx.Client", return_value=mock_http):
        run_id = client.trigger_ingestion_dag(batch_id)
    assert run_id == expected_run_id

    mock_http.post.side_effect = httpx.ConnectError("connection refused")
    with (
        patch("app.infrastructure.airflow.client.httpx.Client", return_value=mock_http),
        pytest.raises(AirflowClientError),
    ):
        client.trigger_ingestion_dag(batch_id)


@pytest.mark.skipif(not _db_ready, reason=f"PostgreSQL unavailable: {_db_reason}")
def test_upload_airflow_resilience_manual_dispatch_and_artifacts(tmp_path: Path) -> None:
    manager = get_database_manager()
    assert manager.session_factory is not None

    storage_root = tmp_path / "storage"
    artifacts_root = tmp_path / "etl-artifacts"
    event_dir = tmp_path / "spark-events"

    test_settings = Settings(
        AIRFLOW_ENABLED=True,
        LOCAL_STORAGE_ROOT=str(storage_root),
        ETL_ARTIFACTS_ROOT=str(artifacts_root),
        SPARK_EVENT_LOG_ENABLED=True,
        SPARK_EVENT_LOG_DIR=str(event_dir),
    )

    email = f"airflow-test-{uuid4().hex[:10]}@example.com"
    password = "test-passphrase-1234"
    user_id = None
    doc_id = None
    batch_id = None

    with manager.session_factory() as db:
        user = User(
            full_name="Airflow Test User",
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            tax_residence="India",
        )
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id, currency="INR", preferred_financial_year="2026-27"))
        db.commit()
        user_id = user.id

    app = create_app()

    def _override_db():
        with manager.session_factory() as s:
            try:
                yield s
                s.commit()
            except Exception:
                s.rollback()
                raise

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[_get_storage] = lambda: LocalStorageProvider(str(storage_root))

    try:
        with TestClient(app) as client:
            login_resp = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            )
            assert login_resp.status_code == 200
            token = login_resp.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            csv_bytes = (
                b"Date,Description,Debit,Credit,Balance\n"
                b"2026-04-01,Opening Balance,,,10000.00\n"
                b"2026-04-05,Salary Credit,,50000.00,60000.00\n"
                b"2026-04-10,Invalid Row,abc,,\n"
            )

            with patch(
                "app.infrastructure.airflow.AirflowClient.trigger_ingestion_dag",
                side_effect=AirflowClientError("Airflow offline"),
            ):
                upload_resp = client.post(
                    "/api/v1/documents/upload",
                    headers=headers,
                    data={"document_category": "bank_statement"},
                    files={"file": ("statement.csv", csv_bytes, "text/csv")},
                )
            assert upload_resp.status_code == 201
            upload_data = upload_resp.json()
            doc_id = UUID(upload_data["document_id"])
            batch_id = UUID(upload_data["import_batch_id"])
            assert upload_data["processing_status"] == "pending_extraction"

            import_resp = client.get(f"/api/v1/imports/{batch_id}", headers=headers)
            assert import_resp.status_code == 200
            assert import_resp.json()["dispatch_status"] == "dispatch_failed"

            expected_run_id = f"fiscally_batch_{batch_id}"
            with patch(
                "app.infrastructure.airflow.AirflowClient.trigger_ingestion_dag",
                return_value=expected_run_id,
            ):
                dispatch_resp = client.post(
                    f"/api/v1/imports/{batch_id}/dispatch",
                    headers=headers,
                )
            assert dispatch_resp.status_code == 200
            dispatched_data = dispatch_resp.json()
            assert dispatched_data["dispatch_status"] == "dispatched"
            assert dispatched_data["processing_status"] == "queued"
            assert dispatched_data["airflow_dag_run_id"] == expected_run_id

        with manager.session_factory() as db:
            ext_service = ExtractionService(
                session=db,
                doc_repo=DocumentsRepository(db),
                extraction_repo=ExtractionRepository(db),
                storage=LocalStorageProvider(str(storage_root)),
                settings=test_settings,
            )
            ext_service.extract_document(user_id, doc_id)
            db.commit()

            etl_result = run_etl_for_import_batch(db, batch_id, test_settings, user_id=user_id)
            db.commit()
            assert etl_result.etl_run.input_record_count >= 1

        batch_artifacts = artifacts_root / str(batch_id)
        assert (batch_artifacts / "bronze_extracted.json").exists()
        assert (batch_artifacts / "quarantined_records.json").exists()
        assert (batch_artifacts / "reconciliation_report.json").exists()
        bronze = json.loads((batch_artifacts / "bronze_extracted.json").read_text(encoding="utf-8"))
        assert bronze["import_batch_id"] == str(batch_id)
        assert bronze["total_records"] >= 1
    finally:
        app.dependency_overrides.clear()
        with manager.session_factory() as db:
            if batch_id is not None:
                db.query(ImportRecord).filter(ImportRecord.import_id == batch_id).delete()
                db.query(EtlRun).filter(EtlRun.import_batch_id == batch_id).delete()
            if doc_id is not None:
                run_ids = [
                    r[0]
                    for r in db.query(ExtractionRun.id)
                    .filter(ExtractionRun.document_id == doc_id)
                    .all()
                ]
                if run_ids:
                    db.query(ExtractedRecord).filter(
                        ExtractedRecord.extraction_run_id.in_(run_ids)
                    ).delete(synchronize_session=False)
                db.query(ExtractionRun).filter(ExtractionRun.document_id == doc_id).delete()
            if batch_id is not None:
                db.query(ImportBatch).filter(ImportBatch.id == batch_id).delete()
            if doc_id is not None:
                db.query(Document).filter(Document.id == doc_id).delete()
            if user_id is not None:
                db.query(UserPreference).filter(UserPreference.user_id == user_id).delete()
                db.query(User).filter(User.id == user_id).delete()
            db.commit()
