# Fiscally — Project Context

## 1. Identity & Vision

- **Project Name**: Fiscally
- **Project Type**: Financial Digital Twin and Proactive Financial Intelligence Platform
- **Objective**: Continuously understand an individual's financial position, predict future financial conditions, simulate financial decisions, generate validated financial action plans, and verify their outcomes.
- **Positioning**: Not a generic expense tracker, tax calculator, investment dashboard, or AI chatbot. Fiscally demonstrates the integrated application of full-stack engineering, machine learning, generative AI, data engineering, prompt engineering, cloud computing, and mathematical optimisation.

## 2. Problem Statement

Personal financial data is fragmented across bank accounts, payslips, investments, receipts, and tax records. Traditional tools are retrospective, surfacing tax obligations, cash shortages, and missed opportunities only after decisions have been made. General-purpose AI assistants lack a continuously maintained, independently validated financial state and a controlled action lifecycle.

Fiscally solves this by maintaining a persistent **Financial Digital Twin** backed by structured data and combining:
1. Predictive intelligence (ML)
2. Deterministic financial and tax rules
3. Constrained mathematical optimisation
4. Controlled action execution and outcome verification

### Six Core Questions Fiscally Must Answer
1. What is my current financial position?
2. What is likely to happen to my finances?
3. What are my projected financial and tax obligations?
4. What financial decisions are available to me?
5. Which decisions are beneficial within my financial constraints?
6. Did the completed financial actions produce their expected outcomes?

## 3. Scope & Domain Constraints

### Supported Financial Data Sources (Target)
- Bank statement imports
- Payslip and employment income records
- Freelance income records
- Investment statements
- Receipts and invoices
- Tax withholding information
- Financial account information
- Assets and liabilities
- Recurring financial obligations
- User-entered financial goals

### Jurisdiction & Currencies
- **Initial Tax Jurisdiction**: India, following Indian Financial Year (FY) conventions.
- **Supported Currencies**: INR, USD, and EUR only.
- **Tax Compliance**: Deterministic, versioned rule engine verified against authoritative Indian taxation sources before implementation. Unsupported tax situations must be explicitly flagged. Fiscally does not replace a registered tax professional and does not submit real tax returns.

### Data & Execution Boundaries
- Use synthetic financial data during development.
- Do not connect to real banking systems or execute real financial transactions without explicit approval.
- All consequential actions use simulated execution integrations for the capstone and require user approval, audit trails, and idempotency.

## 4. Approved Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Radix UI, Recharts, Lucide React |
| **Backend** | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, REST APIs |
| **Database & Auth** | Supabase PostgreSQL, Supabase Storage, Row Level Security (RLS), secure server-side DB access |
| **Data Engineering** | Apache Spark, PySpark, Apache Airflow, Parquet, Batch ETL pipelines |
| **Machine Learning** | Scikit-learn, XGBoost, LightGBM (where justified), MLflow |
| **Optimisation** | Google OR-Tools (or appropriate mathematical optimisation library), deterministic financial/tax rules |
| **Generative AI** | Provider-independent LLM abstraction, structured prompt templates, financial context grounding, structured output validation |
| **Cloud** | Microsoft Azure (VMs, Functions, Monitor, Blob Storage, Key Vault, Cost Management) — subject to assessment/mentor confirmation |
| **DevOps** | Docker, Git, GitHub, GitHub Actions |

### Explicitly Excluded Technologies
- **Do not introduce**: Apache Kafka, Spring Boot, Java, or AWS-specific dependencies.
