# FISCALLY — MASTER IMPLEMENTATION ROADMAP
## Original Stages 7–16

Implement the remaining stages of Fiscally using the existing application.

IMPORTANT: Work on ONE stage at a time. After completing each stage, test it, provide a completion report and STOP. Wait for my explicit approval before starting the next stage.

Do not implement multiple stages together.

---

# EXISTING PROJECT ARCHITECTURE

Reuse the existing:
- React frontend.
- FastAPI backend.
- Supabase PostgreSQL database.
- SQLAlchemy models and existing financial services.
- Simplified PySpark ETL implementation.
- Existing authentication and user isolation.

Technology requirements:
- Python 3.11 compatibility.
- Scikit-learn, Pandas and NumPy for ML.
- Joblib for model persistence.
- Open-source GitHub projects and pretrained models where suitable.
- Groq API for the financial AI assistant.
- Azure for deployment.

Do not reintroduce Airflow or unnecessary infrastructure.

# STAGE 7 — MACHINE LEARNING CLASSIFICATION

## Objective
Build a machine learning system that understands financial risk and transaction behaviour.

## Features

1. Financial risk classification:
   - Low risk.
   - Moderate risk.
   - High risk.

2. Transaction classification:
   - Food.
   - Shopping.
   - Rent.
   - Transportation.
   - Healthcare.
   - Entertainment.
   - Utilities.
   - Investments.
   - Other relevant categories.

3. Financial profile features:
   - Income.
   - Monthly expenses.
   - Savings rate.
   - Debt-to-income ratio.
   - Emergency fund coverage.
   - Spending patterns.
   - Existing liabilities.

## ML implementation
- Research suitable open-source classification models and GitHub implementations.
- Evaluate Random Forest, Gradient Boosting and Logistic Regression where appropriate.
- Use pretrained models only when they genuinely fit the task.
- Train and evaluate models using labelled financial datasets.
- Use synthetic data only when necessary, clearly identifying it.
- Use train/test separation and prevent data leakage.
- Report accuracy, precision, recall, F1 score and confusion matrix.

## Frontend
Display:
- Financial risk classification.
- Risk indicators.
- Transaction category predictions.
- Confidence scores.
- Explanation of important contributing features.

Predictions must use the logged-in user's actual financial information.

## Completion criteria
Classification models execute successfully, predictions are returned by FastAPI and results appear in React.

STOP and report Stage 7 completion.

---

# STAGE 8 — FINANCIAL REGRESSION AND FORECASTING

## Objective
Predict future financial values using historical financial information.

## Features

1. Monthly expense prediction.
2. Monthly income prediction where sufficient history exists.
3. Monthly savings prediction.
4. Cash-flow forecasting.
5. Future net-worth projection.
6. Expense category forecasting.

## ML implementation
Evaluate:
- Linear Regression.
- Random Forest Regressor.
- Gradient Boosting Regressor.
- Suitable open-source forecasting implementations from GitHub.

Choose models based on actual performance, not complexity.

Use:
- Historical monthly financial records.
- Pandas for feature preparation.
- Scikit-learn for training.
- Joblib for model persistence.

Evaluate using:
- MAE.
- RMSE.
- R² where appropriate.
- Time-based train/test splitting.

Do not claim reliable forecasts with insufficient historical data.

## Frontend
Display:
- Predicted monthly expenses.
- Expected savings.
- Expected cash flow.
- Future net-worth trend.
- Actual versus predicted comparisons.
- Forecast confidence or uncertainty ranges.

Clearly distinguish predictions from actual financial values.

## Completion criteria
Forecasts use real user financial history and display correctly in the application.

STOP and report Stage 8 completion.

---

# STAGE 9 — FINANCIAL BEHAVIOUR CLUSTERING

## Objective
Identify different financial behaviour patterns and group users or financial profiles based on their actual financial characteristics.

## Features

Identify profiles such as:
- Savings-oriented.
- Balanced.
- High-spending.
- Debt-heavy.
- Investment-focused.
- Low-liquidity.

These are descriptive clusters, not fixed judgements about users.

