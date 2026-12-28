# Fiscally - Azure Deployment, Cloud Architecture and CI/CD Guide

## 1. Target Architecture

| Component | Azure service | Notes |
| --- | --- | --- |
| React + Vite frontend | Azure Static Web Apps (Free SKU) | Static assets from `frontend/dist`; SPA fallback via `frontend/public/staticwebapp.config.json`. |
| FastAPI backend | Azure App Service (Linux, Python 3.11) **or** Azure Container Apps | Single modular monolith. Existing App Service deployment is unchanged; Docker/Container Apps is an optional alternative. |
| Container registry | Azure Container Registry (Basic) | Stores the backend Docker image for Container Apps. |
| Primary database | Azure Database for PostgreSQL Flexible Server | `AZURE_DATABASE_URL`; reads and writes go here first. |
| Fallback/mirror database | Supabase PostgreSQL | `SUPABASE_DATABASE_URL`; reads fall back here when Azure is unreachable and primary commits are mirrored here. |
| Uploaded files | Azure Blob Storage (private container) | `STORAGE_PROVIDER=azure_blob`; backend-only `AZURE_STORAGE_CONNECTION_STRING` or account URL/key. |
| Background document processing | Azure Functions (BlobTrigger) | Triggered when an upload blob is created under `raw/{user_id}/{document_id}/original.{ext}`. |
| Logs/monitoring | Azure Monitor Logs + Application Insights | Stdout structured logs remain; `APPLICATIONINSIGHTS_CONNECTION_STRING` enables OpenTelemetry export. |
| Secrets | Azure Key Vault + encrypted App Service/Container App settings | Provisioning helper stores secrets in Key Vault without printing them and injects backend-only settings. |
| Cost monitoring | Microsoft Cost Management budget + alerts | `backend/scripts/azure_cost_budget.json` deployed by the provisioning helper. |
| AI provider | Groq API | Called only from backend code; `GROQ_API_KEY` never reaches the browser. |

Request/data path:

```text
Browser (HTTPS) -> Azure Static Web Apps (React)
                -> Azure App Service or Container Apps (FastAPI /api/v1)
                     -> Azure PostgreSQL (primary, TLS)
                          \-> Supabase PostgreSQL (mirror + read fallback, TLS)
                     -> Azure Blob Storage (uploaded documents, private)
                          \-> Azure Function BlobTrigger -> ExtractionService
                     -> Azure Monitor / Application Insights
                     -> Groq API (backend-only)
```

**Identity/permissions (Entra ID, RBAC, managed identities, role assignments) are intentionally excluded from this implementation.**

## 2. Files Added for Cloud Deployment

- `backend/Dockerfile`, `backend/.dockerignore`, `docker-compose.yml` - Python 3.11 backend container and local compose runner.
- `backend/scripts/azure_start.sh` - App Service/Container startup: runs Alembic migrations against **all configured PostgreSQL URLs** (`AZURE_DATABASE_URL` then `SUPABASE_DATABASE_URL`), then starts Uvicorn with proxy headers.
- `backend/scripts/azure_setup.sh` - guarded provisioning helper (requires `CONFIRM_PROVISION=yes`): App Service, Static Web App, Storage account + private Blob container, Log Analytics + Application Insights, Key Vault with secrets, and a monthly Cost Management budget.
- `backend/scripts/azure_container_setup.sh` - guarded optional Docker deployment helper: ACR image build, Log Analytics + Application Insights, Key Vault secret storage, Container Apps environment/app, and Cost Management budget.
- `backend/scripts/azure_cost_budget.json` - Cost Management monthly budget ARM template (80% actual + 100% forecasted alerts).
- `backend/scripts/package_azure_function.sh` - builds a deployable Azure Functions package for the blob trigger.
- `backend/azure_functions/function_app.py`, `host.json`, `requirements.txt` - Azure Function BlobTrigger that calls the shared `ExtractionService` worker.
- `backend/app/infrastructure/storage.py` - `AzureBlobStorageProvider` behind the existing `StorageProvider` interface.
- `backend/app/infrastructure/monitoring.py` - optional Application Insights/OpenTelemetry setup.
- `backend/app/db/dual_write.py`, `backend/app/db/session.py` - Azure-primary/Supabase-fallback database manager with write capture/replay.
- `backend/.env.production.example` - production backend application-setting template.
- `frontend/.env.production.example` - public frontend build-time variable (`VITE_API_BASE_URL` only).
- `frontend/public/staticwebapp.config.json` - SPA navigation fallback and security headers.
- `.github/workflows/ci-cd.yml` - CI for backend/frontend, gated App Service + Static Web Apps deployment, and optional gated container deployment.

