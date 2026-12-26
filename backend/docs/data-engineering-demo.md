# Fiscally — Stage 3 Data Engineering Demonstration Guide

## 1. Service Startup & Health Check (PowerShell)

### Start Airflow & Spark History Server
```powershell
docker compose -f infra/airflow/docker-compose.yml up -d --build
docker compose -f infra/airflow/docker-compose.yml ps
```

### Start FastAPI Backend & React Frontend
```powershell
# Terminal 1 (Backend)
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Terminal 2 (Frontend)
cd frontend
npm run dev
```

### Verify Infrastructure Health
```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/health
Invoke-RestMethod -Uri http://localhost:8080/api/v2/version
(Invoke-WebRequest -Uri http://localhost:18080 -UseBasicParsing).StatusCode
```

- **Frontend App**: http://localhost:5173
- **FastAPI Swagger**: http://localhost:8000/docs
- **Airflow UI**: http://localhost:8080 (`airflow` / `airflow`)
- **Spark History Server**: http://localhost:18080

---

## 2. Synthetic Dataset Preparation & Reset

Generate all 8 synthetic files (digital PDF, scanned PNG/PDF, messy CSV, overlapping CSV, investment XLSX, payslip PDF, loan XLSX) and seed the isolated demo user (`demo-stage3@example.com` / `stage3-demo-passphrase-2026`):

```powershell
cd backend
.venv\Scripts\python.exe scripts\stage3_demo.py --prepare --seed-user
```

Reset **only** the synthetic demonstration user and artifacts without affecting any other data:

```powershell
cd backend
.venv\Scripts\python.exe scripts\stage3_demo.py --reset
```

---

## 3. CLI Pipeline Trigger & Spark Inspection

### Inspect Airflow DAGs & Runs
```powershell
docker compose -f infra/airflow/docker-compose.yml exec -T airflow-apiserver airflow dags list
docker compose -f infra/airflow/docker-compose.yml exec -T airflow-apiserver airflow dags list-runs -d financial_document_ingestion
```

### Trigger PySpark ETL Directly for an Import Batch
```powershell
docker compose -f infra/airflow/docker-compose.yml exec -T airflow-scheduler `
  /opt/fiscally/venv/bin/python -m app.modules.etl.cli --import-batch-id <BATCH_UUID>
```

### Inspect Bronze JSON, Silver Parquet (`printSchema`, `show`, `explain`), Quarantine & Reconciliation
```powershell
docker compose -f infra/airflow/docker-compose.yml exec -T airflow-scheduler `
  /opt/fiscally/venv/bin/python /opt/fiscally/backend/scripts/stage3_demo.py --inspect-batch <BATCH_UUID>
```

### Verify PostgreSQL Staging & Authoritative Tables
```powershell
cd backend
.venv\Scripts\python.exe -c "
from sqlalchemy import text
from app.db.session import get_database_manager
with get_database_manager().session_factory() as db:
    for tbl in ('import_batches', 'import_records', 'etl_runs', 'transactions', 'import_approval_audits'):
        cnt = db.execute(text(f'SELECT count(*) FROM fiscally.{tbl}')).scalar()
        print(tbl, cnt)
"
```

---

## 4. 5–7 Minute Presentation Sequence

1. **Architecture & Infrastructure (1 min)**: Show `docker compose ps`, Airflow UI (`:8080`), and Spark History Server (`:18080`).
2. **Upload & Event-Driven Dispatch (1 min)**: Upload `04_bank_statement_messy.csv` in Fiscally (`/documents` or Overview drawer) and show `ProcessingLifecycleTimeline` advancing through `Queued -> Extracting -> Transforming -> Ready for review`.
3. **Airflow & PySpark Execution (1.5 min)**: Open Airflow `financial_document_ingestion` Graph view + task logs, then show Spark History Server `FiscallyETL` stages and run `--inspect-batch <BATCH_UUID>` to display Silver Parquet `printSchema()`, `show()`, and `explain()`.
4. **Import Review, Correction & Reconciliation (1.5 min)**: Open `/imports/<BATCH_UUID>/review`, show rejected rows in `quarantined_records`, correct a row or link a duplicate, and run `Preview & Approve`.
5. **Digital Twin Verification & Safe Reversal (1 min)**: Show post-import Digital Twin net worth update, `import_approval_audits` verification report, and demonstrate safe reversal.
