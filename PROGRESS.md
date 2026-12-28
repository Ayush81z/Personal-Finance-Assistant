# Fiscally — Project Progress

## Current Status
- **Stage**: Stage 16 - Final Integration, Testing and Presentation
- **State**: Stages 14 (Grounded Groq AI Financial Assistant), 15 (Azure Deployment and CI/CD configuration), and 16 (Final Integration, Verification and Presentation) implemented. Actual Azure resource provisioning/deployment remains pending Azure credentials and explicit approval of paid resources.

## Completed
- [x] Git repository initialized on `main` and linked to `https://github.com/Ayush81z/Personal-Finance-Assistant.git`.
- [x] Core project documentation established (`PROJECT_CONTEXT.md`, `ARCHITECTURE.md`, `DESIGN_SYSTEM.md`, `DEVELOPMENT_RULES.md`, `PROGRESS.md`, `README.md`).
- [x] **Stage 1 — Checkpoint A**:
  - Vite + React + TypeScript (strict) + Tailwind CSS + Radix UI + Recharts + Lucide React setup.
  - Centralised CSS variable design tokens and `DESIGN_SYSTEM.md` component documentation.
  - Typed financial models (`src/types/financial.ts`), coherent Indian FY synthetic profile (`src/mocks/financialProfile.ts`), and `financialService` abstraction (`src/services/financialService.ts`).
  - Shared component library (`src/components/shared/`, `src/components/ui/`).
  - Responsive collapsible `AppShell` (`240px` <-> `64px` + mobile drawer) and `OverviewPage` (`/overview`).
- [x] **Stage 1 — Checkpoint B**:
  - `TransactionsPage` (`/transactions`) + `TransactionDetailsDrawer` with multi-criteria filtering, sorting, pagination, bulk category updates, internal-transfer exclusion, and simulated ML classification inspection.
  - `IncomeExpensesPage` (`/income-expenses`) with income/expenditure breakdowns, trends, recurring commitments, and clearly labelled simulated clustering insights.
  - `FinancialTwinPage` (`/financial-twin`) with balance sheet, accounts, goals, recurring commitments, provenance timeline, historical snapshots, and record inspection drawer.
- [x] **Stage 3 (Simplified)**:
  - Removed Airflow, Docker Compose stack, Spark History Server, Bronze/Silver/Quarantine artifacts, and complex review/reversal tables (`20261226_0010` drops `import_applied_records` & `import_approval_audits`, adds `fiscally.monthly_analytics`).
  - Implemented `SimpleImportService` (`POST /documents/{id}/preview-import`, `POST /documents/{id}/confirm-import`) and simplified `FinancialDocumentUploadDrawer`, `DocumentsPage`, and `DataSourcesPage`.
  - Implemented independent PySpark analytics ETL (`app/modules/etl/analytics_job.py`, `python -m app.modules.etl.cli`) computing monthly income, expenditure, savings, savings rate, category breakdown, and ML-ready features into `fiscally.monthly_analytics`.
- [x] **Stage 6 — Complete Financial Digital Twin**:
  - Extended `IntelligenceService.get_financial_twin_state` and `get_net_worth_history` (`GET /api/v1/financial-twin/state`, `GET /api/v1/financial-twin/net-worth-history`) with consolidated net worth, liquid vs illiquid assets, asset allocation, actual vs expected monthly income, essential vs discretionary expenses, monthly surplus, financial health indicators (returning `unavailable` when inputs are missing), and observed monthly transaction trends.
  - Updated `FinancialTwinPage.tsx` to display monthly cashflow position, financial health indicators, asset allocation bars, and observed financial trends chart, automatically refreshing after financial CRUD and document imports.
  - Verified with controlled portfolio test (`tests/test_stage6_digital_twin.py`), frontend build (`tsc -b && vite build`), and Vitest (`16 passed`).
- [x] **Stage 8 — Financial Regression and Forecasting**:
  - `app/modules/ml/forecaster.py` — Linear Regression, Random Forest, Gradient Boosting evaluated by MAE on time-based hold-out; best model selected automatically. Features: lag-1/2/3, seasonality sin/cos, trend. Uncertainty band = ±1.5σ residuals.
  - Forecasts: expenses, income, savings, cash flow, net worth (when available). Minimum 3 months history enforced; insufficient data reported honestly.
  - `GET /api/v1/ml/forecast?horizon_months=1–12` returns `FullForecastResponse`.
  - `ForecastingService` loads from `monthly_analytics` table (real PostgreSQL data).
  - Frontend: `ForecastsPage.tsx` fully rewritten — interactive horizon selector, Recharts ComposedChart with uncertainty band, tabular results, model metrics (MAE/RMSE/R²).
  - Tests: `tests/test_stage8_forecasting.py` — 19 tests.

