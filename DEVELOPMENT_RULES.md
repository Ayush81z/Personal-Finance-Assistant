# Fiscally — Development Rules

## 1. Incremental Development Methodology

Work proceeds strictly in independently testable stages. **Only implement the stage explicitly requested.**

### Before Modifying Code
1. Inspect the repository and understand existing functionality.
2. Identify all affected files.
3. Present a clear implementation plan before making changes.

### During Development
1. Preserve all previously approved functionality.
2. Maintain strict architectural boundaries (no LLM-centric shortcuts, no ML for deterministic tax math).
3. Avoid unnecessary dependencies and speculative future code.
4. Follow `DESIGN_SYSTEM.md` for all UI work.
5. Do not silently alter the approved technology stack.

### After Each Stage
1. Run relevant automated tests and linters/typechecks.
2. Verify implemented functionality (and visually inspect UI where applicable).
3. Report:
   - Modified/created files
   - Actual observed test and check results
   - Remaining limitations or open items
4. Stop and wait for user approval before proceeding to the next stage.

## 2. Engineering & Financial Integrity Rules

- **Monetary Precision**: Use Python `Decimal` in backend/domain logic and `NUMERIC` in PostgreSQL. Never use binary floating-point (`float`) for authoritative monetary calculations.
- **No Fabricated Results**: Never fabricate ML model metrics, test results, or distributed processing benchmarks. Document every ML model with problem definition, dataset, feature engineering, training/evaluation methodology, baseline comparison, limitations, and actual measured results.
- **Tax Rule Verification**: Verify Indian tax rules against authoritative Indian Taxation Office sources before implementation. Clearly flag unsupported tax scenarios.
- **Security**:
  - Never expose service-role keys, database credentials, or LLM API keys to the frontend.
  - Enforce per-user data isolation (RLS + server-side checks).
  - Treat imported documents and user-entered descriptions as untrusted data (prompt injection resistance).
- **No Real Execution**: Use synthetic data and simulated execution integrations. Never connect to real bank accounts, execute real transactions, or submit real tax returns.
- **Cloud Discipline**: Do not provision paid Azure resources without explicit user approval.

## 3. Code Quality & Documentation Standards

- Preserve existing comments and docstrings unless they are directly invalidated by a change.
- Keep functions small, single-purpose, and cleanly typed (TypeScript strict mode on frontend; Pydantic & type hints on backend).
- Keep `PROGRESS.md` and relevant documentation updated at the end of each completed stage.
