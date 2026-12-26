# Fiscally — PySpark ETL Pipeline (Stage 3, Checkpoint C)

## 1. Runtime & Environment
- **PySpark**: `4.0.5` installed in `backend/.venv` (Python `3.11.9`) with **JDK 21** (`JAVA_HOME=C:\Program Files\Java\jdk-21`).
- **Configuration** (`app/core/config.py`):
  - `SPARK_APP_NAME=FiscallyETL`
  - `SPARK_MASTER=local[2]`
  - `SPARK_DRIVER_MEMORY=1g`
  - `SPARK_SHUFFLE_PARTITIONS=4`
  - `ETL_RECONCILIATION_TOLERANCE=0.01`
- `build_spark_session()` sets `PYSPARK_PYTHON` and `PYSPARK_DRIVER_PYTHON` to `sys.executable` and is **never** called during FastAPI startup.

## 2. Pipeline Stages (`app/modules/etl/`)
1. **Explicit Schemas (`schemas.py`)**: `EXTRACTION_INPUT_SCHEMA`, `PRIOR_STAGED_SCHEMA`, and `EXISTING_TXN_SCHEMA` using `DecimalType(19, 2)` for all monetary values.
2. **Transforms (`transforms.py`)**: Spark SQL date normalisation, amount/direction mapping, whitespace/description cleaning, currency standardisation, and SHA-256 `record_fingerprint`.
3. **Validation (`validation.py`)**: Machine-readable blocking codes (`MISSING_OR_INVALID_DATE`, `MISSING_OR_INVALID_AMOUNT`, `AMBIGUOUS_DIRECTION`, `UNSUPPORTED_CURRENCY`) and review warnings (`MISSING_ACCOUNT_ASSOCIATION`, `DATE_OUTSIDE_STATEMENT_PERIOD`, `EXTRACTION_REVIEW_REQUIRED`).
4. **3-Level Deduplication (`deduplication.py`)**:
   - Prior staged `source_record_id`
   - Within-batch Spark `Window` on `record_fingerprint` (`duplicate` when reference matches; `review_required` when reference is absent so legitimate identical transactions are preserved for review)
   - Cross-import / existing `transactions` overlap join.
5. **Statement Reconciliation (`reconciliation.py`)**: Verifies `opening_balance + total_credits - total_debits == reported_closing_balance` within tolerance and checks running balance continuity via Spark `Window` (`lag`).
6. **Staging Persistence (`pipeline.py`)**: Idempotently replaces `fiscally.import_records` for the batch, updates `fiscally.import_batches` disposition counts, and appends a new `fiscally.etl_runs` history row (migration `20261225_0007`) without touching authoritative `transactions`.

## 3. Manual Execution (CLI & API)
- **CLI** (for manual runs & Checkpoint D Airflow orchestration):
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m app.modules.etl.cli --import-batch-id <IMPORT_BATCH_UUID>
  ```
- **API**:
  - `POST /api/v1/imports/{import_id}/run-etl`
  - `GET /api/v1/imports/{import_id}/etl-runs`
  - `GET /api/v1/imports/{import_id}/records`
