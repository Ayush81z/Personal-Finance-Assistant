from datetime import date
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from app.core.config import Settings, get_settings
from app.db.session import get_database_manager, get_db
from app.main import create_app
from app.modules.auth.security import hash_password
from app.modules.documents.models import (
    Document,
    DocumentTransactionLink,
    ImportBatch,
    ImportRecord,
)
from app.modules.finance.models import (
    AccountBalanceSnapshot,
    FinancialAccount,
    Transaction,
)
from app.modules.imports.models import ImportAppliedRecord, ImportApprovalAudit
from app.modules.intelligence.service import IntelligenceService
from app.modules.users.models import User, UserPreference
from fastapi.testclient import TestClient

_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.mark.skipif(not _db_ready, reason=f"PostgreSQL unavailable: {_db_reason}")
def test_checkpoint_e_review_reconciliation_approval_verification_and_reversal() -> None:
    manager = get_database_manager()
    assert manager.session_factory is not None

    email = f"chk-e-{uuid4().hex[:10]}@example.com"
    password = "checkpoint-e-passphrase-1234"
    user_id: UUID | None = None

    with manager.session_factory() as db:
        user = User(
            full_name="Checkpoint E User",
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            tax_residence="India",
        )
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id, currency="INR", preferred_financial_year="2026-27"))

        acc_a = FinancialAccount(
            user_id=user.id,
            account_name="HDFC Savings",
            institution_name="HDFC",
            account_type="savings",
            masked_account_number="XXXX1111",
            currency="INR",
            status="active",
        )
        acc_b = FinancialAccount(
            user_id=user.id,
            account_name="ICICI Savings",
            institution_name="ICICI",
            account_type="savings",
            masked_account_number="XXXX2222",
            currency="INR",
            status="active",
        )
        db.add_all([acc_a, acc_b])
        db.flush()

        db.add(
            AccountBalanceSnapshot(
                user_id=user.id,
                account_id=acc_a.id,
                balance=Decimal("100000.00"),
                balance_date=date(2026, 3, 31),
                provenance="user_declared",
            )
        )
        db.add(
            AccountBalanceSnapshot(
                user_id=user.id,
                account_id=acc_b.id,
                balance=Decimal("50000.00"),
                balance_date=date(2026, 3, 31),
                provenance="user_declared",
            )
        )

        # Pre-existing manual salary transaction for overlapping / payslip reconciliation
        manual_salary = Transaction(
            user_id=user.id,
            account_id=acc_a.id,
            transaction_date=date(2026, 4, 5),
            description="April Salary",
            amount=Decimal("50000.00"),
            direction="credit",
            transaction_type="income",
            provenance="user_declared",
            verification_status="verified",
        )
        db.add(manual_salary)
        db.flush()

        # Bank statement batch with:
        # 1) Valid grocery expense (accepted)
        # 2) Rejected loan repayment (invalid amount + missing date) -> corrected in review
        # 3) Overlapping salary duplicate -> linked to manual_salary
        # 4) Credit card repayment (excluded from consumption expenditure)
        # 5) Closing balance snapshot (must NOT add cash inflow)
        doc_bank = Document(
            user_id=user.id,
            original_filename="hdfc_apr_2026.csv",
            document_type="bank_statement",
            mime_type="text/csv",
            file_size=512,
            file_checksum=uuid4().hex + uuid4().hex,
            storage_reference=f"raw/{user.id}/test_bank.csv",
            processing_status="extracted",
            verification_status="needs_review",
        )
        db.add(doc_bank)
        db.flush()

        batch_bank = ImportBatch(
            user_id=user.id,
            document_id=doc_bank.id,
            import_type="document_upload",
            processing_status="awaiting_review",
            total_records=5,
            accepted_records=3,
            duplicate_records=1,
            rejected_records=1,
            review_required_records=0,
        )
        db.add(batch_bank)
        db.flush()

        rec1 = ImportRecord(
            import_id=batch_bank.id,
            source_row_number=1,
            raw_payload={"Date": "2026-04-06", "Description": "Grocery Store", "Debit": "2000.00"},
            transformed_payload={
                "transaction_date": "2026-04-06",
                "description": "Grocery Store",
                "amount": "2000.00",
                "direction": "debit",
                "transaction_type": "essential_expense",
            },
            record_fingerprint=uuid4().hex,
            validation_status="accepted",
        )
        rec2 = ImportRecord(
            import_id=batch_bank.id,
            source_row_number=2,
            raw_payload={"Date": "bad", "Description": "Home Loan EMI", "Debit": "bad"},
            transformed_payload={
                "transaction_date": None,
                "description": "Home Loan EMI",
                "amount": None,
                "direction": "debit",
                "transaction_type": "debt_repayment",
            },
            record_fingerprint=uuid4().hex,
            validation_status="rejected",
            validation_errors={"codes": ["MISSING_OR_INVALID_DATE", "INVALID_OR_NON_POSITIVE_AMOUNT"]},
        )
        rec3 = ImportRecord(
            import_id=batch_bank.id,
            source_row_number=3,
            raw_payload={"Date": "2026-04-05", "Description": "April Salary", "Credit": "50000.00"},
            transformed_payload={
                "transaction_date": "2026-04-05",
                "description": "April Salary",
                "amount": "50000.00",
                "direction": "credit",
                "transaction_type": "income",
                "account_id": str(acc_a.id),
            },
            record_fingerprint=uuid4().hex,
            validation_status="duplicate",
            matched_transaction_id=manual_salary.id,
        )
        rec4 = ImportRecord(
            import_id=batch_bank.id,
            source_row_number=4,
            raw_payload={"Date": "2026-04-10", "Description": "CC Bill Pay", "Debit": "5000.00"},
            transformed_payload={
                "transaction_date": "2026-04-10",
                "description": "CC Bill Pay",
                "amount": "5000.00",
                "direction": "debit",
                "transaction_type": "credit_card_repayment",
            },
            record_fingerprint=uuid4().hex,
            validation_status="accepted",
        )
        rec5 = ImportRecord(
            import_id=batch_bank.id,
            source_row_number=5,
            raw_payload={"Date": "2026-04-30", "Description": "Closing Balance", "Balance": "135000.00"},
            transformed_payload={
                "transaction_date": "2026-04-30",
                "description": "Closing Balance",
                "running_balance": "135000.00",
                "record_kind": "balance_snapshot",
            },
            record_fingerprint=uuid4().hex,
            validation_status="accepted",
        )
        db.add_all([rec1, rec2, rec3, rec4, rec5])

        # Payslip batch to verify payslip <-> bank salary matching
        doc_pay = Document(
            user_id=user.id,
            original_filename="apr_payslip.pdf",
            document_type="payslip",
            mime_type="application/pdf",
            file_size=1024,
            file_checksum=uuid4().hex + uuid4().hex,
            storage_reference=f"raw/{user.id}/test_payslip.pdf",
            processing_status="extracted",
            verification_status="needs_review",
        )
        db.add(doc_pay)
        db.flush()
        batch_pay = ImportBatch(
            user_id=user.id,
            document_id=doc_pay.id,
            import_type="document_upload",
            processing_status="ready_for_import",
            total_records=1,
            accepted_records=1,
        )
        db.add(batch_pay)
        db.flush()
        rec_pay = ImportRecord(
            import_id=batch_pay.id,
            source_row_number=1,
            raw_payload={"Date": "2026-04-05", "NetPay": "50000.00"},
            transformed_payload={
                "transaction_date": "2026-04-05",
                "description": "Net Salary Credit",
                "amount": "50000.00",
                "direction": "credit",
                "transaction_type": "income",
            },
            record_fingerprint=uuid4().hex,
            validation_status="accepted",
        )
        db.add(rec_pay)
        db.commit()

        user_id = user.id
        acc_a_id = acc_a.id
        manual_salary_id = manual_salary.id
        batch_bank_id = batch_bank.id
        batch_pay_id = batch_pay.id
        rec1_id, rec2_id, rec3_id, rec4_id, rec5_id = rec1.id, rec2.id, rec3.id, rec4.id, rec5.id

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
    app.dependency_overrides[get_settings] = lambda: Settings(AIRFLOW_ENABLED=False)

    try:
        with TestClient(app) as client:
            tok = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            ).json()["access_token"]
            hdrs = {"Authorization": f"Bearer {tok}"}

            # 1. Inspect review detail & verify reconciliation matches on rec3 and payslip
            rev = client.get(f"/api/v1/imports/{batch_bank_id}/review", headers=hdrs)
            assert rev.status_code == 200
            rev_data = rev.json()
            assert rev_data["review_version"] == 1
            r3_item = next(r for r in rev_data["records"] if r["id"] == str(rec3_id))
            assert any(
                m["transaction_id"] == str(manual_salary_id) for m in r3_item["reconciliation_matches"]
            )

            pay_rev = client.get(f"/api/v1/imports/{batch_pay_id}/review", headers=hdrs).json()
            assert any(
                m["match_type"] == "payslip_bank_salary_match"
                for m in pay_rev["records"][0]["reconciliation_matches"]
            )

            # 2. Cannot approve rejected rec2 before correction
            bad_dec = client.post(
                f"/api/v1/imports/{batch_bank_id}/records/{rec2_id}/decide",
                headers=hdrs,
                json={"decision": "approved"},
            )
            assert bad_dec.status_code == 400

            # 3. Loan principal+interest mismatch rejected on correction, then fixed
            bad_loan = client.patch(
                f"/api/v1/imports/{batch_bank_id}/records/{rec2_id}/correct",
                headers=hdrs,
                json={
                    "transaction_date": "2026-04-08",
                    "amount": "8000.00",
                    "principal_amount": "5000.00",
                    "interest_amount": "2000.00",
                    "account_id": str(acc_a_id),
                },
            )
            assert bad_loan.status_code == 200
            assert bad_loan.json()["validation_status"] == "rejected"

            good_loan = client.patch(
                f"/api/v1/imports/{batch_bank_id}/records/{rec2_id}/correct",
                headers=hdrs,
                json={
                    "transaction_date": "2026-04-08",
                    "amount": "8000.00",
                    "principal_amount": "6000.00",
                    "interest_amount": "2000.00",
                    "account_id": str(acc_a_id),
                },
            )
            assert good_loan.status_code == 200
            assert good_loan.json()["validation_status"] == "accepted"
            # Original raw_payload preserved separately from user_corrections
            assert good_loan.json()["raw_payload"]["Debit"] == "bad"

            # 4. Assign account to rec1, rec4, rec5 and resolve rec3 duplicate -> link_existing
            for rid in (rec1_id, rec4_id, rec5_id):
                r = client.patch(
                    f"/api/v1/imports/{batch_bank_id}/records/{rid}/correct",
                    headers=hdrs,
                    json={"account_id": str(acc_a_id)},
                )
                assert r.status_code == 200

            dup_res = client.post(
                f"/api/v1/imports/{batch_bank_id}/records/{rec3_id}/resolve-duplicate",
                headers=hdrs,
                json={"resolution": "link_existing", "matched_transaction_id": str(manual_salary_id)},
            )
            assert dup_res.status_code == 200
            assert dup_res.json()["review_decision"] == "matched_existing"

            # 5. Bulk approve eligible records
            bulk = client.post(
                f"/api/v1/imports/{batch_bank_id}/records/bulk-decide",
                headers=hdrs,
                json={"decision": "approved", "only_eligible": True},
            )
            assert bulk.status_code == 200
            cur_ver = bulk.json()["review_version"]

            # 6. Preview import & verify stale version fails (409)
            prev = client.get(f"/api/v1/imports/{batch_bank_id}/preview", headers=hdrs)
            assert prev.status_code == 200
            prev_data = prev.json()
            assert prev_data["can_approve"] is True
            assert prev_data["expected_financial_impact"]["created_transactions_count"] == 3
            assert prev_data["expected_financial_impact"]["linked_evidence_count"] == 1
            assert prev_data["expected_financial_impact"]["cash_delta"] == "-15000.00"

            stale = client.post(
                f"/api/v1/imports/{batch_bank_id}/approve",
                headers=hdrs,
                json={"expected_review_version": cur_ver - 1, "idempotency_key": "stale-key"},
            )
            assert stale.status_code == 409

            # 7. Simulated failure mid-approval rolls back atomically
            with (
                patch(
                    "app.modules.imports.service.ImportsService._create_account_snapshot",
                    side_effect=RuntimeError("Simulated DB failure"),
                ),
                pytest.raises(RuntimeError),
            ):
                client.post(
                    f"/api/v1/imports/{batch_bank_id}/approve",
                    headers=hdrs,
                    json={"expected_review_version": cur_ver, "idempotency_key": "fail-key"},
                )

            with manager.session_factory() as db:
                assert (
                    db.query(Transaction)
                    .filter(Transaction.import_id == batch_bank_id)
                    .count()
                    == 0
                )

            # 8. Approve import + verify idempotent replay + Digital Twin verification
            idem_key = f"approve-{uuid4()}"
            app_resp = client.post(
                f"/api/v1/imports/{batch_bank_id}/approve",
                headers=hdrs,
                json={"expected_review_version": cur_ver, "idempotency_key": idem_key},
            )
            assert app_resp.status_code == 200, app_resp.text
            app_data = app_resp.json()
            assert app_data["processing_status"] == "completed"
            assert app_data["created_records_count"] == 4
            assert app_data["linked_evidence_count"] == 1
            assert app_data["verification_status"] == "verified"

            replay = client.post(
                f"/api/v1/imports/{batch_bank_id}/approve",
                headers=hdrs,
                json={"expected_review_version": cur_ver, "idempotency_key": idem_key},
            )
            assert replay.status_code == 200
            assert replay.json()["audit_id"] == app_data["audit_id"]

            # Verify Digital Twin cashflow: CC repayment excluded from consumption expenditure
            with manager.session_factory() as db:
                cf = IntelligenceService(db).get_cashflow_summary(
                    user_id, start_date=date(2026, 4, 1), end_date=date(2026, 4, 30)
                )
                assert cf.consumption_expenditure == Decimal("2000.00")
                assert cf.interest_expenditure == Decimal("2000.00")

            # 9. Reverse import -> removes created records, keeps pre-existing manual_salary
            rev_resp = client.post(
                f"/api/v1/imports/{batch_bank_id}/reverse",
                headers=hdrs,
                json={"reason": "Testing safe reversal"},
            )
            assert rev_resp.status_code == 200, rev_resp.text
            assert rev_resp.json()["processing_status"] == "reversed"
            assert rev_resp.json()["reversed_records_count"] == 4
            assert rev_resp.json()["unlinked_evidence_count"] == 1

            with manager.session_factory() as db:
                assert db.get(Transaction, manual_salary_id) is not None
                assert (
                    db.query(Transaction).filter(Transaction.import_id == batch_bank_id).count()
                    == 0
                )

            # Verify audits & applied-records endpoints
            audits = client.get(f"/api/v1/imports/{batch_bank_id}/audits", headers=hdrs)
            assert audits.status_code == 200
            assert len(audits.json()) == 2
            applied = client.get(f"/api/v1/imports/{batch_bank_id}/applied-records", headers=hdrs)
            assert applied.status_code == 200
            assert all(r["reversed_at"] is not None for r in applied.json())
    finally:
        app.dependency_overrides.clear()
        if user_id is not None:
            with manager.session_factory() as db:
                db.query(ImportApprovalAudit).filter(ImportApprovalAudit.user_id == user_id).delete()
                db.query(ImportAppliedRecord).filter(ImportAppliedRecord.user_id == user_id).delete()
                db.query(DocumentTransactionLink).filter(DocumentTransactionLink.user_id == user_id).delete()
                db.query(ImportRecord).filter(
                    ImportRecord.import_id.in_([batch_bank_id, batch_pay_id])
                ).delete(synchronize_session=False)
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
