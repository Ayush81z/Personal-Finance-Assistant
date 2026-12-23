# Fiscally — System Architecture

## 1. Authoritative Core Workflow

Fiscally's architecture follows a strict, deterministic-first pipeline. **Do not replace this architecture with an LLM-centric system.**

```text
Financial Data Sources
  │
  ▼
Data Ingestion Layer
  │  (file validation, import previews, duplicate prevention,
  │   source tracking, import jobs, raw data preservation, user isolation)
  ▼
Data Engineering Pipeline (Apache Spark / PySpark + Apache Airflow)
  │  (Extract raw + metadata → Transform/clean/validate/features →
  │   Load into Supabase PostgreSQL & Parquet analytical datasets)
  ▼
Financial Digital Twin
  │  (Persistent structured state: balances, income, expenditure, assets,
  │   liabilities, commitments, recurring txns, tax withheld, goals, snapshots)
  ▼
Machine Learning Engine  &  Deterministic Tax Rule Engine
  │  • ML: Regression (forecasting), Classification (categorisation), Clustering (behaviour)
  │  • Tax: Versioned Indian FY rules, deductions, withholding, projections (no ML for tax math)
  ▼
Financial Optimisation Engine (Google OR-Tools)
  │  (Consumes Digital Twin + ML forecasts + Tax rules →
  │   Conservative, Balanced, and Higher-Benefit strategies within constraints)
  ▼
Action and Approval Engine
  │  (Proposals, approval/rejection, scheduling, simulated execution,
  │   audit trails, idempotency)
  ▼
Outcome Verification
  │  (Compare expected vs. observed results, distinguish projected vs. realised,
  │   feed verified outcomes & user corrections back to ML evaluation)
  ▼
Continuous Financial State Updates ──► updates Financial Digital Twin
```

### Cross-Cutting & Supporting Layers
- **Generative AI Layer (Supporting, Cross-Cutting)**: Consumes validated financial state, forecasts, tax outputs, and strategies. Provides AI Chat Assistant, AI Report Generator, and AI Content Generation. Must never override financial rules, permissions, or approval requirements.
- **Cloud Infrastructure (Microsoft Azure)**: Supports compute (Azure VMs, Azure Functions), storage (Azure Blob Storage), observability (Azure Monitor), secrets (Azure Key Vault), and cost tracking (Azure Cost Management).

## 2. Layer Responsibilities

### 2.1 Data Ingestion Layer
- Accepts financial documents, structured records, and scheduled imports.
- Enforces file validation, import previews, duplicate prevention, source tracking, import job management, and per-user data isolation.
- Preserves original raw financial data before any transformation.

### 2.2 Data Engineering Pipeline
- Implemented with **Apache Spark / PySpark** and orchestrated by **Apache Airflow** (scheduled and manual runs).
- **Extract**: Read raw records while preserving source metadata and ingestion timestamps.
- **Transform**: Clean/standardise records, validate types, normalise descriptions, handle missing values, detect duplicates, flag invalid records, compute financial aggregates, and generate ML features.
- **Load**: Publish validated records to Supabase PostgreSQL, store analytical datasets in Parquet, and maintain data lineage and processing metadata.
- Must be reproducible, idempotent, and independently testable.

### 2.3 Financial Digital Twin
- Central, structured source of truth for the user's financial state (never backed by generated conversational text).
- Tracks current account balances, income sources, expenditure, assets, liabilities, financial commitments, recurring transactions, tax withheld, financial goals, historical snapshots, data completeness, and record provenance.
- Updates deterministically when new records are processed, existing records are corrected, or verified action outcomes are recorded.

### 2.4 Machine Learning Engine
Three mandatory ML capabilities tracked with **MLflow**:
1. **Regression / Forecasting**: Predict future monthly income, expenditure, cash position, and expected obligations (XGBoost Regressor vs. baselines; chronological evaluation).
2. **Classification**: Classify employment income, freelance income, investment income, essential vs. discretionary expenditure, recurring commitments, internal transfers, and other categories (with prediction confidence, model versioning, and human correction workflows).
3. **Clustering**: Identify recurring spending behaviour, transaction patterns, expenditure groups, and behavioural shifts across periods (e.g., K-Means, DBSCAN) to inform planning.

### 2.5 Deterministic Tax Rule Engine
- Independently testable, versioned rules for Indian individual taxation (with Indian FY conventions) and INR/USD/EUR support.
- Tracks supported deductions, tax withholding, projected tax obligations, and tax reserve requirements.
- Every calculation is traceable to financial inputs, rule version, and assumptions.
- ML may suggest potential deduction candidates, but legal eligibility and tax math are strictly deterministic.

### 2.6 Financial Optimisation Engine
- Flagship capability using **Google OR-Tools** (or equivalent mathematical optimisation).
- Consumes the Digital Twin, ML forecasts, and Tax Engine outputs to produce feasible strategies (tax reserve allocations, discretionary spend adjustments, deduction planning, savings allocations, obligation scheduling).
- Balances overall financial benefit, liquidity, tax obligations, and user goals—never optimising tax in isolation.
- Produces Conservative, Balanced, and Higher-Benefit strategies with explicit assumptions, expected outcomes, constraints, and disadvantages.

### 2.7 Action & Approval Engine and Outcome Verification
- Converts validated strategies into controlled action proposals requiring explicit user approval.
- Supports scheduling, simulated execution tracking, audit trails, and idempotency.
- Outcome verification compares expected vs. observed results, separates projected savings from realised benefits, and triggers Digital Twin recalculation.

### 2.8 Generative AI & Prompt Management
- **Capabilities**: AI Chat Assistant, AI Report Generator, AI Content Generation (checklists, document requests, draft tax-pro communications, planning explanations, goal roadmaps).
- **Prompt Architecture**: System prompting, role/instruction separation, few-shot prompting, context injection, financial data grounding, structured JSON output, template versioning, output validation, prompt injection resistance, and prompt evaluation.
- Imported documents and user descriptions are treated as **untrusted data**, never executable instructions.

## 3. Security & Financial Integrity

- Strict per-user isolation enforced via Supabase Row Level Security (RLS) and server-side access controls.
- Service-role credentials and LLM API keys must never be exposed to the frontend.
- All authoritative monetary values use Python `Decimal` and PostgreSQL `NUMERIC`.
