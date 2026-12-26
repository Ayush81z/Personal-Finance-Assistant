import hashlib
import io
import zipfile
from pathlib import Path

import pytest
from app.core.config import Settings
from app.db.session import get_database_manager, get_db
from app.infrastructure.storage import (
    LocalStorageProvider,
    StorageLimitExceededError,
    StoragePathError,
)
from app.main import create_app
from app.modules.documents.router import _get_storage
from app.modules.finance.models import Transaction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_db_ready, _db_reason = get_database_manager().check_connectivity()


def _make_pdf_bytes(text: str = "Fiscally Synthetic Statement") -> bytes:
    return f"%PDF-1.4\n1 0 obj <<>> endobj\n% {text}\n%%EOF\n".encode("ascii")


def _make_png_bytes() -> bytes:
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"


def _make_xlsx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types></Types>')
        zf.writestr("xl/workbook.xml", '<?xml version="1.0"?><workbook></workbook>')
    return buf.getvalue()


def test_local_storage_path_traversal_and_streaming_limit(tmp_path: Path) -> None:
    storage = LocalStorageProvider(tmp_path)

    with pytest.raises(StoragePathError):
        storage.store_file("../escape.pdf", io.BytesIO(b"%PDF-1.4"), max_bytes=1024)

    with pytest.raises(StoragePathError):
        storage.store_file("/abs/escape.pdf", io.BytesIO(b"%PDF-1.4"), max_bytes=1024)

    with pytest.raises(StorageLimitExceededError):
        storage.store_file("raw/u/d/original.pdf", io.BytesIO(b"x" * 200), max_bytes=100)

    # Temp dir should be clean after failed limit check
    assert list((tmp_path / ".tmp").iterdir()) == []

    meta = storage.store_file("raw/u/d/original.pdf", io.BytesIO(b"%PDF-1.4 test"), max_bytes=1024)
    assert meta.size_bytes == len(b"%PDF-1.4 test")
    assert meta.sha256_checksum == hashlib.sha256(b"%PDF-1.4 test").hexdigest()
    assert storage.exists("raw/u/d/original.pdf")
    assert storage.find_orphaned_keys([]) == ["raw/u/d/original.pdf"]
    assert storage.find_orphaned_keys(["raw/u/d/original.pdf"]) == []


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_document_ingestion_formats_duplicates_isolation_and_cleanup(tmp_path: Path) -> None:
    manager = get_database_manager()
    assert manager.engine is not None

    connection = manager.engine.connect()
    outer_tx = connection.begin()
    session = Session(bind=connection)

    app = create_app()
    storage = LocalStorageProvider(tmp_path)

    def _override_db():
        nested = session.begin_nested()
        try:
            yield session
            nested.commit()
        except Exception:
            nested.rollback()
            raise

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[_get_storage] = lambda: storage

    try:
        with TestClient(app) as client:
            # Register User A & User B
            r_a = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Doc User A",
                    "email": "doc.a@example.com",
                    "password": "doc-passphrase-alpha",
                },
            )
            assert r_a.status_code == 201
            user_a_id = r_a.json()["id"]

            r_b = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Doc User B",
                    "email": "doc.b@example.com",
                    "password": "doc-passphrase-bravo",
                },
            )
            assert r_b.status_code == 201

            tok_a = client.post(
                "/api/v1/auth/login",
                json={"email": "doc.a@example.com", "password": "doc-passphrase-alpha"},
            ).json()["access_token"]
            tok_b = client.post(
                "/api/v1/auth/login",
                json={"email": "doc.b@example.com", "password": "doc-passphrase-bravo"},
            ).json()["access_token"]
            h_a = {"Authorization": f"Bearer {tok_a}"}
            h_b = {"Authorization": f"Bearer {tok_b}"}

            # Create account & data source for User A
            acc_a_id = client.post(
                "/api/v1/accounts",
                headers=h_a,
                json={
                    "account_name": "HDFC Primary",
                    "institution_name": "HDFC",
                    "account_type": "savings",
                    "masked_account_number": "•••• 1234",
                },
            ).json()["id"]
            src_a_id = client.post(
                "/api/v1/data-sources",
                headers=h_a,
                json={
                    "source_name": "HDFC Statement Source",
                    "source_type": "bank_account",
                    "linked_account_id": acc_a_id,
                },
            ).json()["id"]

            # 1. Successful PDF upload with path-traversal filename sanitisation
            pdf_bytes = _make_pdf_bytes()
            up_pdf = client.post(
                "/api/v1/documents/upload",
                headers=h_a,
                files={"file": ("../../evil/statement.pdf", pdf_bytes, "application/pdf")},
                data={
                    "document_category": "bank_statement",
                    "financial_period": "Dec 2026",
                    "data_source_id": src_a_id,
                    "account_id": acc_a_id,
                },
            )
            assert up_pdf.status_code == 201
            pdf_data = up_pdf.json()
            assert pdf_data["original_filename"] == "statement.pdf"
            assert pdf_data["file_checksum"] == hashlib.sha256(pdf_bytes).hexdigest()
            assert pdf_data["processing_status"] == "pending_extraction"
            assert pdf_data["is_duplicate"] is False
            doc_id = pdf_data["document_id"]
            batch_id = pdf_data["import_batch_id"]
            assert batch_id is not None

            # Verify import batch has zero counts
            batch_res = client.get(f"/api/v1/imports/{batch_id}", headers=h_a)
            assert batch_res.status_code == 200
            assert batch_res.json()["total_records"] == 0
            assert batch_res.json()["processing_status"] == "pending_extraction"

            # Verify status & metadata endpoints
            st_res = client.get(f"/api/v1/documents/{doc_id}/status", headers=h_a)
            assert st_res.status_code == 200
            assert st_res.json()["processing_status"] == "pending_extraction"
            assert st_res.json()["latest_import_batch_id"] == batch_id

            # Verify download streams original bytes with safe header
            dl_res = client.get(f"/api/v1/documents/{doc_id}/download", headers=h_a)
            assert dl_res.status_code == 200
            assert dl_res.content == pdf_bytes
            assert "statement.pdf" in dl_res.headers["content-disposition"]

            # 2. Exact duplicate upload by same user -> 200, is_duplicate=True, same document_id
            dup_res = client.post(
                "/api/v1/documents/upload",
                headers=h_a,
                files={"file": ("statement_copy.pdf", pdf_bytes, "application/pdf")},
                data={"document_category": "bank_statement"},
            )
            assert dup_res.status_code == 200
            assert dup_res.json()["is_duplicate"] is True
            assert dup_res.json()["document_id"] == doc_id

            # 3. Same file uploaded by User B -> 201, isolated duplicate detection
            up_b = client.post(
                "/api/v1/documents/upload",
                headers=h_b,
                files={"file": ("statement.pdf", pdf_bytes, "application/pdf")},
                data={"document_category": "bank_statement"},
            )
            assert up_b.status_code == 201
            assert up_b.json()["is_duplicate"] is False
            assert up_b.json()["document_id"] != doc_id

            # 4. Cross-user access & association rejection
            assert client.get(f"/api/v1/documents/{doc_id}", headers=h_b).status_code == 404
            assert (
                client.get(f"/api/v1/documents/{doc_id}/download", headers=h_b).status_code == 404
            )
            cross_assoc = client.post(
                "/api/v1/documents/upload",
                headers=h_b,
                files={"file": ("b.csv", b"date,desc,amt\n2026-12-01,Test,100\n", "text/csv")},
                data={"document_category": "bank_statement", "account_id": acc_a_id},
            )
            assert cross_assoc.status_code == 404

            # 5. CSV, XLSX, and PNG uploads succeed
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={
                        "file": (
                            "txns.csv",
                            b"date,description,amount\n2026-12-01,Salary,50000\n",
                            "text/csv",
                        )
                    },
                    data={"document_category": "bank_statement"},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={
                        "file": (
                            "holdings.xlsx",
                            _make_xlsx_bytes(),
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        )
                    },
                    data={"document_category": "investment_statement"},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={"file": ("receipt.png", _make_png_bytes(), "image/png")},
                    data={"document_category": "other_financial_document"},
                ).status_code
                == 201
            )

            # 6. Validation rejections: unsupported ext, invalid signature, encrypted PDF, empty
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={"file": ("bad.exe", b"MZ...", "application/octet-stream")},
                    data={"document_category": "other_financial_document"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
                    data={"document_category": "bank_statement"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={"file": ("locked.pdf", b"%PDF-1.4\n/Encrypt\n", "application/pdf")},
                    data={"document_category": "bank_statement"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    "/api/v1/documents/upload",
                    headers=h_a,
                    files={"file": ("empty.csv", b"", "text/csv")},
                    data={"document_category": "bank_statement"},
                ).status_code
                == 400
            )

            # Verify no temp files left behind
            assert list((tmp_path / ".tmp").iterdir()) == []

            # Verify 0 transactions created during ingestion
            txn_count = session.query(Transaction).filter(Transaction.user_id == user_a_id).count()
            assert txn_count == 0
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer_tx.rollback()
        connection.close()


def test_upload_settings_limits() -> None:
    s = Settings(MAX_UPLOAD_SIZE_MB=20, ALLOWED_UPLOAD_EXTENSIONS=["PDF", ".csv"])
    assert s.max_upload_size_bytes == 20 * 1024 * 1024
    assert s.allowed_upload_extensions == ["pdf", "csv"]
