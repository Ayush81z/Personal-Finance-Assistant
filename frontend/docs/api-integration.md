# Fiscally — Frontend & Backend API Integration (Stage 2, Checkpoint E)

## 1. Environment Configuration
- `frontend/.env.example` defines `VITE_API_BASE_URL=http://localhost:8000/api/v1`.
- No PostgreSQL credentials, JWT signing secrets, or Supabase SDKs exist in the frontend.

## 2. Centralised API Client (`src/api/client.ts`)
- Reads `import.meta.env.VITE_API_BASE_URL` (fallback `http://localhost:8000/api/v1`).
- Injects `Authorization: Bearer <access_token>` from in-memory state only (never `localStorage`).
- Sends `credentials: 'include'` so the backend HttpOnly refresh cookie (`fiscally_refresh_token`) is included on `/auth/*` requests.
- Supports `AbortSignal` cancellation, request timeouts (default 15s), `Idempotency-Key` headers, and structured `ApiError` parsing (`src/api/errors.ts`).
- Coordinates concurrent `401` responses through `refreshAccessTokenSingleFlight()` and retries the failed request at most once. Non-idempotent mutations (`POST`, `PATCH`, `DELETE`) are not auto-retried on network failure.

## 3. Authentication Lifecycle (`src/context/AuthContext.tsx`)
- On page load, `AuthProvider` calls `POST /auth/refresh` (via HttpOnly cookie) and then `GET /auth/me` to restore the session.
- `ProtectedRoute` renders a minimal loading skeleton while `status === 'initializing'` and redirects unauthenticated users to `/login`.
- `LoginPage` (`/login`) and `RegisterPage` (`/register`) validate inputs (minimum 12-character password), display invalid-credential (`401`), duplicate-email (`409`), and rate-limit (`429`) errors.
- Logging out clears in-memory access tokens and triggers `FinancialStoreProvider` to clear all cached user state.

## 4. `FinancialStore` Migration (`src/context/FinancialStoreContext.tsx`)
- Authoritative financial records are loaded on demand per page from FastAPI/PostgreSQL rather than fetched all at startup or seeded from `src/mocks/financialProfile.ts`.
- `FinancialStore` clears all state whenever the authenticated user changes or logs out.
- Precision mapping (`src/api/mappers.ts`) converts backend `NUMERIC(19,2)` decimal strings to integer minor units (`paise`) and back using string arithmetic.

## 5. Endpoint-to-Page Mapping
- **Overview** (`/overview`): `GET /overview/summary`, `GET /cashflow/summary`, `GET /financial-twin/state`, `GET /transactions`.
- **Transactions** (`/transactions`): `GET/POST/PATCH/DELETE /transactions`, `POST /transactions/transfers`, `GET /categories`, `GET /accounts`.
- **Income & Expenses** (`/income-expenses`): `GET /cashflow/summary`, `GET/POST/PATCH/DELETE /income-sources`, `GET/POST/PATCH/DELETE /commitments`.
- **Financial Digital Twin** (`/financial-twin`): `GET /financial-twin/state`, `GET /financial-twin/net-worth-history`, `/accounts`, `/assets`, `/liabilities`, `/goals`.
- **Forecasts / Tax Centre / Scenario Lab / Action Centre / Reports / Content Studio**: Read-only `GET /forecasts`, `/tax/assessments`, `/tax/reserves`, `/scenarios`, `/actions`, `/reports`, `/content`. Generation/execution actions are disabled until Stages 4–5.
- **Documents & Data Sources**: `GET/PATCH/DELETE /documents`, `/documents/{id}/links`, `GET/POST/PATCH/DELETE /data-sources`, `GET /imports`, `GET /imports/{id}/records`. Binary upload/OCR is disabled until Stage 3.
- **Settings** (`/settings`): `GET/PATCH /users/me`, `GET/PATCH /users/me/preferences`, `POST /auth/change-password`, `POST /auth/logout`, `POST /auth/logout-all`.

## 6. Local Startup
1. Start backend from `backend/`: `.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`
2. Start frontend from `frontend/`: `npm run dev` (opens `http://localhost:5173`).
