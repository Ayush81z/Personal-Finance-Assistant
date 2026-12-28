# Fiscally - Azure Deployment and CI/CD Guide

## 1. Target Architecture (Simple by Design)

| Component | Azure service | Notes |
| --- | --- | --- |
| React + Vite frontend | Azure Static Web Apps (Free SKU) | Static assets from `frontend/dist`; SPA fallback via `frontend/public/staticwebapp.config.json`. |
| FastAPI backend | Azure App Service (Linux, Python 3.11) | Single modular monolith. No Kubernetes, no extra microservices. |
| Database | Existing Supabase PostgreSQL | Accessed only by the backend through SQLAlchemy + Psycopg 3 with TLS. |
| AI provider | Groq API | Called only from backend code; `GROQ_API_KEY` never reaches the browser. |

Request path:

```text
Browser (HTTPS) -> Azure Static Web Apps (React)
                -> Azure App Service (FastAPI /api/v1, HTTPS only)
                     -> Supabase PostgreSQL (TLS)
                     -> Groq API (backend-only Authorization header)
```

## 2. Files Added for Deployment

- `backend/scripts/azure_start.sh` - App Service startup command: runs `alembic upgrade head`, then starts Uvicorn with proxy headers.
- `backend/scripts/azure_setup.sh` - optional provisioning helper. **Creates paid resources; refuses to run unless `CONFIRM_PROVISION=yes` is set after explicit approval.**
- `backend/.env.production.example` - production backend application-setting template.
- `frontend/.env.production.example` - public frontend build-time variable (`VITE_API_BASE_URL` only).
- `frontend/public/staticwebapp.config.json` - SPA navigation fallback and security headers.
- `.github/workflows/ci-cd.yml` - CI for backend and frontend, plus gated deployment to Azure App Service and Static Web Apps.

## 3. Approval and Provisioning

Per `DEVELOPMENT_RULES.md`, paid Azure resources are **not** provisioned automatically. The setup script is opt-in and guarded. Before running it:

1. Obtain explicit approval for the Azure subscription, region, and App Service SKU (default `B1`).
2. Install Azure CLI and run `az login`.
3. Create/provide an existing Supabase PostgreSQL database and connection string.
4. Run from the repository root with required environment variables:

```bash
export CONFIRM_PROVISION=yes
export RESOURCE_GROUP=fiscally-rg
export LOCATION=centralindia
export APP_NAME=fiscally-api-<unique>
export STATIC_APP_NAME=fiscally-web-<unique>
export DATABASE_URL='postgresql+psycopg://...'
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export GROQ_API_KEY='<groq-api-key>'
export CORS_ORIGINS='["https://<static-app-name>.azurestaticapps.net"]'
bash backend/scripts/azure_setup.sh
```

The script configures HTTPS-only, TLS 1.2 minimum, FTPS disabled, App Service logging, and injects secrets as encrypted App Service application settings. It does not print secret values.

## 4. Production Environment Variables

Set these in **App Service > Configuration > Application settings** (or Key Vault references). See `backend/.env.production.example`.

Required:

- `APP_ENV=production`, `LOG_LEVEL=INFO`, `DEBUG=false`
- `DATABASE_URL=postgresql+psycopg://...?...sslmode=require`, `DB_SSL_MODE=require`
- `CORS_ORIGINS=["https://<static-app>.azurestaticapps.net"]` (exact origins, never `*`)
- `JWT_SECRET_KEY` (at least 32 random characters)
- `AUTH_COOKIE_SECURE=true`

AI assistant (backend only):

- `GROQ_API_KEY` - backend App Service setting only. **Never add to React/Vite variables.**
- `GROQ_MODEL_PREFERENCES=["openai/gpt-oss-120b","openai/gpt-oss-20b","qwen/qwen3.8-27b","llama-3.3-70b-versatile","llama-3.1-8b-instant"]` (configurable; live Groq `/models` discovery validates and falls back automatically)
- `GROQ_TIMEOUT_SECONDS=30`, `GROQ_MAX_TOOL_ROUNDS=4`, `GROQ_ALLOW_PREVIEW_MODELS=false`

Documents and extraction:

- `STORAGE_PROVIDER=local`, `LOCAL_STORAGE_ROOT=/home/site/storage` (App Service `/home` persists across restarts for one instance)
- `OCR_ENABLED=false` unless Tesseract is installed in the runtime
- `ALLOWED_UPLOAD_EXTENSIONS`, `MAX_UPLOAD_SIZE_MB`, `MAX_FILES_PER_UPLOAD`

Production safety validation in `Settings` rejects a missing/short `JWT_SECRET_KEY`, `AUTH_COOKIE_SECURE=false`, and wildcard CORS origins.

## 5. Database Migrations on Deployment