## ML implementation
- Use K-Means as the primary algorithm.
- Evaluate DBSCAN or hierarchical clustering if useful.
- Prepare features using Pandas and NumPy.
- Standardise numerical features.
- Select an appropriate cluster count using silhouette score and other relevant metrics.
- Use PCA for optional two-dimensional visualisation.
- Save the fitted clustering model.

## Frontend
Display:
- User's assigned financial behaviour cluster.
- Cluster description.
- Spending and savings characteristics.
- Comparison with other clusters.
- Recommended areas for improvement.

Protect individual financial information. Do not expose other users' records.

## Completion criteria
Clustering works using actual financial features and the frontend displays the assigned profile.

STOP and report Stage 9 completion.

---

# STAGE 10 — TAX CALCULATION AND TAX RULE ENGINE

## Objective
Build an Indian personal income tax calculation system.

## Features

Support:
- Financial year selection.
- Old and new tax regimes.
- Salary income.
- Other income.
- Eligible deductions.
- Exemptions.
- Standard deduction.
- Taxable income calculation.
- Applicable tax slabs.
- Rebate eligibility.
- Cess.
- Final estimated tax liability.

Use versioned tax rules so financial-year changes can be maintained without rewriting the calculation engine.

## Implementation

- Use deterministic Python calculation functions.
- Keep tax rules separate from API routes.
- Use official Indian tax rules as the source.
- Include boundary tests for tax slabs, rebates and deductions.
- Never let the AI model calculate authoritative tax amounts.
- Clearly label results as estimates and allow users to correct their income information.

## Frontend

Create a tax overview showing:
- Gross income.
- Deductions.
- Taxable income.
- Estimated tax.
- Tax already paid.
- Remaining estimated liability.
- Old versus new regime comparison.

## Completion criteria
Tax calculations match independently calculated test cases for the selected financial year.

STOP and report Stage 10 completion.

---

# STAGE 11 — FINANCIAL OPTIMISATION ENGINE

## Objective
Use the Digital Twin, ML predictions and tax information to identify financially useful actions.

This is the main decision-making component of Fiscally.

## Features

1. Expense optimisation:
   - Identify unnecessary spending.
   - Find categories with unusual increases.
   - Identify potential monthly savings.

2. Debt optimisation:
   - Identify high-interest debt.
   - Compare repayment priorities.
   - Estimate interest savings.
   - Compare debt repayment strategies.

3. Savings optimisation:
   - Suggest suitable emergency fund targets.
   - Calculate monthly savings requirements.
   - Identify available unreserved cash.

4. Investment allocation analysis:
   - Identify concentration and diversification issues.
   - Compare current asset allocation against user-defined goals.
   - Highlight liquidity and risk mismatches.

5. Tax optimisation:
   - Compare available tax regimes.
   - Identify potentially eligible deductions.
   - Estimate possible tax savings.

## Implementation

Use:
- Existing Digital Twin metrics.
- Stage 7 classification.
- Stage 8 forecasts.
- Stage 9 behavioural clusters.
- Stage 10 tax calculations.

Use deterministic financial calculations and explainable rules.

Do not automatically trade, transfer money or make investments.

Do not present speculative investment returns as guaranteed.

## Frontend

Create a financial recommendations section with:
- Recommendation title.
- Reason.
- Expected financial impact.
- Priority.
- Supporting financial figures.
- Potential risks.
- Suggested next action.

## Completion criteria
Recommendations are generated from the user's actual portfolio and have traceable calculation logic.

STOP and report Stage 11 completion.

---

# STAGE 12 — ACTION PLAN AND APPROVAL ENGINE

## Objective
Convert financial recommendations into actionable plans that users can review and manage.

## Features

- Create an action plan from a recommendation.
- Set financial targets.
- Set deadlines.
- Break actions into tasks.
- Track task completion.
- Record user decisions.
- Approve or reject recommendations.
- Allow users to edit proposed amounts and deadlines.
- Maintain an action history.

Example:

Recommendation: Build emergency savings.

Target: ₹60,000.

Monthly contribution: ₹5,000.

Duration: 12 months.

Tasks:
1. Set monthly savings target.
2. Record monthly contributions.
3. Review progress.
4. Update target when circumstances change.

## Backend
Persist action plans, tasks, approvals and progress in PostgreSQL.

Every action must belong to the authenticated user.

