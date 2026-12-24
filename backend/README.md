# Fiscally Backend (Stage 2 — Checkpoint A Foundation)

## Architecture
Fiscally uses a **modular monolith** architecture built with FastAPI, Pydantic v2, synchronous SQLAlchemy 2.0, Psycopg 3, and Alembic. Supabase is used **exclusively as a hosted PostgreSQL database**—no Supabase Auth, Storage, Edge Functions, or Supabase SDKs are used.

## Technology Stack
- Python 3.11+
- FastAPI & Uvicorn
- Pydantic v2 & Pydantic Settings
- SQLAlchemy 2.0 & Psycopg 3 (`psycopg[binary]`)
- Alembic
- Pytest & HTTPX
- Ruff

## Directory Structure
```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app factory, lifespan, CORS, request-ID middleware
│   ├── api/v1/
│   │   ├── router.py        # Central /api/v1 router
│   │   └── health.py        # /health (liveness) & /ready (PostgreSQL SELECT 1)
│   ├── core/
│   │   ├── config.py        # Pydantic Settings environment configuration
│   │   ├── logging.py       # Centralised structured logging with request_id
│   │   └── exceptions.py    # Global error handlers & consistent JSON error schema
│   ├── db/
│   │   ├── base.py          # SQLAlchemy DeclarativeBase & naming convention
│   │   └── session.py       # Engine pooling, SSL, request-scoped Session & rollback
│   └── modules/             # Future financial domain modules (Checkpoint B+)
├── tests/                   # Automated Pytest + HTTPX tests
├── alembic/                 # Alembic migration environment (reads Settings.database_url)
├── alembic.ini
├── requirements.txt
├── pyproject.toml
├── .env.example
└── .gitignore
```

## Financial Engineering Conventions
- **Monetary precision**: Always use Python `Decimal` in domain logic and PostgreSQL `NUMERIC` in database columns; never use binary `float` for authoritative monetary math.
- **Identifiers & timestamps**: Use UUIDs for primary keys and timezone-aware timestamps (`TIMESTAMPTZ`).
- **Provenance & isolation**: Distinguish `observed`, `imported`, `user_declared`, `calculated`, `predicted`, and `simulated` records, and enforce per-user ownership isolation.
- **Transactions & idempotency**: Keep explicit DB transaction boundaries (commit/rollback) and idempotent ingestion keys to prevent duplicate financial records.

## Setup (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Environment Variables & Supabase PostgreSQL
Edit `backend/.env` and set `DATABASE_URL` using SQLAlchemy + Psycopg 3 format:
- **Direct connection**:
  `postgresql+psycopg://postgres:<PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres?sslmode=require`
- **Session pooler**:
  `postgresql+psycopg://postgres.<PROJECT_REF>:<PASSWORD>@aws-0-<REGION>.pooler.supabase.com:5432/postgres?sslmode=require`

The backend starts cleanly even if `DATABASE_URL` is empty; `/api/v1/ready` will explicitly report HTTP `503`.

## Running the Server
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```
- **Swagger UI**: `http://localhost:8000/docs`
- **OpenAPI JSON**: `http://localhost:8000/openapi.json`

## Endpoints (Checkpoint A)
- `GET /api/v1/health` — Liveness check (`200 OK` even when PostgreSQL is unavailable).
- `GET /api/v1/ready` — Readiness check executing `SELECT 1` against PostgreSQL (`200 OK` when connected, `503 Service Unavailable` when unconfigured or unreachable).

## Testing & Linting
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
ruff check .
```

## Alembic Migrations
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Known Limitations (Checkpoint A)
- No authentication, financial schema, financial CRUD endpoints, ML/tax/optimisation engines, or frontend API integration are implemented yet.
- Automated readiness tests verify mocked/unavailable database states without requiring a live Supabase instance.
