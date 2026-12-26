# Fiscally — Stage 3, Checkpoint E: Import Review, Reconciliation & Database Loading

## 1. Swagger Testing Workflow

Start the FastAPI backend and open `http://localhost:8000/docs`:

1. **Authenticate**: `POST /api/v1/auth/login` -> click **Authorize** and paste the Bearer access token.
2. **Inspect Review Batch**: `GET /api/v1/imports/{import_id}/review`
   - View `raw_payload`, `transformed_payload`, `user_corrections`, `effective_payload`, `validation_status`, `validation_errors`, and `reconciliation_matches` against existing PostgreSQL transactions.
3. **Correct Invalid / Ambiguous Fields & Assign Accounts**:
   - `PATCH /api/v1/imports/{import_id}/records/{record_id}/correct`
   - Preserves `raw_payload` and `transformed_payload` unchanged while storing edits in `user_corrections`, revalidating the record, recalculating batch counts, and incrementing `review_version`.
4. **Resolve Duplicates & Cross-Document Matches**:
   - `POST /api/v1/imports/{import_id}/records/{record_id}/resolve-duplicate`
   - Supports `keep_separate`, `link_existing` (creates a `DocumentTransactionLink` without duplicating the transaction), `skip_duplicate`, and `merge_transfer`.
5. **Approve / Exclude Records**:
   - Individual: `POST /api/v1/imports/{import_id}/records/{record_id}/decide`
   - Bulk: `POST /api/v1/imports/{import_id}/records/bulk-decide`
   - Records with unresolved blocking errors or missing required `account_id` cannot be approved.
6. **Generate Import Preview**:
   - `GET /api/v1/imports/{import_id}/preview`
   - Shows `selected_for_import`, `excluded_or_skipped`, `matched_existing`, `unresolved_records`, `expected_financial_impact`, and `review_version`.
7. **Approve & Load Atomically**:
   - `POST /api/v1/imports/{import_id}/approve` with `expected_review_version` and `idempotency_key`.
   - Rejects stale `review_version` with `409 Conflict`, executes all writes inside one database transaction, recalculates the Financial Digital Twin state, and records `verification_status` (`verified` vs `discrepancy_detected`) in `import_approval_audits`.
8. **Inspect Audit Trail & Reverse Safely**:
   - `GET /api/v1/imports/{import_id}/audits`
   - `GET /api/v1/imports/{import_id}/applied-records`
   - `POST /api/v1/imports/{import_id}/reverse` (blocks with `409 Conflict` if created transactions were subsequently edited or archived).

## 2. Unresolved Mapping Limitations

- **Tax documents & payslip summary rows**: Without an explicit `target_income_source_id` or matching bank credit, tax/payslip evidence rows are preserved as `document_evidence` / `tax_evidence` / `payslip_evidence` in staging and audit tables rather than being forced into `transactions`.
- **Investment holdings & loan balance rows**: Require explicit `target_asset_id` (`valuation_only=true`) or `target_liability_id` (`balance_only=true`) mapping before creating `AssetValuation` or `LiabilityBalanceSnapshot` records; unmapped rows remain in staging.
