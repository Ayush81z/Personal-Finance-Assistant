import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.db.session import get_database_manager, get_db
from app.infrastructure.storage import LocalStorageProvider
from app.main import create_app
from app.modules.documents.router import _get_storage
from app.modules.etl.deduplication import deduplicate_records
from app.modules.etl.pipeline import run_etl_for_import_batch
from app.modules.etl.reconciliation import reconcile_bank_statement
from app.modules.etl.schemas import (
    EXISTING_TXN_SCHEMA,
    EXTRACTION_INPUT_SCHEMA,
    PRIOR_STAGED_SCHEMA,
)
from app.modules.etl.spark_session import build_spark_session
from app.modules.etl.transforms import transform_extraction_records
from app.modules.etl.validation import validate_transformed_records
from app.modules.finance.models import Transaction
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

_db_ready, _db_reason = get_database_manager().check_connectivity()


@pytest.fixture(scope="module")
def spark_session():
    spark = build_spark_session(Settings())
    try:
        yield spark
    finally:
        spark.stop()


def test_spark_etl_transforms_validation_dedup_and_reconciliation(spark_session) -> None:
    acc_id = str(uuid4())
    doc_id = str(uuid4())
    batch_id = str(uuid4())
    run_id = str(uuid4())

    def _row(seq: int, cand: dict, review: bool = False):
        return (
            str(uuid4()),
            run_id,
            doc_id,
            batch_id,
            seq,
            "bank_transaction_candidate",
            1,
            seq + 1,
            None,
            json.dumps(cand),
            json.dumps(cand),
            review,
            "[]",
            acc_id,
            "2026-12-01",
            "2026-12-31",
        )

    rows = [
        # 1. Valid salary credit
        _row(
            1,
            {
                "transaction_date": "2026-12-01",
                "description": "Salary Credit",
                "reference": "NEFT100",
                "credit_amount": "50000.00",
                "running_balance": "150000.00",
                "currency": "INR",
            },
        ),
        # 2. Valid rent debit
        _row(
            2,
            {
                "transaction_date": "2026-12-05",
                "description": "Rent Payment",
                "reference": "IMPS200",
                "debit_amount": "20000.00",
                "running_balance": "130000.00",
                "currency": "INR",
            },
        ),
        # 3. Confirmed duplicate within batch (same reference NEFT100)
        _row(
            3,
            {
                "transaction_date": "2026-12-01",
                "description": "Salary Credit",
                "reference": "NEFT100",
                "credit_amount": "50000.00",
                "running_balance": "130000.00",
                "currency": "INR",
            },
        ),
        # 4. Valid coffee purchase (no reference)
        _row(
            4,
            {
                "transaction_date": "2026-12-06",
                "description": "Coffee Shop",
                "debit_amount": "500.00",
                "running_balance": "129500.00",
                "currency": "INR",
            },
        ),
        # 5. Legitimate identical coffee purchase (no reference) -> possible duplicate (review_required, NOT rejected/discarded)
        _row(
            5,
            {
                "transaction_date": "2026-12-06",
                "description": "Coffee Shop",
                "debit_amount": "500.00",
                "running_balance": "129000.00",
                "currency": "INR",
            },
        ),
        # 6. Invalid date & missing amount -> rejected
        _row(
            6,
            {"transaction_date": None, "description": "Corrupt Row", "currency": "INR"},
            review=True,
        ),
    ]

    input_df = spark_session.createDataFrame(rows, schema=EXTRACTION_INPUT_SCHEMA)
    prior_df = spark_session.createDataFrame([], schema=PRIOR_STAGED_SCHEMA)
    existing_df = spark_session.createDataFrame(
        [
            (str(uuid4()), acc_id, date(2026, 12, 10), "debit", Decimal("1000.00"), "EXT999"),
        ],
        schema=EXISTING_TXN_SCHEMA,
    )

    transformed = transform_extraction_records(input_df)
    validated = validate_transformed_records(transformed)
    deduped = deduplicate_records(validated, prior_df, existing_df)

    by_seq = {int(r["sequence_number"]): r for r in deduped.collect()}
    assert by_seq[1]["disposition"] == "accepted"
    assert str(by_seq[1]["amount"]) == "50000.00"
    assert by_seq[2]["disposition"] == "accepted"
    assert by_seq[3]["disposition"] == "duplicate"
    assert by_seq[4]["disposition"] == "accepted"
    assert by_seq[5]["disposition"] == "review_required"
    assert "POSSIBLE_DUPLICATE_IN_BATCH" in list(by_seq[5]["dup_codes"])
    assert by_seq[6]["disposition"] == "rejected"
    assert "MISSING_OR_INVALID_DATE" in list(by_seq[6]["blocking_codes"])

    # Balanced statement check on clean rows (1, 2, 4, 5): opening 100000 + 50000 - 21000 = 129000
    clean_df = deduped.filter(deduped["sequence_number"].isin(1, 2, 4, 5))
    recon_ok = reconcile_bank_statement(
        clean_df,
        opening_balance_str="100000.00",
        reported_closing_str="129000.00",
        tolerance_str="0.01",
    )
    assert recon_ok["reconciliation_status"] == "matched"
    assert recon_ok["reconciliation_difference"] == "0.00"

    # Unbalanced statement check
    recon_bad = reconcile_bank_statement(
        clean_df,
        opening_balance_str="100000.00",
        reported_closing_str="125000.00",
        tolerance_str="0.01",
    )
    assert recon_bad["reconciliation_status"] == "mismatched"
    assert recon_bad["reconciliation_difference"] == "4000.00"


