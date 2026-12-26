from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from app.core.config import Settings, get_settings
from app.db.session import get_database_manager, get_db
from app.infrastructure.storage import LocalStorageProvider
from app.main import create_app
from app.modules.auth.security import hash_password
from app.modules.documents.models import (
    Document,
    DocumentTransactionLink,
    ImportBatch,
)
from app.modules.documents.router import _get_storage
from app.modules.etl.analytics_job import run_monthly_analytics_etl
from app.modules.etl.models import MonthlyAnalytics
from app.modules.extraction.models import ExtractedRecord, ExtractionRun
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    Transaction,
)
from app.modules.intelligence.service import IntelligenceService
from app.modules.users.models import User, UserPreference
from fastapi.testclient import TestClient

_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.mark.skipif(not _db_ready, reason=f"PostgreSQL unavailable: {_db_reason}")
def test_simplified_upload_preview_confirm_and_pyspark_analytics(tmp_path: Path) -> None:
    manager = get_database_manager()
    assert manager.session_factory is not None

    storage_root = tmp_path / "storage"
    test_settings = Settings(LOCAL_STORAGE_ROOT=str(storage_root))

    email = f"simple-s3-{uuid4().hex[:10]}@example.com"
    password = "simple-stage3-passphrase-1234"
    user_id: UUID | None = None

    with manager.session_factory() as db:
        user = User(
            full_name="Simplified Stage 3 User",
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            tax_residence="India",
        )
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id, currency="INR", preferred_financial_year="2026-27"))
        acc = FinancialAccount(
            user_id=user.id,
            account_name="HDFC Savings",
            institution_name="HDFC",
            account_type="savings",
            masked_account_number="XXXX1111",
            currency="INR",
            status="active",
        )
        db.add(acc)
        db.flush()
        db.add(
            AccountBalanceSnapshot(
                user_id=user.id,
                account_id=acc.id,
                balance=Decimal("100000.00"),
                balance_date=date(2026, 3, 31),
                provenance="user_declared",
            )
        )
        # Pre-existing manual transaction to verify duplicate detection
        db.add(
            Transaction(
                user_id=user.id,
                account_id=acc.id,
                transaction_date=date(2026, 4, 5),
                description="Salary Credit",
                amount=Decimal("50000.00"),
                direction="credit",
                transaction_type="income",
                provenance="user_declared",
                verification_status="verified",
            )
        )
        db.commit()
        user_id = user.id
        acc_id = acc.id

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
            tok = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            ).json()["access_token"]
            hdrs = {"Authorization": f"Bearer {tok}"}

            csv_bytes = (
                b"Date,Description,Debit,Credit,Balance\n"
                b"2026-04-05,Salary Credit,,50000.00,150000.00\n"
                b"2026-04-06,Apartment Rent,20000.00,,130000.00\n"
                b"invalid-date,Corrupted Row,bad,,\n"
            )
            up = client.post(
                "/api/v1/documents/upload",
                headers=hdrs,
                data={"document_category": "bank_statement", "account_id": str(acc_id)},
                files={"file": ("apr_stmt.csv", csv_bytes, "text/csv")},
            )
            assert up.status_code == 201, up.text
            doc_id = up.json()["document_id"]

            prev = client.post(
                f"/api/v1/documents/{doc_id}/preview-import",
                headers=hdrs,
            )
            assert prev.status_code == 200, prev.text
            p_data = prev.json()
            assert p_data["valid_count"] == 1
            assert p_data["duplicate_count"] == 1
            assert p_data["invalid_count"] == 1
            assert p_data["can_import"] is True

            conf = client.post(
                f"/api/v1/documents/{doc_id}/confirm-import",
                headers=hdrs,
            )
            assert conf.status_code == 200, conf.text
            c_data = conf.json()
            assert c_data["imported_count"] == 1
            assert c_data["skipped_duplicates"] == 1
            assert c_data["skipped_invalid"] == 1

            # Verify Digital Twin updated (100k + 50k - 20k = 130k)
            with manager.session_factory() as db:
                pos = IntelligenceService(db)._compute_position_totals(user_id)
                assert pos["available_cash"] == Decimal("130000.00")

                # Run independent PySpark analytics ETL job
                rows = run_monthly_analytics_etl(db, test_settings, user_id=user_id)
                db.commit()
                assert len(rows) == 1
                assert rows[0].month_key == "2026-04"
                assert rows[0].total_income == Decimal("50000.00")
                assert rows[0].total_expenditure == Decimal("20000.00")
                assert rows[0].net_savings == Decimal("30000.00")
                assert rows[0].savings_rate == Decimal("60.00")

            # Verify analytics API endpoint returns persisted row
            ana_resp = client.get("/api/v1/analytics/monthly", headers=hdrs)
            assert ana_resp.status_code == 200
            assert len(ana_resp.json()) == 1
    finally:
        app.dependency_overrides.clear()
        if user_id is not None:
            with manager.session_factory() as db:
                db.query(MonthlyAnalytics).filter(MonthlyAnalytics.user_id == user_id).delete()
                db.query(DocumentTransactionLink).filter(
                    DocumentTransactionLink.user_id == user_id
                ).delete()
                db.query(ExtractedRecord).filter(ExtractedRecord.user_id == user_id).delete()
                db.query(ExtractionRun).filter(ExtractionRun.user_id == user_id).delete()
                db.query(ImportBatch).filter(ImportBatch.user_id == user_id).delete()
                db.query(Document).filter(Document.user_id == user_id).delete()
                db.query(Transaction).filter(Transaction.user_id == user_id).delete()
                db.query(AccountBalanceSnapshot).filter(
                    AccountBalanceSnapshot.user_id == user_id
                ).delete()
                db.query(FinancialAccount).filter(FinancialAccount.user_id == user_id).delete()
                db.query(UserPreference).filter(UserPreference.user_id == user_id).delete()
                db.query(User).filter(User.id == user_id).delete()
                db.commit()