## Frontend
Create an Action Plans page with:
- Active plans.
- Pending approvals.
- Completed plans.
- Rejected plans.
- Progress indicators.
- Task management.

No actual bank transfers or external financial transactions.

## Completion criteria
Users can create, edit, approve, reject and track action plans.

STOP and report Stage 12 completion.

---

# STAGE 13 — OUTCOME VERIFICATION AND FEEDBACK LOOP

## Objective
Determine whether financial recommendations and action plans actually produced the intended results.

## Features

1. Record the financial position before an action.
2. Track the user's actual financial changes.
3. Compare expected and actual results.
4. Calculate the difference.
5. Determine whether the target was achieved.
6. Record reasons for unsuccessful actions.
7. Update recommendation effectiveness statistics.

Example:

Expected monthly savings: ₹5,000.

Actual monthly savings: ₹4,000.

Difference: -₹1,000.

Outcome: Partially achieved.

## Implementation
- Use actual financial transactions and snapshots.
- Do not assume a recommendation caused a change merely because the change happened afterward.
- Maintain historical verification records.
- Use deterministic calculations.
- Feed verified outcomes into future recommendation prioritisation.

## Frontend
Display:
- Expected versus actual results.
- Goal achievement.
- Financial improvement.
- Missed targets.
- Historical performance.

## Completion criteria
The system can verify action outcomes using actual financial records.

STOP and report Stage 13 completion.

---

# STAGE 14 — GENERATIVE AI FINANCIAL ASSISTANT

## Objective
Build a genuinely useful AI assistant that understands the user's actual financial position and answers natural-language financial questions.

## AI PROVIDER

Use GROQ API.

Store the API key securely in the backend environment:

GROQ_API_KEY=

Never expose the API key in React or browser requests.

## MODEL SELECTION

Do not permanently hardcode a single Groq model.

Implement a configurable model registry with a small list of preferred models.

Initial candidates to evaluate against Groq's current supported model list:

- openai/gpt-oss-120b
- openai/gpt-oss-20b
- qwen/qwen3.8-27b
- llama-3.3-70b-versatile
- llama-3.1-8b-instant

These are candidates, not permanent dependencies.

Implementation requirements:
1. Retrieve available models through Groq's models API.
2. Filter out unavailable, deprecated or unsuitable models.
3. Maintain a configurable preferred-model list.
4. Select the best available model for the assistant.
5. Provide a fallback model if the preferred model becomes unavailable.
6. Allow model configuration through environment variables or backend settings.
7. Never assume preview models will remain available.
8. Handle API errors, rate limits and timeouts.

Use the official Groq API documentation:
https://console.groq.com/docs/models

## FINANCIAL CONTEXT INTEGRATION

The assistant must receive the authenticated user's actual financial information.

Provide a controlled financial context containing:
- Current net worth.
- Bank balances.
- Income.
- Expenses.
- Investments.
- Liabilities.
- Financial goals.
- Monthly savings.
- Financial forecasts.
- Financial risk classification.
- Tax information.
- Recommendations and action plans.

Retrieve only the information needed for the user's question.

Never use another user's financial data.

## NATURAL LANGUAGE QUERIES

The assistant should answer questions such as:

- How much money did I spend this month?
- Why has my expenditure increased?
- How much can I save every month?
- Can I afford a ₹50,000 purchase?
- Which debt should I repay first?
- How much emergency savings do I need?
- Am I on track to reach my financial goal?
- What should I improve in my portfolio?
- Compare my financial position over the last three months.

## FUNCTION CALLING

Allow the AI assistant to call approved backend financial tools for:
- Reading financial summaries.
- Retrieving transaction aggregates.
- Retrieving goal progress.
- Reading forecasts.
- Retrieving recommendations.
- Reading tax estimates.

Financial calculations must come from backend services, not invented by the LLM.

Require explicit user approval before any action that changes financial records.

## CHAT EXPERIENCE

Implement:
- Conversational interface.
- Conversation history.
- Context-aware follow-up questions.
- Loading indicators.
- Error handling.
- Source figures supporting financial answers.
- Clear explanations.

The assistant should say when information is unavailable rather than fabricate financial figures.

## COMPLETION CRITERIA