- [x] **Stage 9 — Financial Behaviour Clustering**:
  - `app/modules/ml/clustering.py` — K-Means (k=6) trained on synthetic profiles. Silhouette score validation. Mapping from KMeans IDs to named profiles via dominant-class matching.
  - 6 descriptive clusters: Savings-Oriented, Balanced, High-Spending, Debt-Heavy, Investment-Focused, Low-Liquidity.
  - Features: savings rate, expense ratio, DTI, emergency fund months, net worth/income, active liabilities.
  - `GET /api/v1/ml/cluster` returns assigned cluster + all profiles + improvement areas.
  - `ClusteringService` derives features from live Digital Twin data.
  - Frontend: `ScenarioLabPage.tsx` fully rewritten — assigned profile banner, feature breakdown, all 6 cluster profile cards with comparison.
  - Tests: `tests/test_stage9_clustering.py` — 7 tests.

- [x] **Stage 10 — Tax Calculation and Tax Rule Engine**:
  - `app/modules/tax/rules.py` — versioned `TaxRuleSet` dataclasses for FY2026-27 and FY2025-26 (new and old regimes). Separate registry — engine never needs rewriting when rules change.
  - `app/modules/tax/calculator.py` — deterministic slab calculation, 87A rebate, surcharge, 4% cess, Chapter VI-A deductions (80C, 80D, 80CCD(1B), 80TTA, HRA, LTA). No AI involved.
  - `POST /api/v1/tax/calculate` and `POST /api/v1/tax/compare` (old vs new recommendation).
  - All results labelled `is_estimate: true` with explicit note.
  - Frontend: `TaxCentrePage.tsx` fully rewritten — income/deduction input form, old vs new comparison cards with slab breakdown, highlighted recommended regime.
  - Tests: `tests/test_stage10_tax_engine.py` — 26 tests covering slab boundaries, rebate limits, cess, TDS offsets, regime comparison.
  - Added `scikit-learn==1.5.2`, `pandas==2.2.3`, `numpy==1.26.4`, `joblib==1.4.2` to `requirements.txt`.
  - Created `app/modules/ml/` with `classifier.py` (training + inference), `service.py` (Digital Twin feature extraction), `schemas.py`, `router.py`, `models.py` (`MlPredictionLog`), `__init__.py`.
  - **Risk Classifier**: Random Forest (200 trees) trained on clearly-labelled synthetic financial profiles. Features: income, expenses, savings rate, DTI, emergency fund coverage, total liabilities, net worth, active liability count. Accuracy >0.97, F1-macro >0.96 on 20% held-out split.
  - **Transaction Category Classifier**: Gradient Boosting trained on clearly-labelled synthetic transaction descriptions across 11 categories (Food, Shopping, Rent, Transportation, Healthcare, Entertainment, Utilities, Investments, Income, Transfer, Other). Accuracy >0.90.
  - Features derived from the authenticated user's live Digital Twin data (not hardcoded).
  - Models saved/loaded via joblib; retrain endpoint available.
  - Alembic migration `20261227_0011` adds `fiscally.ml_prediction_log` table (every prediction logged).
  - Registered `MlPredictionLog` in `db/models.py`; ML router registered in `api/v1/router.py`.
  - New API endpoints: `GET /api/v1/ml/insights`, `POST /api/v1/ml/classify/risk`, `POST /api/v1/ml/classify/transaction`, `POST /api/v1/ml/classify/transactions/batch`, `POST /api/v1/ml/retrain`.
  - Frontend: `src/api/ml.api.ts`, ML types in `src/api/types.ts`, `src/features/ml/MlInsightsPanel.tsx` with risk card (colour-coded), probability bars, feature importance chart, transaction category table with confidence scores.
  - `FinancialTwinPage.tsx` updated to display `MlInsightsPanel` between trends and accounts.
  - Test file: `tests/test_stage7_ml_classification.py` (unit tests + API integration tests).

- [x] **Stage 11 - Financial Optimisation Engine**:
  - Expanded deterministic engine (`app/modules/optimisation/engine.py`) covering expense optimisation (unnecessary discretionary spending, unusual category increases, potential monthly savings), debt optimisation (high-interest debt, avalanche vs snowball simulation, repayment priority, interest savings), savings optimisation (emergency fund target and monthly requirement, idle/unreserved cash), investment allocation analysis (concentration/diversification, goal funding gaps, liquidity/risk mismatches), and tax optimisation (regime comparison, eligible deduction headroom, potential tax savings).
  - `OptimisationService` builds the snapshot from live Digital Twin data, Stage 7 risk classification, Stage 8 forecasts, Stage 9 behavioural cluster, Stage 10 tax calculations, trailing 30-day vs prior 30-day expense categories, user preferences, and historical recommendation effectiveness.
  - Each recommendation includes title, reason, expected impact, priority, supporting figures, potential risks, suggested action, traceable calculation logic, and Stage 12 plan defaults.
  - `GET /api/v1/recommendations` returns recommendations with snapshot context; no automatic trades, transfers, or investments are performed and investment returns are not guaranteed.

