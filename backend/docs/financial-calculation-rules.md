# Fiscally — Financial Calculation Rules

1. **Monetary Arithmetic**: All calculations use Python `Decimal` and `ROUND_HALF_UP` to 2 decimal places (`NUMERIC(19,2)`).
2. **Net Worth**: `recorded_net_worth = recorded_total_assets - recorded_total_liabilities`.
3. **No Account/Asset Double-Counting**: Assets or liabilities with `linked_account_id IS NOT NULL` are excluded from standalone asset/liability totals because their balances are already reflected in `financial_accounts`.
4. **Savings & Savings Rate**:
   - `savings_amount = received_income - consumption_expenditure - interest_expenditure`
   - Excludes `internal_transfer`, `investment_allocation`, `credit_card_repayment`, and `debt_repayment` principal.
   - `savings_rate = (savings_amount / received_income) * 100` when `received_income > 0`, otherwise `null`.
5. **Available vs Reserved Cash**: `available_cash = max(0, liquid_checking_savings_cash - (goal_allocations + tax_reserve_allocations))`.
6. **Missing Balances**: Accounts or assets without a recorded snapshot/valuation return `null` and are flagged in `missing_or_stale_info`; missing balances are never assumed to be `0.00`.
7. **Simulated Isolation**: Records with `provenance = 'simulated'` are excluded from authoritative `overview/summary`, `cashflow/summary`, and `financial-twin/state` totals.
