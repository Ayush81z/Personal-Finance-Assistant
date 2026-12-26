# Fiscally

**Financial Digital Twin and Proactive Financial Intelligence Platform**

Fiscally is a personal financial management and tax optimisation platform that continuously maintains a structured Financial Digital Twin, forecasts future financial conditions, applies deterministic Indian tax rules, optimises financial strategies under constraints, and tracks controlled financial actions through outcome verification.

## Authoritative Architecture

```text
Financial Data Sources
  → Data Ingestion Layer
  → Data Engineering Pipeline (PySpark + Airflow)
  → Financial Digital Twin (Supabase PostgreSQL)
  → Machine Learning Engine & Deterministic Tax Rule Engine
  → Financial Optimisation Engine (Google OR-Tools)
  → Action and Approval Engine
  → Outcome Verification
  → Continuous Financial State Updates
```

Generative AI operates as a supporting, cross-cutting layer grounded in validated financial data.

## Documentation

- [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) — Vision, problem statement, scope, and approved technology stack.
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Authoritative system workflow, layer responsibilities, and security boundaries.
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) — UI/UX philosophy, visual standards, and anti-patterns.
- [DEVELOPMENT_RULES.md](./DEVELOPMENT_RULES.md) — Incremental development workflow, integrity rules, and verification standards.
- [PROGRESS.md](./PROGRESS.md) — Stage-by-stage implementation tracker.

## Current Stage

Stage 3 Simplified — Lightweight document ingestion (`Upload → Extract → Validate → Preview → Confirm Import`) and independent PySpark Monthly Analytics ETL backed by Supabase PostgreSQL.

## Quick Start (PowerShell, No Docker Required)

### 1. Start Backend (FastAPI)
```powershell
cd backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- Swagger UI: `http://localhost:8000/docs`

### 2. Start Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
- App UI: `http://localhost:5173`

### 3. Run Independent PySpark Analytics ETL
```powershell
cd backend
.venv\Scripts\python.exe -m app.modules.etl.cli
```
Optional flag `--keep-ui-seconds 30` keeps the Spark Web UI (`http://localhost:4040`) active after completion for inspection.

### Optional Local OCR Setup
CSV and digital PDF ingestion work without OCR. To enable OCR for scanned images/PDFs on Windows, install Tesseract OCR and set `TESSERACT_CMD` in `backend/.env` (or leave `OCR_ENABLED=false`).

## Demonstration Guide
1. Start FastAPI (`8000`) and React (`5173`), then register or log in.
2. Create a savings account in **Financial Twin** with an opening balance.
3. Open **Upload Financial Document**, select the savings account, and upload a bank statement CSV/PDF.
4. Inspect the extracted preview table (valid, duplicate, and invalid rows with skip reasons) and click **Confirm Import**.
5. Verify updated balances and cashflow in **Overview**, **Transactions**, and **Financial Twin**.
6. Run `.venv\Scripts\python.exe -m app.modules.etl.cli` (or click **Refresh PySpark Analytics** in **Data Sources**) to view PySpark schemas, transformations, execution plans, and persisted `fiscally.monthly_analytics` rows.