- [x] **Stage 12 - Action Plan and Approval Engine**:
  - Extended `ActionPlan`/`ActionTask` persistence with recommendation linkage, target amount, monthly contribution, duration, decision notes, baseline position, approval/rejection/cancellation/completion timestamps, and verification metadata. Added `ActionHistory`, `OutcomeVerification`, and `RecommendationEffectiveness` tables (Alembic migration `20261228_0012`, following `20261227_0011`).
  - `ActionPlanService` supports creating plans from recommendations with suggested defaults, creating/editing plans, setting targets/deadlines, task creation/update/deletion, progress calculation, approve/reject/cancel/complete transitions, decision notes, baseline capture, and per-user isolation across all endpoints.
  - New/updated API endpoints: `GET/POST /api/v1/action-plans`, `POST /api/v1/action-plans/from-recommendation`, `GET/PATCH/DELETE /api/v1/action-plans/{id}`, task routes, and `GET /api/v1/action-plans/{id}/history`.
  - `ActionCentrePage.tsx` rewritten with Recommendations, Action Plans (status filters, create/edit/approve/reject/cancel/complete, progress bars, task management, history), and Outcome Verification tabs; no bank transfers or external financial transactions.

- [x] **Stage 13 - Outcome Verification and Feedback Loop**:
  - `OutcomeVerificationService` captures a pre-action baseline position (transaction summary + Digital Twin snapshot) when a plan is created/approved and evaluates actual transaction-based metrics over a user-specified verification period using deterministic calculations.
  - `evaluate_action_outcome` compares expected vs actual monthly savings, expenses, investments, debt principal, and task completion; computes differences, achievement percentages/scores, `achieved` / `partially_achieved` / `not_achieved` / `insufficient_data` statuses, financial improvement vs baseline, and deterministic failure reasons. Every verification stores an explicit non-causation attribution note.
  - Verified outcomes persist in `outcome_verifications` with history endpoints (`GET /api/v1/outcome-verifications`, `GET /api/v1/action-plans/{id}/verifications`) and update per-user rolling `recommendation_effectiveness` statistics (`GET /api/v1/recommendation-effectiveness`), which Stage 11 uses to deprioritise low-achievement recommendations and promote consistently high-achievement ones.
  - Action Centre verification tab displays expected vs actual metrics, goal achievement, financial improvement, missed targets/failure reasons, attribution note, verification history, and recommendation effectiveness history.
  - Tests: `tests/test_stage11_optimisation.py`, `tests/test_stage11_13_extended.py`, `tests/test_stage12_action_plans.py`, updated `tests/test_schema_and_models.py` (48 tables).

- [x] **Stage 14 - Generative AI Financial Assistant**:
  - Added backend GenAI module (`app/modules/genai/`) using direct `httpx` REST calls to `https://api.groq.com/openai/v1`; `GROQ_API_KEY` is read only from backend settings and never returned to clients or embedded in frontend code.
  - Configurable preferred-model registry + live Groq models discovery, eligibility filtering (non-chat/preview/deprecated excluded), preference ranking, cache TTL, fallback model selection, and safe handling of timeouts, rate limits, authentication and malformed responses.
  - Approved read-only financial tools (`get_financial_overview`, `get_cashflow_summary`, `get_transaction_aggregates`, `get_goals_progress`, `get_forecast`, `get_recommendations`, `get_action_plans`, `get_tax_estimate`, `get_ml_risk_and_cluster`) plus non-mutating `propose_action_plan`; all tools are scoped to the authenticated user and calculations come from backend engines/services.
  - Conversation CRUD, message history, follow-up context, source-figure citations, grounded system prompt, explicit approval endpoint for proposed action plans (re-resolved against current user data before creating a plan), and safe error mapping.
  - Frontend `src/api/genai.api.ts` + rewritten `AiAssistantPage.tsx` with conversation history, streaming-state/loading indicators, error states, suggested questions, source figures, and approve/reject controls for proposed actions.
  - Tests: `tests/test_stage14_genai_assistant.py`.

