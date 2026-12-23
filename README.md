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

Permanent documentation is established. No application code has been implemented yet; awaiting frontend development requirements.