The assistant answers natural-language questions using the actual logged-in user's portfolio and can explain its answers with supporting financial data.

STOP and report Stage 14 completion.

---

# STAGE 15 — AZURE DEPLOYMENT AND CI/CD

## Objective
Deploy Fiscally so that it can be accessed outside the development machine.

## Features

1. Deploy FastAPI backend.
2. Deploy React frontend.
3. Connect to existing Supabase PostgreSQL.
4. Configure production environment variables.
5. Configure GROQ_API_KEY securely.
6. Configure CORS and HTTPS.
7. Configure health checks.
8. Configure application logging.
9. Set up GitHub-based CI/CD.
10. Configure database migrations for deployment.

## Azure services

Evaluate a simple architecture using:
- Azure App Service for FastAPI.
- Azure Static Web Apps for React, or an equivalent simple hosting option.

Choose the least complicated architecture that meets project requirements.

Do not introduce Kubernetes or unnecessary microservices.

## Completion criteria
The deployed application supports registration, login, financial CRUD, ML features and AI assistant functionality.

STOP and report Stage 15 completion.

---

# STAGE 16 — FINAL INTEGRATION, TESTING AND PRESENTATION

## Objective
Ensure all stages work together and prepare Fiscally for the final project demonstration.

## Functional testing

Verify:

1. Registration and authentication.
2. Financial account management.
3. Transaction management.
4. Document upload and import.
5. PySpark data cleaning and transformation.
6. Financial Digital Twin calculations.
7. ML classification.
8. Financial forecasting.
9. Financial clustering.
10. Tax calculation.
11. Financial optimisation.
12. Action plans and approvals.
13. Outcome verification.
14. Groq AI financial assistant.
15. Deployment.

## Financial correctness

Use a controlled test portfolio with known expected results.

Verify:
- Net worth.
- Monthly surplus.
- Savings rate.
- Debt calculations.
- Tax calculations.
- Forecast accuracy.
- Recommendation calculations.
- Outcome verification.

## Security

Verify:
- User isolation.
- API authentication.
- No exposed API keys.
- No unauthorised financial data access.
- Secure database access.
- Correct error handling.

## Final presentation

Prepare a simple demonstration sequence showing:

1. User logs in.
2. Uploads a financial document.
3. Data is cleaned using PySpark.
4. Financial Digital Twin updates.
5. ML models generate insights.
6. Tax engine calculates estimated liability.
7. Optimisation engine suggests improvements.
8. User creates an action plan.
9. AI assistant answers a question about the actual portfolio.
10. Show the application deployed online.

Provide a concise architecture diagram and a demonstration guide.

STOP and report Stage 16 completion.

---

# STRICT IMPLEMENTATION RULES

1. Complete only the currently authorised stage.
2. Never proceed to the next stage without my approval.
3. Inspect existing code before modifying it.
4. Reuse existing working services and database tables.
5. Do not recreate existing functionality.
6. Do not introduce Airflow.
7. Do not introduce unnecessary Docker containers or microservices.
8. Do not hardcode financial values or AI responses.
9. Never expose API keys.
10. Maintain user-level financial data isolation.
11. Use actual database information, not permanent synthetic placeholders.
12. Add tests for every important financial calculation.
13. Preserve Python 3.11 compatibility.
14. Keep the UI consistent with the existing Fiscally design.
15. Make all interactive controls visibly interactive with hover and focus states.
16. Update PROGRESS.md after every completed stage.

# REQUIRED REPORT AFTER EVERY STAGE

After completing each stage, provide:

1. Stage number and name.
2. Features implemented.
3. Files created or modified.
4. Database changes, if any.
5. Tests executed and their results.
6. Actual working functionality.
7. Failed or incomplete functionality.
8. Any manual configuration required from me.
9. How I can test the completed stage.

Give an overall project completion percentage.

Then STOP and explicitly ask for my approval to proceed to the next stage.

Do not begin the next stage until I approve it.

# STARTING INSTRUCTION

First inspect the current repository, PROGRESS.md and the existing implementation of Stages 1–6.

Do not modify anything during this inspection.

Provide a concise assessment of the current state and identify the exact starting point for Stage 7.

Wait for my approval before implementing Stage 7.