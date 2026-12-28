# Fiscally - Final Demonstration Guide

A concise sequence for presenting the completed system end to end. Use a fresh demo account and either the local stack or the deployed Azure URLs.

## Preparation

- Local backend: `cd backend`, run migrations with `python -m alembic upgrade head`, start `python -m uvicorn app.main:app --reload --port 8000`.
- Local frontend: `cd frontend`, `npm run dev` (default `http://localhost:5173`).
- Ensure `backend/.env` has `DATABASE_URL`, `JWT_SECRET_KEY`, and `GROQ_API_KEY` (backend only). Leave `GROQ_API_KEY` unset to demonstrate the honest "assistant unavailable" state if desired.
- Prepare a small bank statement CSV with columns such as `Date, Description, Debit, Credit, Reference`, e.g. salary credit `100000`, rent debit `30000`, groceries debit `10000`, and a transfer between accounts.
- Deployed demo: use `https://<static-app>.azurestaticapps.net` with backend `https://<app-name>.azurewebsites.net`.

## Demonstration Sequence

1. **User logs in**
   - Open the app, register a new user, log out, then log in at `/login`.
   - Point out the in-memory access token and HttpOnly refresh cookie; browser storage contains no API keys.

2. **Upload a financial document**
   - Open **Financial Twin** and create a savings account with an opening balance (e.g. INR 100,000).
   - Open **Upload Financial Document**, select the account, and upload the prepared CSV/PDF bank statement.
   - Show the extraction preview: valid/duplicate/invalid rows and skip reasons.

3. **Data is cleaned using PySpark**
   - Confirm the import, then open **Data Sources** and run **Refresh PySpark Analytics** (or run `python -m app.modules.etl.cli`).
   - Show the PySpark cleaning/transformation output and persisted monthly income, expenditure, savings and savings-rate rows.

4. **Financial Digital Twin updates**
   - Open **Financial Twin**: show consolidated net worth (`assets - liabilities`), available vs reserved cash, monthly cashflow/surplus, savings rate, health indicators, asset allocation, and observed trends.
   - Open **Transactions** to show imported transactions updating account balances.

5. **ML models generate insights**
   - On **Financial Twin**, show the ML insights panel: risk classification with probabilities/feature contributions and per-transaction category predictions.
   - Open **Forecasts** to show model selection (Linear Regression / Random Forest / Gradient Boosting), MAE/RMSE/R2, and uncertainty bands for expenses, income, savings, cash flow and net worth.
   - Open **Scenario Lab** to show the assigned behavioural cluster (e.g. Savings-Oriented / Balanced / High-Spending) and improvement areas.

6. **Tax engine calculates estimated liability**
   - Open **Tax Centre**, enter gross salary and deductions, and show the deterministic old vs new regime comparison with slab breakdown, rebate, surcharge, cess, TDS offset and recommended regime. Emphasize it is labelled an estimate and does not use AI.

7. **Optimisation engine suggests improvements**
   - Open **Action Centre > Recommendations**: show prioritised deterministic recommendations (emergency fund target/monthly requirement, high-interest debt and avalanche vs snowball interest savings, savings/expense/investment/tax suggestions) with supporting figures, risks, action steps and calculation traces.

8. **User creates an action plan**
   - Create/apply a recommendation as an action plan, edit tasks/target amounts, then approve it in **Action Centre**.
   - Point out that plans require explicit approval, nothing is transferred/traded externally, and history/audit events are retained.
   - Optionally record actual transactions and create an outcome verification to show expected vs actual achievement, failure reasons, attribution note and recommendation effectiveness feedback.

9. **AI assistant answers a question about the actual portfolio**
   - Open **AI Assistant**. Check the status shows the live selected Groq model (configured through backend preferences and validated against Groq's `/models` API).
   - Ask: "What is my current net worth and how much did I spend this month?"
   - Show the answer, the **Source figures used** panel, tool usage, model badge and persisted conversation history. Ask a follow-up to show history works.
   - Ask it to "Create an action plan to build my emergency fund" and point out that it returns a pending proposal with **Approve plan / Reject** buttons; nothing is created until approval is clicked.
   - Ask about missing data to show an explicit unavailable-data response rather than a fabricated number.

10. **Show the application deployed online**
    - Open the deployed Static Web Apps HTTPS URL, log in, and repeat a short read-only check (Financial Twin, AI Assistant).
    - Show `https://<app-name>.azurewebsites.net/api/v1/health` and `/api/v1/ready` returning 200.
    - Optionally show the GitHub Actions run: backend tests, frontend tests/build, migration startup via `alembic upgrade head`, and gated Azure deployment.

## Key Talking Points

- Deterministic backend calculations and versioned tax rules remain authoritative; ML is used for prediction/classification/clustering and the LLM only explains grounded tool results.
- Per-user isolation is enforced server-side; a second user cannot read the first user's records, conversations or proposals.
- Production secrets stay in backend/Azure App Service settings; React only receives `VITE_API_BASE_URL`.
- Live Azure provisioning requires explicit approval and credentials; see `docs/azure-deployment.md`.