## 3. Dual PostgreSQL: Azure Primary + Supabase Fallback

Configuration:

```dotenv
AZURE_DATABASE_URL=postgresql+psycopg://<azure-user>:<password>@<server>.postgres.database.azure.com:5432/fiscally?sslmode=require
SUPABASE_DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
DB_CONNECT_TIMEOUT_SECONDS=5
DB_PRIMARY_FAILURE_COOLDOWN_SECONDS=30
```

Behavior:

- **Reads:** try Azure first with the configured short connect timeout. If Azure cannot be reached (connection/timeout failure), the request uses Supabase and a circuit-breaker cooldown avoids repeatedly waiting on Azure for every request.
- **Writes (normal):** commit to Azure first, then replay the captured ORM/bulk writes in one transaction on Supabase. Inserts/updates are replayed idempotently with `Session.merge`; deletes and bulk UPDATE/DELETE statements are replayed directly.
- **Writes while Azure is down:** the request commits to Supabase; the write batch is queued in-process and replayed on Azure when it becomes reachable again.
- **Mirror failure:** pending batches are queued in-process and retried on later requests. Errors are logged without exposing connection strings.
- **Migrations:** `alembic upgrade head` in `azure_start.sh` runs against both URLs, so both databases receive the same schema.
- **Legacy mode:** if `AZURE_DATABASE_URL` is empty, existing `DATABASE_URL` behavior is preserved for local development and tests. If `AZURE_DATABASE_URL` is set, legacy `DATABASE_URL` is used as fallback only when `SUPABASE_DATABASE_URL` is absent.

Limitations:

- PostgreSQL cannot provide atomic two-phase transactions across two independent servers. Mirroring happens immediately after the primary commit; a Supabase outage leaves primary data correct and queues replay in process memory.
- In-process pending retries are lost on process restart; use database backups/reconciliation before production scale-out. For the intended 4-5 sample-user demo this is sufficient.
- Both PostgreSQL servers need the same `fiscally` schema (Alembic handles this) and TLS connections. Keep them in nearby regions to keep dual-write latency low.
- Supabase fallback reads may briefly lag behind Azure if mirroring fails or is delayed.

## 4. Azure Blob Storage for Uploaded Files

Set:

```dotenv
STORAGE_PROVIDER=azure_blob
AZURE_STORAGE_CONNECTION_STRING=<storage-connection-string>
# or AZURE_STORAGE_ACCOUNT_URL=https://<account>.blob.core.windows.net
#    AZURE_STORAGE_ACCOUNT_KEY=<account-key>
AZURE_STORAGE_CONTAINER=fiscally-documents
AZURE_STORAGE_PREFIX=
```

The provider implements the existing storage interface (`store_file`, `store_from_path`, `open_stream`, `exists`, `delete`, `find_orphaned_keys`) with the same key safety validation, streaming SHA-256 checksums, upload limits, and error mapping as local storage. Existing `STORAGE_PROVIDER=local` remains supported for local development.

Uploaded files are stored under `raw/{user_id}/{document_id}/original.{ext}` inside a private container. The provisioning helper creates the StorageV2 account with public blob access disabled, TLS 1.2 minimum, and a private container; the connection string is stored in Key Vault and backend settings only.

## 5. Docker / Container Apps Deployment

Build and run locally:

```bash
docker build -t fiscally-backend ./backend
docker run --env-file backend/.env -p 8000:8000 fiscally-backend
# or from repository root:
docker compose up --build
```

The image is Python 3.11 with Java (PySpark) and Tesseract (optional OCR), runs as a non-root user, exposes port `8000`, and starts via `scripts/azure_start.sh`.

Optional Azure Container Apps provisioning:

```bash
export CONFIRM_PROVISION=yes
export RESOURCE_GROUP=fiscally-rg LOCATION=centralindia
export CONTAINER_APP_NAME=fiscally-api-container ACR_NAME=fiscallyacr<unique>
export AZURE_DATABASE_URL='postgresql+psycopg://...'
export SUPABASE_DATABASE_URL='postgresql+psycopg://...'
export JWT_SECRET_KEY='<at-least-32-random-chars>'
export AZURE_STORAGE_CONNECTION_STRING='<storage-connection-string>'
export GROQ_API_KEY='<groq-key>'
export CORS_ORIGINS='["https://<static-app>.azurestaticapps.net"]'
bash backend/scripts/azure_container_setup.sh
```

The existing App Service provisioning still works for non-container deployments:

```bash
export CONFIRM_PROVISION=yes
export RESOURCE_GROUP=fiscally-rg LOCATION=centralindia
export APP_NAME=fiscally-api-<unique>
export AZURE_DATABASE_URL='postgresql+psycopg://...'
export SUPABASE_DATABASE_URL='postgresql+psycopg://...'
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export GROQ_API_KEY='<groq-api-key>'
bash backend/scripts/azure_setup.sh
```

Both scripts require `CONFIRM_PROVISION=yes`; nothing paid is created automatically.

## 6. Azure Functions Blob Trigger (Document Processing)

The function app responds to new blobs matching:

```text
<container>/[prefix/]raw/{name}
```

and processes only blob names in the layout:

```text
[prefix/]raw/{user_id}/{document_id}/original.{ext}
```

Other blobs (temporary files, exports, prefixes outside the layout) are ignored safely. It reuses `ExtractionService` through `app.modules.extraction.worker.process_uploaded_document` and uses the same database manager dual-write/mirroring path as the API. Required Function App settings:

- `AZURE_STORAGE_CONNECTION_STRING` (used as the BlobTrigger connection)
- `AZURE_STORAGE_CONTAINER` (must match backend)
- `AZURE_STORAGE_PREFIX` (optional)
- `AZURE_DATABASE_URL`, `SUPABASE_DATABASE_URL`
- `APP_ENV=production`, `LOG_LEVEL=INFO`, `DB_SSL_MODE=require`

Package and publish:

```bash
bash backend/scripts/package_azure_function.sh
cd dist/azure-function
func azure functionapp publish <function-app-name> --python
```

The synchronous API endpoint `POST /api/v1/documents/{document_id}/extract` remains available unchanged for local storage and manual retries.

## 7. Azure Monitor Logs / Application Insights

Backend logs continue to print structured lines with request IDs to stdout. Set:

```dotenv
APPLICATIONINSIGHTS_CONNECTION_STRING=<application-insights-connection-string>
```

When set, `configure_monitoring` initialises `azure-monitor-opentelemetry` to export request traces, exceptions, and logs to Application Insights / Azure Monitor Logs. When unset (local development/tests), no Azure telemetry is sent. The connection string is backend-only and never logged. The provisioning helpers also enable App Service application logging and create a Log Analytics workspace + Application Insights component.

## 8. Secrets Management (Key Vault)

Both `backend/scripts/azure_setup.sh` (App Service path) and `backend/scripts/azure_container_setup.sh` (Container Apps path) create an Azure Key Vault (name via `AZURE_KEY_VAULT_NAME`, default derived from the app name) and store canonical copies of:

- `azure-database-url`, `supabase-database-url`
- `jwt-secret-key`, `azure-storage-connection-string`
- `applicationinsights-connection-string` (stored by both helpers)
- `groq-api-key` (when provided)

Secrets are written with `az keyvault secret set` and never printed or committed. The App Service/Container App receives backend-only settings (encrypted at rest). `GROQ_API_KEY`, `JWT_SECRET_KEY`, storage keys, and database URLs must never be added to frontend/Vite variables. `backend/.env.production.example` documents all backend settings.

## 9. Cost Monitoring (Microsoft Cost Management)

Both `azure_setup.sh` and `azure_container_setup.sh` deploy `backend/scripts/azure_cost_budget.json` as a monthly Cost Management budget for the resource group:

- 80% actual spend alert
- 100% forecasted spend alert
- Optional alert email via `AZURE_BUDGET_ALERT_EMAIL`
- Monthly amount via `AZURE_MONTHLY_BUDGET` (default `50` USD-equivalent in billing currency)

Budgets are free to configure; they do not cap spending automatically. Review Azure Cost Management regularly and stop/delete resources when not needed.

## 10. GitHub Actions CI/CD

Workflow: `.github/workflows/ci-cd.yml`.

Pull requests and pushes to `main` run backend tests (Python 3.11, compile + pytest) and frontend tests/build (Node 20). Deployment jobs require a push to `main` **and** repository variable `DEPLOY_ENABLED == 'true'`:

- `deploy-backend`: deploys `./backend` to App Service with `azure/webapps-deploy@v3` using `AZURE_WEBAPP_PUBLISH_PROFILE`, then polls `/api/v1/health` and `/api/v1/ready`.
- `deploy-frontend`: builds with `VITE_API_BASE_URL` and uploads `frontend/dist` with `Azure/static-web-apps-deploy@v1` using `AZURE_STATIC_WEB_APPS_API_TOKEN`.
- `deploy-container` (optional, additionally requires `CONTAINER_DEPLOY_ENABLED == 'true'`): builds/pushes `backend/Dockerfile` to ACR with `docker/build-push-action@v6` and deploys with `azure/container-apps-deploy@v1` using registry credentials/variables described below.

