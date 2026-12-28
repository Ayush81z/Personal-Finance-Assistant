# Fiscally - Concise Architecture Diagram

```mermaid
flowchart TB
    User["User Browser<br/>React + Vite + TypeScript"]

    subgraph Azure["Azure (cloud architecture; no identity/IAM implementation)"]
        SWA["Azure Static Web Apps<br/>frontend/dist + SPA fallback"]
        APP["Azure App Service / Container Apps<br/>FastAPI modular monolith /api/v1"]
        BLOB["Azure Blob Storage<br/>private uploaded documents"]
        FUNC["Azure Functions BlobTrigger<br/>document extraction worker"]
        MON["Azure Monitor / Application Insights<br/>logs, traces, cost budget"]
        KV["Azure Key Vault<br/>provisioned backend-only secrets"]
    end

    subgraph Backend["Backend modules (single process)"]
        AUTH["Auth & Users<br/>JWT + Argon2id + HttpOnly refresh cookie"]
        FIN["Finance & Digital Twin<br/>accounts, transactions, assets, liabilities, goals"]
        DOC["Documents & Extraction<br/>upload -> extract -> preview -> confirm import"]
        ETL["PySpark Monthly Analytics<br/>clean / transform / monthly_analytics"]
        ML["ML Engine<br/>risk & category classifiers, forecast, clustering"]
        TAX["Deterministic Tax Engine<br/>versioned Indian FY rules (no LLM)"]
        OPT["Optimisation Engine<br/>deterministic recommendations"]
        ACT["Action Plans & Approval<br/>explicit approve/reject + history"]
        VER["Outcome Verification<br/>expected vs actual + effectiveness feedback"]
        AI["Grounded GenAI Assistant<br/>approved user-scoped tools + approval-gated proposals"]
    end

    AZDB[("Azure Database for PostgreSQL<br/>primary: reads + writes, TLS")]
    DB[("Supabase PostgreSQL<br/>mirror + read fallback, TLS")]
    GROQ["Groq API<br/>backend-only GROQ_API_KEY<br/>live /models discovery + fallback"]

    User -->|HTTPS| SWA
    SWA -->|HTTPS /api/v1| APP
    APP --> AUTH
    APP --> FIN
    APP --> DOC
    APP --> ETL
    APP --> ML
    APP --> TAX
    APP --> OPT
    APP --> ACT
    APP --> VER
    APP --> AI

    AUTH --> AZDB
    FIN --> AZDB
    DOC --> AZDB
    ETL --> AZDB
    ML --> AZDB
    OPT --> AZDB
    ACT --> AZDB
    VER --> AZDB
    AI --> AZDB
    AZDB -. fallback + mirror .-> DB
    DOC -->|upload/download| BLOB
    BLOB -->|new blob event| FUNC
    FUNC --> DOC
    APP --> MON
    APP -->|stdout/OTel logs| MON

    FIN --> ML
    FIN --> OPT
    ML --> OPT
    TAX --> OPT
    OPT --> ACT
    ACT --> VER
    VER --> OPT

    AI -->|read-only approved tool calls| FIN
    AI -->|read-only approved tool calls| ML
    AI -->|read-only approved tool calls| TAX
    AI -->|read-only approved tool calls| OPT
    AI -->|read-only approved tool calls| ACT
    AI -->|proposal only, requires explicit user approval| ACT

    AI -->|HTTPS Authorization: Bearer| GROQ
```

## Key Boundaries

- **Deterministic core:** balances, net worth, cashflow/savings rate, tax, debt payoff, forecasts, optimisation and outcome verification are computed in backend code using `Decimal`/`NUMERIC`; the LLM is never trusted to calculate or invent figures.
- **Grounded AI:** the assistant retrieves only the authenticated user's data through an allowlisted set of backend tool functions. Chat replies include source figures. Record-changing requests produce a pending proposal; no plan/record is created until the user explicitly approves.
- **Secrets:** `GROQ_API_KEY` and `JWT_SECRET_KEY` live only in backend environment settings. The browser uses in-memory access tokens and an HttpOnly refresh cookie; no API keys are shipped in React/Vite variables.
- **Isolation:** every repository/service/tool query is scoped by `user_id`; cross-user resource IDs return 404-style not-found errors.
- **Deployment:** React on Azure Static Web Apps and FastAPI on Azure App Service or Container Apps, with Azure PostgreSQL primary and Supabase PostgreSQL fallback/mirror; uploads use Azure Blob Storage, extraction can be triggered by an Azure Function, logs export to Azure Monitor/Application Insights, secrets are provisioned to Key Vault, and cost is tracked with a Cost Management budget. Migrations run through Alembic against both databases on startup; CI/CD is gated by `DEPLOY_ENABLED`.
