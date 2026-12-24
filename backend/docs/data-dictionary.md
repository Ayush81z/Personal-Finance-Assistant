# Fiscally — Data Dictionary (`fiscally` Schema)

All monetary columns use PostgreSQL `NUMERIC(19,2)` (mapped to Python `Decimal`). Percentages use `NUMERIC(5,2)` and interest rates use `NUMERIC(6,4)`. All timestamps use `TIMESTAMPTZ` in UTC.

| Module | Table | Purpose | Key Constraints |
| :--- | :--- | :--- | :--- |
| Users | `users` | Individual profile | `email` unique, valid `employment_type` |
| Users | `user_preferences` | FY, currency, cash reserve & alert settings | `currency IN ('INR','USD','EUR')`, `minimum_cash_reserve >= 0` |
| Finance | `financial_accounts` | Bank, reserve, investment & card accounts | Composite `(id, user_id)` unique |
| Finance | `account_balance_snapshots` | Historical balance points | Composite FK `(account_id, user_id)` |
| Finance | `transaction_categories` | System & user categories | `user_id` nullable for system defaults |
| Finance | `transactions` | Observed/imported/manual ledger entries | `amount > 0`, `principal_amount`/`interest_amount` split |
| Finance | `income_sources` | Declared expected income | Separate from received `transactions` |
| Finance | `recurring_commitments` | Scheduled obligations | `end_date >= start_date`, `amount > 0` |
| Twin | `assets` | Non-account assets (property, gold, etc.) | `ownership_percentage IN (0, 100]` |
| Twin | `asset_valuations` | Historical asset valuations | Composite index `(asset_id, valuation_date)` |
| Twin | `liabilities` | Loans & borrowings | `interest_rate IN [0, 100]`, `maturity_date >= start_date` |
| Twin | `liability_balance_snapshots` | Historical principal balances | `outstanding_principal >= 0` |
| Twin | `financial_goals` | Savings & reserve targets | `target_amount > 0` |
| Twin | `goal_allocations` | Account-backed goal funding | Composite FKs to goal & account |
| Documents | `documents` | Document metadata & checksums (no BLOBs) | `file_size >= 0`, `period_end >= period_start` |
| Documents | `data_sources` | Origins of financial feeds | Optional `linked_account_id` |
| Documents | `import_batches` | Ingestion job summaries | Partition check on record counts |
| Documents | `import_records` | Raw & transformed JSONB row payloads | Unique `(import_id, source_row_number)` |
| Documents | `document_*_links` | Enforceable FK links (6 tables) | Composite FKs `(document_id, user_id)` & `(record_id, user_id)` |
| Intelligence | `financial_snapshots` | Immutable versioned state snapshots | `data_coverage IN [0, 100]` |
| Intelligence | `tax_assessments` | Versioned tax assessment persistence | `tax_regime IN ('new','old')` |
| Intelligence | `tax_reserves` / `tax_reserve_allocations` | Tax reserve target & funding allocations | Derived funded balance |
| Intelligence | `forecast_runs` / `forecast_values` | Forecast metadata & prediction intervals | `lower_bound <= upper_bound` |
| Intelligence | `financial_scenarios` / `scenario_strategies` | Scenario assumptions & strategies | Isolated from actual ledger |
| Intelligence | `action_plans` / `action_tasks` / `action_evidence` | Action lifecycle & verification evidence | `transaction_id IS NOT NULL OR document_id IS NOT NULL` |
| GenAI | `ai_conversations` / `ai_messages` | Grounded assistant history | `role IN ('user','assistant')` |
| GenAI | `financial_reports` / `generated_content` | Saved reports & editable drafts | `period_end >= period_start` |
