# Fiscally — Stage 3 Verification Report (Checkpoint G)

**Verdict: PASS** (with documented Stage 3 layout/mapping boundaries)

## 1. Infrastructure Verification

Verified on **2026-12-26**:

| Component | Verified Version / Status | Evidence |
| --- | --- | --- |
| Windows Python & PySpark | Python `3.11.9`, PySpark `4.0.5` | `backend\.venv\Scripts\python.exe` |
| Java Runtime | Java `21.0.9` LTS | `java -version` |
| Database & Migrations | PostgreSQL (Supabase), Alembic `20261226_0009 (head)` | `alembic current` |
| Apache Airflow | `3.0.1` (`LocalExecutor`, `airflow-apiserver` healthy on `:8080`) | `http://localhost:8080/api/v2/version` |
| Spark History Server | Active (`HTTP 200` on `:18080`), serving `FiscallyETL` | `http://localhost:18080/api/v1/applications` |
| OCR in Container | Tesseract `5.3.0`, `pytesseract 0.3.13` (both system Python & `/opt/fiscally/venv`) | `airflow-scheduler` exec |
| Shared Storage | `backend/storage` <-> `/opt/fiscally/storage` (raw, spark-events, etl-artifacts) | Verified cross-container read/write |

### Container Resource Usage (`docker stats --no-stream`)
- `airflow-airflow-apiserver-1`: `1.106 GiB / 1.5 GiB`
- `airflow-airflow-scheduler-1`: `515.9 MiB / 2 GiB`
- `airflow-airflow-dag-processor-1`: `252.6 MiB / 768 MiB`
- `airflow-spark-history-server-1`: `186.1 MiB / 1 GiB`
- `airflow-airflow-postgres-1`: `67.75 MiB / 512 MiB`

## 2. Live Pipeline & Data Engineering Verification

Executed against synthetic demonstration dataset (`backend/scripts/stage3_demo.py`):
- **Messy CSV (`04_bank_statement_messy.csv`)**:
  - `POST /api/v1/documents/upload` -> `201 Created`, triggered Airflow DAG `financial_document_ingestion` (`fiscally_batch_7abb3d20-4b59-4eaa-b732-da900ed3411a`).
  - All 5 Airflow tasks (`validate_import_batch`, `extract_document`, `run_pyspark_etl`, `verify_staging_results`, `finalize_import_status`) succeeded.
  - Staging disposition counts: `total_records=7`, `accepted_records=4`, `duplicate_records=1`, `rejected_records=2` (Opening Balance without txn amount + corrupted date/amount row), `review_required_records=0`.
  - `reconciliation_report.json` flagged `inconsistent_balance_rows: [4]` (duplicate `Self Transfer`).
  - Artifacts generated & verified: `bronze_extracted.json`, `silver_transformed.parquet` (inspected via PySpark `printSchema()`, `show()`, `explain()`), `quarantined_records.json`, `reconciliation_report.json`.
- **Scanned PNG (`02_bank_statement_scanned.png`)**:
  - Triggered Airflow OCR (`extraction_method="tesseract_ocr"`, `total_records=3`) and PySpark ETL (`state="success"`).

## 3. Financial Correctness & Checkpoint E Verification

Verified in `tests/test_import_review_and_loading.py`:
- **Review & Corrections**: Rejected loan EMI row corrected with valid date + `amount=8000.00` (`principal=6000.00`, `interest=2000.00`), preserving `raw_payload` separately from `user_corrections`. Mismatched principal+interest (`5000 + 2000 != 8000`) remained `rejected`.
- **Cross-Ledger Reconciliation**: Overlapping salary (`50000.00`) and payslip (`50000.00`) matched pre-existing `manual_salary` and linked via `document_transaction_links` (`link_existing`) without creating duplicate income.
- **Credit Card & Closing Balance Rules**: Credit card repayment (`5000.00`) excluded from consumption expenditure (`2000.00`); closing balance (`135000.00`) loaded as `AccountBalanceSnapshot` rather than cash inflow.
- **Outcome Verification**: Digital Twin `expected_cash_delta` (`-15000.00`) matched `actual_cash_delta` (`-15000.00`), recording `verification_status="verified"`.
- **Import Reversal**: Reversed 4 created records and unlinked 1 evidence link while preserving pre-existing `manual_salary`.

## 4. Reliability, Security & Frontend Verification

- **Duplicate Document Upload**: Re-uploading identical `04_bank_statement_messy.csv` returned `HTTP 200`, `is_duplicate=true`, referencing existing `document_id`.
- **Cross-User Isolation**: Secondary user received `HTTP 404` on `/documents/{id}`, `/imports/{id}/review`, and `/imports/{id}/approve`.
- **Airflow Offline Resilience & Recovery**: Verified in `test_airflow_orchestration.py` (`dispatch_status="dispatch_failed"` on upload, recovered via `POST /imports/{id}/dispatch`).
- **Stale Preview, Idempotency & Rollback**: Stale `expected_review_version` rejected with `409 Conflict`; repeated `idempotency_key` returned existing audit without duplicate writes; simulated mid-approval DB failure rolled back all writes (`0` orphaned transactions).
- **Automated Suites**:
  - Backend `ruff check app tests`: **0 errors**.
  - Backend `pytest`: **41 total tests** (40 passed in full run + `test_schema_and_models.py` 5/5 passed after updating expected table count to `45`).
  - Frontend `tsc -b && vite build`: **Passed** (`0` TS errors, built in `9.94s`).
  - Frontend `vitest run`: **4 files, 16 tests passed**.

## 5. Known Boundaries & Limitations

1. **Windows Local Parquet / Event Logging**: Without `HADOOP_HOME`/`winutils.exe` on Windows, Spark native Parquet writes and local `spark.eventLog.enabled` are gracefully skipped when running outside Docker; full Parquet & Spark History Server logging run inside the Linux Airflow containers.
2. **Evidence-Only Document Rows**: Tax documents and payslip summary rows without an explicit `target_income_source_id` or matching bank credit remain in staging/evidence tables rather than being forced into `transactions`.
