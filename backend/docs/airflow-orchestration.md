# Fiscally — Apache Airflow & Spark History Server Orchestration

## 1. Architecture Overview

Fiscally uses **Apache Airflow 3.x** (`LocalExecutor`, Python 3.11, Java 21, PySpark 4.0.5, Tesseract OCR) in Docker Compose alongside a **Spark History Server** for end-to-end financial document ingestion:

1. **FastAPI Upload (`POST /api/v1/documents/upload`)**: Stores the raw document, creates an `ImportBatch`, and triggers `financial_document_ingestion` via the Airflow v2 REST API (`AirflowClient`) when `AIRFLOW_ENABLED=true`.
   - If Airflow is offline, the upload still succeeds (`dispatch_status="dispatch_failed"`).
   - Manual redispatch is available at `POST /api/v1/imports/{import_id}/dispatch`.
2. **Scheduled Recovery DAG (`financial_ingestion_recovery`)**: Runs every 5 minutes (`AIRFLOW_RECOVERY_SCHEDULE`) to pick up `pending_dispatch` and `dispatch_failed` batches using deterministic `dag_run_id = fiscally_batch_{batch_id}`.
3. **Ingestion DAG (`financial_document_ingestion`)**:
   - `validate_import_batch` -> `extract_document` -> `run_pyspark_etl` (`spark_etl_pool`, max 1 concurrent Spark job) -> `verify_staging_results` -> `finalize_import_status`.
4. **Inspection Artifacts** (under `backend/storage/etl-artifacts/<batch_uuid>/`):
   - `bronze_extracted.json`: Raw extracted records from Checkpoint B.
   - `silver_transformed.parquet`: Canonical PySpark DataFrame output.
   - `quarantined_records.json`: `rejected` and `review_required` rows.
   - `reconciliation_report.json`: Statement balance reconciliation and validation failures.
5. **Spark Event Logs** (under `backend/storage/spark-events/`): Persisted by `build_spark_session()` and served by the Spark History Server.

## 2. PowerShell & Docker Compose Commands

### Configure Airflow Environment
Copy `infra/airflow/.env.example` to `infra/airflow/.env` and set `DATABASE_URL` to your Supabase PostgreSQL connection string (matching `backend/.env`).

### Start Infrastructure
```powershell
docker compose -f infra/airflow/docker-compose.yml up -d --build
```

### Check Container Status & Logs
```powershell
docker compose -f infra/airflow/docker-compose.yml ps
docker compose -f infra/airflow/docker-compose.yml logs -f airflow-scheduler
docker compose -f infra/airflow/docker-compose.yml logs -f spark-history-server
```

### Stop Infrastructure
```powershell
docker compose -f infra/airflow/docker-compose.yml down
```

### Dashboards
- **Airflow UI**: http://localhost:8080 (default credentials: `airflow` / `airflow`)
- **Spark History Server**: http://localhost:18080

## 3. Inspecting Bronze / Silver / Quarantine Datasets with PySpark

Run inside the Airflow container (or local backend `.venv` for JSON/Parquet inspection):

```powershell
docker compose -f infra/airflow/docker-compose.yml exec airflow-scheduler python -c "
from pyspark.sql import SparkSession
spark = SparkSession.builder.master('local[1]').appName('InspectSilver').getOrCreate()
df = spark.read.parquet('/opt/fiscally/storage/etl-artifacts/<BATCH_UUID>/silver_transformed.parquet')
df.printSchema()
df.show(20, truncate=False)
df.explain()
spark.stop()
"
```

## 4. Triggering & Testing from PowerShell

```powershell
# Run Airflow orchestration tests
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_airflow_orchestration.py -v
```