@pytest.mark.skipif(not _db_ready, reason=f"Live PostgreSQL unavailable: {_db_reason}")
def test_pyspark_etl_postgres_integration_and_idempotency(tmp_path: Path, spark_session) -> None:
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
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "ETL Tester",
                    "email": "etl.tester@example.com",
                    "password": "etl-passphrase-1234",
                },
            )
            assert reg.status_code == 201
            user_id = reg.json()["id"]
            tok = client.post(
                "/api/v1/auth/login",
                json={"email": "etl.tester@example.com", "password": "etl-passphrase-1234"},
            ).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}

            acc_id = client.post(
                "/api/v1/accounts",
                headers=h,
                json={
                    "account_name": "HDFC ETL",
                    "institution_name": "HDFC",
                    "account_type": "savings",
                    "masked_account_number": "•••• 8888",
                },
            ).json()["id"]

            csv_bytes = (
                b"Date,Narration,Ref No,Withdrawal,Deposit,Balance\n"
                b'01/12/2026,Salary Credit,REF1,,"50,000.00","1,50,000.00"\n'
                b'05/12/2026,Rent,REF2,"20,000.00",,"1,30,000.00"\n'
                b'06/12/2026,Coffee,,"500.00",,"1,29,500.00"\n'
                b'06/12/2026,Coffee,,"500.00",,"1,29,000.00"\n'
            )

            up = client.post(
                "/api/v1/documents/upload",
                headers=h,
                files={"file": ("etl_bank.csv", csv_bytes, "text/csv")},
                data={"document_category": "bank_statement", "account_id": acc_id},
            )
            assert up.status_code == 201
            doc_id = up.json()["document_id"]
            batch_id = up.json()["import_batch_id"]

            ext = client.post(f"/api/v1/documents/{doc_id}/extract", headers=h)
            assert ext.status_code == 200

            # Run PySpark ETL twice using the shared SparkSession (idempotent staging)
            from uuid import UUID

            etl1 = run_etl_for_import_batch(
                session, UUID(batch_id), Settings(), user_id=UUID(user_id), spark=spark_session
            )
            assert etl1.etl_run.input_record_count == 4
            assert etl1.etl_run.accepted_count == 3
            assert etl1.etl_run.review_required_count == 1
            assert etl1.etl_run.rejected_count == 0
            assert etl1.etl_run.duplicate_count == 0

            etl2 = run_etl_for_import_batch(
                session, UUID(batch_id), Settings(), user_id=UUID(user_id), spark=spark_session
            )
            assert etl2.etl_run.id != etl1.etl_run.id
            assert etl2.etl_run.input_record_count == 4

            # Verify staging records via API (no duplicate staging rows on rerun)
            recs = client.get(f"/api/v1/imports/{batch_id}/records", headers=h)
            assert recs.status_code == 200
            assert recs.json()["total"] == 4

            runs = client.get(f"/api/v1/imports/{batch_id}/etl-runs", headers=h)
            assert runs.status_code == 200
            assert runs.json()["total"] == 2

            # Verify 0 authoritative transactions created
            assert (
                session.query(Transaction).filter(Transaction.user_id == UUID(user_id)).count() == 0
            )
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer_tx.rollback()
        connection.close()