`backend/scripts/azure_start.sh` runs:

```bash
python -m alembic upgrade head
```

before starting Uvicorn. This applies migrations `0001` through `0012` (including the Stage 7 ML log table and Stage 12/13 action-verification tables) against the configured Supabase PostgreSQL database. Migrations are forward-only; take a database backup / review the migration diff before deploying schema changes. For extra safety, use a staging App Service slot or a manual `alembic upgrade head` step with approval before switching production traffic.

## 6. GitHub Actions CI/CD

Workflow: `.github/workflows/ci-cd.yml`.

Pull requests and pushes to `main` run:

- **Backend CI** (Python 3.11): install `backend/requirements.txt`, `python -m compileall -q app`, `python -m pytest -q`.
- **Frontend CI** (Node 20): `npm ci`, `npm test`, `npm run build`.

Deployment jobs run only on `push` to `main` **and** when repository variable `DEPLOY_ENABLED == 'true'`:

- **deploy-backend**: deploys `./backend` with `azure/webapps-deploy@v3` using `AZURE_WEBAPP_PUBLISH_PROFILE`, then polls `/api/v1/health` and `/api/v1/ready`.
- **deploy-frontend**: builds with `VITE_API_BASE_URL` and uploads `frontend/dist` with `Azure/static-web-apps-deploy@v1` using `AZURE_STATIC_WEB_APPS_API_TOKEN`.

Configure in GitHub **Settings > Secrets and variables > Actions**:

Secrets:
- `AZURE_WEBAPP_PUBLISH_PROFILE` - publish profile XML for the App Service.
- `AZURE_STATIC_WEB_APPS_API_TOKEN` - deployment token for the Static Web App.

Variables:
- `DEPLOY_ENABLED` - `true` to enable deployment (leave unset/false until resources exist).
- `AZURE_WEBAPP_NAME` - App Service name.
- `AZURE_BACKEND_URL` - `https://<app-name>.azurewebsites.net` (no trailing slash).
- `VITE_API_BASE_URL` - `https://<app-name>.azurewebsites.net/api/v1`.

Use the GitHub `production` environment with required reviewers if manual approval before deployment is desired.

## 7. Health Checks, Logging, CORS and HTTPS

- **Liveness**: `GET /api/v1/health` returns service name/version without touching the database.
- **Readiness**: `GET /api/v1/ready` runs PostgreSQL `SELECT 1` and returns 503 when unavailable without leaking credentials.
- **Logging**: backend logs to stdout with request IDs (`req=<id>`); App Service application logging is enabled by the setup script. View with `az webapp log tail --name <app> --resource-group <rg>` or Log Stream in the portal.
- **CORS**: backend allows only configured exact origins with credentials; wildcard origins fail configuration validation.
- **HTTPS**: App Service is HTTPS-only with minimum TLS 1.2 and FTPS disabled; `AUTH_COOKIE_SECURE=true` ensures refresh cookies are only sent over HTTPS. Static Web Apps serves HTTPS by default.
- **Security headers**: `staticwebapp.config.json` sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`.

## 8. Post-Deployment Verification Checklist

1. Open the Static Web App URL over HTTPS and register a new user, then log out and log back in.
2. Confirm browser devtools Network requests go to `https://<backend>/api/v1`; verify no `GROQ_API_KEY` or `JWT_SECRET_KEY` appears in frontend JS or responses.
3. Create an account and transaction in Financial Twin / Transactions.
4. Upload a CSV or digital PDF bank statement, preview extraction, and confirm import.
5. Open AI Assistant: status should show a live selected Groq model; ask a question about the actual balance and confirm source figures are shown. If `GROQ_API_KEY` is unset, verify the UI clearly reports the assistant as unavailable instead of failing silently.
6. Run ML insights, forecast, tax estimate, recommendations, and create/approve an action plan.
7. Check `GET https://<backend>/api/v1/health` and `/api/v1/ready` both return 200.
8. Confirm an unauthenticated request to `/api/v1/accounts` returns 401 and a request from an unconfigured origin receives no CORS allow-origin header.

## 9. Known Deployment Limitations

- Live provisioning/deployment was not executed in this environment because Azure credentials and paid-resource approval were unavailable. The artifacts and CI/CD workflow are prepared and tested statically.
- Document storage is local to the App Service instance (`/home/site/storage`). Horizontal scale-out would require Azure Blob Storage (storage adapter interface exists but `azure_blob` is not enabled in this build).
- OCR is disabled by default unless Tesseract is present in the runtime; CSV and digital PDF ingestion work without OCR.
- PySpark analytics requires Java 17 in the runtime; the in-process ML endpoints use scikit-learn artifacts bundled with the app.
- Alembic migrations run on every App Service start; concurrent multi-instance startups should be avoided or migrations moved to a separate gated release step.
