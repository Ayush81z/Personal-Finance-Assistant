# Fiscally — Database Schema Architecture

## Overview
All Fiscally application tables reside in a dedicated PostgreSQL schema (`fiscally`) rather than `public`, preventing anonymous or public Supabase Data API exposure. Supabase is used **exclusively as a hosted PostgreSQL database**.

## Ownership & Cross-User Isolation
- Every user-owned table carries `user_id` referencing `fiscally.users.id`.
- Parent tables (`financial_accounts`, `transactions`, `income_sources`, `recurring_commitments`, `assets`, `liabilities`, `financial_goals`, `documents`, `data_sources`, `import_batches`, `tax_reserves`) define composite unique constraints `(id, user_id)`.
- Child and association tables (`account_balance_snapshots`, `transactions`, `asset_valuations`, `liability_balance_snapshots`, `goal_allocations`, `tax_reserve_allocations`, `document_*_links`) enforce composite foreign keys `(parent_id, user_id)`, preventing cross-user record linking at the database level.
- *Note*: Database ownership constraints alone do not provide request-level user authorisation; request-level auth will be implemented in Checkpoint C.

## Financial Integrity Rules
1. **Expected vs Observed**: `income_sources` and `recurring_commitments` are strictly separate from `transactions`.
2. **Transfers & Allocations**: `transactions.transaction_type` distinguishes `internal_transfer`, `investment_allocation`, and `debt_repayment` (with `principal_amount` and `interest_amount`) from consumption expenditure.
3. **No Editable Derived Totals**: Current net worth and monthly expenditure are never stored as independently editable columns; `financial_snapshots` stores immutable versioned snapshots.
4. **Tax Reserve Derivation**: `tax_reserves` tracks targets only; funded amounts are derived from `tax_reserve_allocations`.
5. **Non-Overlapping Import Counts**: `import_batches` enforces `total_records = accepted_records + duplicate_records + rejected_records + review_required_records`.
6. **Enforceable Document Links**: `document_*_links` tables use dedicated composite foreign keys instead of unconstrained polymorphic IDs.

## Indexing Strategy
Composite indexes are defined for:
- `transactions (user_id, transaction_date)`
- `transactions (account_id, transaction_date)`
- `transactions (user_id, category_id, transaction_date)`
- `documents (user_id, document_type)`
- `import_batches (user_id, processing_status)`
- `account_balance_snapshots (account_id, balance_date)`
- `asset_valuations (asset_id, valuation_date)`
- `action_tasks (action_plan_id, completion_status)`

## Migration & Seed Commands (Windows PowerShell)
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
alembic current
python -m app.db.seed
```

## Known Limitations
- Request-level authentication and authorisation are deferred to Checkpoint C.
- Actual file binary storage, OCR, PySpark/Airflow, ML, tax, optimisation, and LLM engines are not yet connected.