- [x] **Stage 15 - Azure Deployment and CI/CD Configuration**:
  - Added deployment artifacts: `backend/scripts/azure_start.sh` (runs `alembic upgrade head` then Uvicorn with proxy headers), guarded `backend/scripts/azure_setup.sh` (requires explicit `CONFIRM_PROVISION`; creates hardened App Service + Static Web App + secrets via app settings), `backend/.env.production.example`, `frontend/.env.production.example`, `frontend/public/staticwebapp.config.json` (SPA fallback + security headers), and `.github/workflows/ci-cd.yml` (Python 3.11 + Node CI, backend pytest, frontend tests/typecheck/build, gated deployment on `DEPLOY_ENABLED`, health/readiness checks).
  - Production settings enforce a strong `JWT_SECRET_KEY`, `AUTH_COOKIE_SECURE=true`, non-wildcard CORS, PostgreSQL URL normalisation/SSL mode, and local storage configuration under App Service persistent storage.
  - Added `docs/azure-deployment.md` with step-by-step GitHub/Azure/Supabase/Groq configuration. No paid Azure resources were provisioned.
  - Tests: `tests/test_stage15_deployment.py`.

- [x] **Azure Cloud Architecture Implementation**:
  - Added Azure Blob Storage adapter (`STORAGE_PROVIDER=azure_blob`) behind the existing documented storage interface, with streaming SHA-256, size limits, key validation, delete/orphan listing, and private container support.
  - Added dual PostgreSQL support: Azure PostgreSQL primary (`AZURE_DATABASE_URL`) and Supabase PostgreSQL fallback/mirror (`SUPABASE_DATABASE_URL`); reads try Azure first and fall back on connection failure, primary writes are replayed to Supabase via ORM/Core write capture, and fallback writes are queued for Azure recovery. Alembic migrates both URLs.
  - Added Dockerfile, `.dockerignore`, `docker-compose.yml`, guarded ACR/Container Apps provisioning script, and optional gated container deployment workflow job.
  - Added Azure Functions BlobTrigger app + packaging script for uploaded-document processing (`app.modules.extraction.worker`).
  - Added optional Azure Monitor/Application Insights OpenTelemetry setup via `APPLICATIONINSIGHTS_CONNECTION_STRING`.
  - Extended guarded `azure_setup.sh` with Blob Storage, Log Analytics/Application Insights, Key Vault secret storage, dual database settings, and Cost Management monthly budget/alert deployment.
  - Updated production/local env examples and Azure deployment/architecture docs. Identity/permissions/IAM/Entra/RBAC/managed identities intentionally excluded. Tests: `tests/test_azure_cloud_architecture.py`.
- [x] **Stage 16 - Final Integration, Testing and Presentation**:
  - Restored missing tracked `app/infrastructure/storage.py` / `__init__.py` storage adapter required by document upload and app import.
  - Added `tests/test_stage16_final_verification.py` covering: all 15 functional areas exposed in OpenAPI/artifacts, authentication protection on core endpoints, password hashing/JWT tamper rejection, AI disabled-without-key/no-secret exposure, AI tool allowlist, no committed Groq secrets, controlled-portfolio net worth/liquidity/reserved cash, monthly surplus/savings rate, debt payoff strategy comparison, tax calculation/regime comparison, forecast trend accuracy, ML risk classification/clustering determinism, optimisation recommendation calculations, outcome verification, document storage/import inference, and PySpark ETL job surface.
  - Added `docs/architecture-diagram.md` and `docs/demonstration-guide.md` with concise Mermaid architecture diagram and 10-step demonstration sequence.
  - Final local checks: backend `python -m pytest -q` -> 208 passed, 13 skipped (live DB tests skip without a configured PostgreSQL instance); `python -m compileall -q app` passed; frontend `npm test -- --run` -> 4 files / 16 tests passed; `npm run typecheck` and `npm run build` passed (Vite chunk-size warning only). Local Python was 3.12; target remains 3.11.

## All Stages
- [x] Frontend application setup & UI implementation
- [x] Backend API & Supabase PostgreSQL schema
- [x] Data Ingestion, Simple Import, and independent PySpark analytics ETL
- [x] Financial Digital Twin core state & versioning
- [x] Deterministic Indian Tax Rule Engine
- [x] Machine Learning Engine (Regression, Classification, Clustering)
- [x] Financial Optimisation Engine (deterministic rules; OR-Tools not required)
- [x] Action & Approval Engine + Outcome Verification
- [x] Generative AI & Prompt Management Layer (Groq grounded assistant)
- [ ] Azure Cloud Deployment & CI/CD (configuration and CI/CD workflow complete; live provisioning pending Azure credentials/paid-resource approval)