Required GitHub configuration for App Service/frontend:

Secrets:
- `AZURE_WEBAPP_PUBLISH_PROFILE` - publish profile XML for the App Service.
- `AZURE_STATIC_WEB_APPS_API_TOKEN` - deployment token for the Static Web App.

Variables:
- `DEPLOY_ENABLED` - `true` to enable deployment.
- `AZURE_WEBAPP_NAME`, `AZURE_BACKEND_URL`, `VITE_API_BASE_URL`.

Optional container deployment configuration:
- Secrets: `AZURE_CREDENTIALS` (service principal JSON for deployment authentication), `AZURE_CONTAINER_REGISTRY_USERNAME`, `AZURE_CONTAINER_REGISTRY_PASSWORD`.
- Variables: `CONTAINER_DEPLOY_ENABLED=true`, `AZURE_CONTAINER_REGISTRY_LOGIN_SERVER`, `AZURE_RESOURCE_GROUP`, `AZURE_CONTAINER_APP_NAME`.

The container job is optional and independent of the App Service/frontend jobs. `AZURE_CREDENTIALS` is a deployment credential only; no Entra/RBAC/managed-identity resources are created by this repository's provisioning scripts.

CI never consumes or embeds the Groq key; compiler/test jobs set `GROQ_API_KEY=""`.

## 11. Production Environment Variables

See `backend/.env.production.example`. Key settings:

- `APP_ENV=production`, `LOG_LEVEL=INFO`, `DEBUG=false`
- `AZURE_DATABASE_URL`, `SUPABASE_DATABASE_URL`, `DB_SSL_MODE=require`, `DB_CONNECT_TIMEOUT_SECONDS=5`, `DB_PRIMARY_FAILURE_COOLDOWN_SECONDS=30`
- `CORS_ORIGINS` exact frontend origin(s), never `*`
- `JWT_SECRET_KEY` (at least 32 random characters), `AUTH_COOKIE_SECURE=true`
- `STORAGE_PROVIDER=azure_blob`, `AZURE_STORAGE_CONNECTION_STRING` (or account URL/key), `AZURE_STORAGE_CONTAINER`
- `APPLICATIONINSIGHTS_CONNECTION_STRING` (optional)
- `GROQ_API_KEY` backend-only, `GROQ_MODEL_PREFERENCES`, `GROQ_TIMEOUT_SECONDS=30`, `GROQ_MAX_TOOL_ROUNDS=4`, `GROQ_ALLOW_PREVIEW_MODELS=false`
- `OCR_ENABLED=false` unless Tesseract is available in the runtime (the Docker image includes it)

Production safety validation rejects missing/short `JWT_SECRET_KEY`, `AUTH_COOKIE_SECURE=false`, and wildcard CORS.

## 12. Verification Checklist

1. `GET /api/v1/health` returns 200; `GET /api/v1/ready` returns 200 when Azure PostgreSQL or Supabase fallback is reachable.
2. Confirm a write through the API appears in both Azure PostgreSQL and Supabase; simulate Azure outage and confirm reads/writes continue on Supabase.
3. Upload a CSV/PDF document and confirm the object appears in the private Azure Blob container; confirm download/extraction work and the blob trigger processes new uploads.
4. Confirm uploaded files/reports/keys do not expose secrets in browser JS or responses.
5. Check Application Insights/Log Analytics for request traces and logs when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set.
6. Check Cost Management budget and alerts after deployment.
7. Run backend `python -m compileall -q app && python -m pytest -q` and frontend `npm test`, `npm run typecheck`, `npm run build`.

## 13. Known Limitations

- Live provisioning/deployment was not executed here because Azure credentials and paid-resource approval were unavailable. Artifacts/scripts/workflows are checked in and statically tested.
- The provisioning helpers accept an existing `AZURE_DATABASE_URL` for Azure Database for PostgreSQL Flexible Server rather than creating the server/database, because PostgreSQL server creation, admin credentials, firewall/networking, and the initial database schema are environment-specific. Create the Azure PostgreSQL flexible server and database first, then pass its SQLAlchemy URL.
- Identity/permissions (Entra ID, RBAC, managed identities, role assignments) were intentionally not implemented. Key Vault stores secrets and App Service/Container Apps receive encrypted backend settings; hardening Key Vault with managed-identity references is out of scope.
- In-process mirror retry queue is not durable across restarts; see section 3.
- OCR requires Tesseract (included in the Docker image; App Service needs it installed or `OCR_ENABLED=false`). PySpark analytics needs Java 17 (included in Docker image).
- Alembic migrations run on App Service start; avoid concurrent multi-instance migration races or move migrations to a gated release step.
