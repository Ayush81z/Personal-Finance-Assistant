# Fiscally — Stage 2 Verification Report (Checkpoint F)

## 1. Stage 2 Architecture Summary
- **Backend**: FastAPI modular monolith (`backend/app/modules/{auth,users,finance,twin,documents,intelligence,genai}`) using SQLAlchemy 2.0, Psycopg 3, Pydantic v2, PyJWT, and Argon2id (`pwdlib`).
- **Database**: Hosted Supabase PostgreSQL (`fiscally` schema, 40 entity tables + `alembic_version`, Alembic head `20261224_0003`). Supabase is used strictly as PostgreSQL; no Supabase Auth, Storage, Edge Functions, or SDKs are used.
- **Frontend**: React + TypeScript + Vite (`frontend/`) communicating with `/api/v1` via a centralised `fetch` client (`src/api/client.ts`), in-memory access tokens, HttpOnly refresh cookie (`fiscally_refresh_token`), and `FinancialStoreContext`.

## 2. Checkpoint E Git Diff Audit
- `git diff --stat` showed `68 files changed, 2 insertions(+), 18636 deletions(-)` at the repository root because the existing Stage 1 frontend files were relocated into `frontend/` (which appears as untracked `?? frontend/` alongside deleted root paths).
- Functional changes in Checkpoint E consisted of adding `frontend/src/api/` (client, errors, types, mappers, 15 domain APIs), `AuthContext`, `ProtectedRoute`, `LoginPage`, `RegisterPage`, refactoring `FinancialStoreContext`, updating the 14 pages and 4 active drawers for async PostgreSQL persistence, and adding `"Idempotency-Key"` to CORS `allow_headers` in `backend/app/main.py`.

## 3. Infrastructure Verification
- `alembic current` == `alembic heads` == `20261224_0003 (head)`.
- Database connectivity check: `(True, 'connected')`.
- `fiscally` schema table count: `41` (`alembic_version` + 40 tables).
- Supabase Data API role privileges (`anon`, `authenticated`) on `fiscally` schema: `[]` (inaccessible).
- CORS configured for `http://localhost:5173` with `allow_credentials=True` and `Idempotency-Key` allowed.

## 4. Authentication & Security Verification
- Verified registration, Argon2id password hashing (including long passphrases), login, `/auth/me`, refresh token rotation, reuse detection, `logout`, `logout-all`, and `change-password` session revocation.
- Access tokens are kept strictly in memory (`frontend/src/api/client.ts`); refresh tokens use HttpOnly `samesite="lax"` cookies; raw refresh tokens are never stored in PostgreSQL.
- Cross-user isolation verified: User 2 attempting `GET /api/v1/accounts/{acc1_id}` receives `404 Not Found`.

## 5. Deterministic Financial Consistency Results (INR)
Executed in `backend/tests/test_checkpoint_f_verification.py` against live PostgreSQL inside a rolled-back transaction:
- Opening: Cash `150000.00`, Investment `200000.00`, Total Assets `350000.00`, Total Liabilities `80000.00`, Net Worth `270000.00`.
- Final after salary (`50,000`), consumption (`20,000`), transfer (`10,000` A→B), loan repayment (`8,000` = `6,000` principal + `2,000` interest), investment (`5,000`), valuation (`205,000`), liability balance (`74,000`), and goal allocation (`15,000`):
  - Account A: `107000.00` | Account B: `60000.00`
  - Total Assets: `372000.00` | Total Liabilities: `74000.00` | Net Worth: `298000.00`
  - Reserved Cash: `15000.00` | Available Cash: `152000.00`
  - Received Income: `50000.00` | Consumption Expenditure: `20000.00` | Interest Expenditure: `2000.00`
  - Savings: `28000.00` | Savings Rate: `56.00%` | Net Cash Movement: `17000.00`

## 6. Deferred Functionality & Remaining Limitations
- **Deferred (Stages 3–5)**: Document binary upload/OCR, PySpark/Airflow ETL, ML forecasting/classification/clustering, deterministic Indian tax engine, OR-Tools optimisation, action execution/verification, and live LLM integration.
- **Limitations**:
  - `frontend/package.json` has no `lint` script configured (`tsc -b --noEmit` is used).
  - Live interactive browser click-through of Workflows A–G was not executed in a browser session; backend API + PostgreSQL integration and mocked frontend API client tests were executed instead.
  - Dedicated rate-limiting middleware on `/auth/login` is not yet implemented (P2/P3 hardening item).
