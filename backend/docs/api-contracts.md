# Fiscally — API Contracts (`/api/v1`)

## Authentication & Conventions
- **Prefix**: `/api/v1`
- **Authentication**: All financial endpoints require `Authorization: Bearer <access_token>` issued by `POST /api/v1/auth/login`. User ownership is derived exclusively from `current_user.id`.
- **Pagination**: Standardised envelope `{ "items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0 }` (`page_size` default `20`, max `100`).
- **Monetary Precision**: All monetary values are serialized as fixed 2-decimal strings (`"165000.00"`) using `Decimal` and `ROUND_HALF_UP`.
- **Errors**: `{ "error": { "code": "...", "message": "...", "request_id": "...", "details": [...] } }`. Inaccessible cross-user resources return `404 Not Found`.

## Endpoint Inventory
- **Health**: `GET /health`, `GET /ready`
- **Auth**: `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/logout-all`, `GET /auth/me`, `POST /auth/change-password`
- **Users & Preferences**: `GET/PATCH /users/me`, `GET/PATCH /users/me/preferences`
- **Accounts & Balances**: `GET/POST /accounts`, `GET/PATCH/DELETE /accounts/{id}`, `GET/POST /accounts/{id}/balances`
- **Categories**: `GET/POST /categories`, `PATCH/DELETE /categories/{id}` (system categories immutable)
- **Transactions & Transfers**: `GET/POST /transactions`, `GET/PATCH/DELETE /transactions/{id}`, `POST /transactions/transfers`, `GET /transactions/summary`
- **Income Sources & Commitments**: `GET/POST /income-sources`, `GET/PATCH/DELETE /income-sources/{id}`, `GET/POST /commitments`, `GET/PATCH/DELETE /commitments/{id}`
- **Assets, Liabilities & Goals**: `GET/POST /assets`, `GET/PATCH/DELETE /assets/{id}`, `GET/POST /assets/{id}/valuations`, `GET/POST /liabilities`, `GET/PATCH/DELETE /liabilities/{id}`, `GET/POST /liabilities/{id}/balances`, `GET/POST /goals`, `GET/PATCH/DELETE /goals/{id}`, `GET/POST /goals/{id}/allocations`, `DELETE /goals/{id}/allocations/{allocation_id}`
- **Documents, Sources & Imports**: `GET/GET-by-id/PATCH/DELETE /documents`, `GET/POST/DELETE /documents/{id}/links`, `GET/POST/GET-by-id/PATCH/DELETE /data-sources`, `GET /imports`, `GET /imports/{id}`, `GET /imports/{id}/records`
- **Summaries**: `GET /overview/summary`, `GET /cashflow/summary`, `GET /financial-twin/state`, `GET /financial-twin/net-worth-history`
- **Read-Only Intelligence & GenAI**: `GET /forecasts`, `GET /forecasts/{id}`, `GET /tax/assessments`, `GET /tax/reserves`, `GET /scenarios`, `GET /scenarios/{id}`, `GET /actions`, `GET /actions/{id}`, `GET /reports`, `GET /content`

## Frontend `FinancialStore` Mapping
- Frontend integer minor units (paise) map 1:100 to backend `NUMERIC(19,2)` decimal strings (e.g. `16500000` paise ↔ `"165000.00"` INR).
- `FinancialDocument.linkedRecordType` + `linkedRecordId` map to `POST /documents/{id}/links` (`record_type`, `record_id`).

## Unsupported / Deferred Workflows
- Actual file binary upload/OCR/PySpark ingestion (Stage 3), ML/Tax/Optimisation engines (Stage 4), LLM integration, and React API integration.
