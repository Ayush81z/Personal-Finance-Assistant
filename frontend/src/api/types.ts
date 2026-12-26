export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AuthUserResponse {
  id: string;
  full_name: string;
  email: string;
  employment_type: string;
  tax_residence: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUserResponse;
}

export interface MessageResponse {
  message: string;
}

export interface UserProfileResponse {
  id: string;
  full_name: string;
  email: string;
  date_of_birth: string | null;
  employment_type: string;
  tax_residence: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserProfileUpdateRequest {
  full_name?: string;
  date_of_birth?: string | null;
  employment_type?:
    | 'salaried'
    | 'self_employed'
    | 'freelance'
    | 'business_owner'
    | 'salaried_and_freelance';
  tax_residence?: string;
}

export interface UserPreferenceResponse {
  id: string;
  user_id: string;
  preferred_financial_year: string;
  currency: string;
  minimum_cash_reserve: string;
  emergency_fund_months: number;
  notification_preferences: Record<string, unknown>;
  ai_context_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserPreferenceUpdateRequest {
  preferred_financial_year?: string;
  currency?: 'INR' | 'USD' | 'EUR';
  minimum_cash_reserve?: string;
  emergency_fund_months?: number;
  notification_preferences?: Record<string, unknown>;
  ai_context_enabled?: boolean;
}

export type BackendAccountType =
  | 'checking'
  | 'current'
  | 'savings'
  | 'cash'
  | 'tax_reserve'
  | 'investment'
  | 'credit_card'
  | 'loan';

export type BackendTransactionType =
  | 'income'
  | 'essential_expense'
  | 'discretionary_expense'
  | 'recurring_commitment'
  | 'internal_transfer'
  | 'investment_allocation'
  | 'investment_withdrawal'
  | 'credit_card_repayment'
  | 'debt_repayment'
  | 'refund';

export interface AccountResponse {
  id: string;
  user_id: string;
  account_name: string;
  institution_name: string;
  account_type: BackendAccountType;
  masked_account_number: string;
  currency: 'INR' | 'USD' | 'EUR';
  status: string;
  recorded_balance: string | null;
  recorded_balance_date: string | null;
  recorded_balance_provenance: string | null;
  calculated_balance: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AccountCreateRequest {
  account_name: string;
  institution_name: string;
  account_type: BackendAccountType;
  masked_account_number: string;
  currency?: 'INR' | 'USD' | 'EUR';
  opening_balance?: string;
  opening_balance_date?: string;
}

export interface AccountUpdateRequest {
  account_name?: string;
  institution_name?: string;
  account_type?: BackendAccountType;
  masked_account_number?: string;
}

export interface BalanceSnapshotResponse {
  id: string;
  account_id: string;
  balance: string;
  balance_date: string;
  document_id: string | null;
  provenance: string;
  created_at: string;
}

export interface BalanceSnapshotCreateRequest {
  balance: string;
  balance_date: string;
  document_id?: string | null;
}

export interface CategoryResponse {
  id: string;
  user_id: string | null;
  name: string;
  category_type: BackendTransactionType;
  parent_category_id: string | null;
  is_system: boolean;
  archived_at: string | null;
}

export interface CategoryCreateRequest {
  name: string;
  category_type: BackendTransactionType;
  parent_category_id?: string | null;
}

export interface TransactionResponse {
  id: string;
  user_id: string;
  account_id: string;
  category_id: string | null;
  transaction_date: string;
  description: string;
  amount: string;
  direction: 'credit' | 'debit';
  transaction_type: BackendTransactionType;
  principal_amount: string | null;
  interest_amount: string | null;
  external_reference: string | null;
  transfer_group_id: string | null;
  source_id: string | null;
  import_id: string | null;
  document_id: string | null;
  provenance: string;
  verification_status: string;
  notes: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TransactionCreateRequest {
  account_id: string;
  category_id?: string | null;
  transaction_date: string;
  description: string;
  amount: string;
  direction: 'credit' | 'debit';
  transaction_type: BackendTransactionType;
  principal_amount?: string | null;
  interest_amount?: string | null;
  external_reference?: string | null;
  notes?: string | null;
  idempotency_key?: string | null;
}

export interface TransactionUpdateRequest {
  category_id?: string | null;
  transaction_date?: string;
  description?: string;
  amount?: string;
  direction?: 'credit' | 'debit';
  transaction_type?: BackendTransactionType;
  principal_amount?: string | null;
  interest_amount?: string | null;
  notes?: string | null;
}

export interface TransferCreateRequest {
  source_account_id: string;
  destination_account_id: string;
  transfer_date: string;
  amount: string;
  description?: string;
  notes?: string | null;
  idempotency_key?: string | null;
}

export interface TransferResponse {
  transfer_group_id: string;
  debit_transaction: TransactionResponse;
  credit_transaction: TransactionResponse;
}

export interface TransactionSummaryResponse {
  received_income: string;
  consumption_expenditure: string;
  interest_expenditure: string;
  investment_contributions: string;
  investment_withdrawals: string;
  credit_card_repayments: string;
  debt_principal_repayments: string;
  internal_transfers: string;
  refunds: string;
  net_cash_movement: string;
  transaction_count: number;
}

export interface IncomeSourceResponse {
  id: string;
  user_id: string;
  account_id: string | null;
  source_name: string;
  income_type: 'employment' | 'freelance' | 'business' | 'rental' | 'investment' | 'other';
  expected_gross_amount: string;
  expected_net_amount: string;
  expected_tds: string;
  payment_frequency: 'monthly' | 'quarterly' | 'irregular' | 'annual';
  next_payment_date: string | null;
  status: 'active' | 'inactive' | 'archived';
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface IncomeSourceCreateRequest {
  account_id?: string | null;
  source_name: string;
  income_type: 'employment' | 'freelance' | 'business' | 'rental' | 'investment' | 'other';
  expected_gross_amount: string;
  expected_net_amount: string;
  expected_tds?: string;
  payment_frequency: 'monthly' | 'quarterly' | 'irregular' | 'annual';
  next_payment_date?: string | null;
}

export interface IncomeSourceUpdateRequest extends Partial<IncomeSourceCreateRequest> {
  status?: 'active' | 'inactive' | 'archived';
}

export interface CommitmentResponse {
  id: string;
  user_id: string;
  account_id: string | null;
  commitment_name: string;
  commitment_type: string;
  amount: string;
  frequency: 'monthly' | 'quarterly' | 'annual';
  next_due_date: string;
  start_date: string;
  end_date: string | null;
  is_mandatory: boolean;
  status: 'active' | 'paused' | 'archived';
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CommitmentCreateRequest {
  account_id?: string | null;
  commitment_name: string;
  commitment_type: string;
  amount: string;
  frequency: 'monthly' | 'quarterly' | 'annual';
  next_due_date: string;
  start_date?: string;
  end_date?: string | null;
  is_mandatory?: boolean;
}

export interface CommitmentUpdateRequest extends Partial<CommitmentCreateRequest> {
  status?: 'active' | 'paused' | 'archived';
}

export interface AssetResponse {
  id: string;
  user_id: string;
  linked_account_id: string | null;
  asset_name: string;
  asset_type: string;
  acquisition_value: string;
  acquisition_date: string | null;
  ownership_percentage: string;
  valuation_method: string;
  status: string;
  current_gross_valuation: string | null;
  current_effective_value: string | null;
  latest_valuation_date: string | null;
  latest_valuation_provenance: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssetCreateRequest {
  linked_account_id?: string | null;
  asset_name: string;
  asset_type: string;
  acquisition_value: string;
  acquisition_date?: string | null;
  ownership_percentage?: string;
  valuation_method?: string;
  initial_estimated_value?: string;
  initial_valuation_date?: string;
}

export interface AssetUpdateRequest extends Partial<AssetCreateRequest> {}

export interface AssetValuationResponse {
  id: string;
  asset_id: string;
  estimated_value: string;
  valuation_date: string;
  provenance: string;
  document_id: string | null;
  created_at: string;
}

export interface LiabilityResponse {
  id: string;
  user_id: string;
  linked_account_id: string | null;
  liability_name: string;
  liability_type: string;
  lender: string;
  original_principal: string;
  interest_rate: string;
  emi_amount: string | null;
  start_date: string | null;
  maturity_date: string | null;
  next_payment_date: string | null;
  status: string;
  current_outstanding_principal: string | null;
  latest_balance_date: string | null;
  latest_balance_provenance: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LiabilityCreateRequest {
  linked_account_id?: string | null;
  liability_name: string;
  liability_type: string;
  lender: string;
  original_principal: string;
  interest_rate?: string;
  emi_amount?: string | null;
  start_date?: string | null;
  maturity_date?: string | null;
  next_payment_date?: string | null;
  initial_outstanding_principal?: string;
  initial_balance_date?: string;
}

export interface LiabilityUpdateRequest extends Partial<LiabilityCreateRequest> {
  status?: 'active' | 'closed' | 'archived';
}

export interface LiabilityBalanceResponse {
  id: string;
  liability_id: string;
  outstanding_principal: string;
  balance_date: string;
  document_id: string | null;
  provenance: string;
  created_at: string;
}

export interface GoalResponse {
  id: string;
  user_id: string;
  goal_name: string;
  target_amount: string;
  target_date: string;
  priority: 'high' | 'medium' | 'low';
  status: string;
  funded_amount: string;
  remaining_amount: string;
  completion_percentage: string;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface GoalCreateRequest {
  goal_name: string;
  target_amount: string;
  target_date: string;
  priority?: 'high' | 'medium' | 'low';
}

export interface GoalUpdateRequest extends Partial<GoalCreateRequest> {
  status?: 'active' | 'completed' | 'archived';
}

export interface GoalAllocationResponse {
  id: string;
  goal_id: string;
  account_id: string;
  allocated_amount: string;
  allocation_date: string;
  transaction_id: string | null;
  created_at: string;
}

export interface GoalAllocationCreateRequest {
  account_id: string;
  allocated_amount: string;
  allocation_date: string;
  transaction_id?: string | null;
}

export interface DocumentResponse {
  id: string;
  user_id: string;
  original_filename: string;
  document_type: string;
  mime_type: string | null;
  file_size: number;
  file_checksum: string | null;
  storage_reference: string | null;
  period_start: string | null;
  period_end: string | null;
  verification_status: string;
  uploaded_at: string;
  archived_at: string | null;
}

export interface DocumentUpdateRequest {
  original_filename?: string;
  document_type?: string;
  period_start?: string | null;
  period_end?: string | null;
}

export type BackendRecordLinkType =
  | 'transaction'
  | 'income_source'
  | 'commitment'
  | 'asset'
  | 'liability'
  | 'goal';

export interface DocumentLinkResponse {
  id: string;
  document_id: string;
  record_type: BackendRecordLinkType;
  record_id: string;
  created_at: string;
}

export interface DataSourceResponse {
  id: string;
  user_id: string;
  source_name: string;
  source_type: string;
  linked_account_id: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface DataSourceCreateRequest {
  source_name: string;
  source_type: string;
  linked_account_id?: string | null;
}

export interface DataSourceUpdateRequest extends Partial<DataSourceCreateRequest> {}

export interface ImportBatchResponse {
  id: string;
  user_id: string;
  source_id: string | null;
  document_id: string | null;
  import_type?: string;
  processing_status: string;
  airflow_dag_run_id?: string | null;
  dispatch_status?: string;
  review_version?: number;
  total_records: number;
  accepted_records: number;
  duplicate_records: number;
  rejected_records: number;
  review_required_records: number;
  started_at: string;
  completed_at: string | null;
  approved_at?: string | null;
  reversed_at?: string | null;
  error_summary: string | null;
}

export interface DocumentUploadResponse {
  document_id: string;
  import_batch_id: string | null;
  original_filename: string;
  file_size: number;
  document_category: string;
  mime_type: string;
  file_extension: string;
  file_checksum: string;
  processing_status: string;
  verification_status: string;
  uploaded_at: string;
  is_duplicate: boolean;
}

export interface DocumentStatusResponse {
  document_id: string;
  processing_status: string;
  verification_status: string;
  is_archived: boolean;
  latest_import_batch_id: string | null;
  latest_import_status: string | null;
  uploaded_at: string;
}

export interface ReconciliationMatchHint {
  transaction_id: string;
  match_type: string;
  confidence: string;
  description: string;
  transaction_date: string;
  amount: string;
  direction: string;
  account_id: string;
}

export interface ImportRecordReviewItem {
  id: string;
  import_id: string;
  source_row_number: number;
  raw_payload: Record<string, unknown>;
  transformed_payload: Record<string, unknown> | null;
  user_corrections: Record<string, unknown> | null;
  effective_payload: Record<string, unknown>;
  record_fingerprint: string;
  validation_status: 'accepted' | 'duplicate' | 'rejected' | 'review_required';
  validation_errors: { codes?: string[] } | null;
  matched_transaction_id: string | null;
  assigned_account_id: string | null;
  assigned_category_id: string | null;
  review_decision: 'pending' | 'approved' | 'excluded' | 'matched_existing' | 'loaded' | 'reversed';
  duplicate_resolution: 'keep_separate' | 'link_existing' | 'skip_duplicate' | 'merge_transfer' | null;
  loaded_record_type: string | null;
  loaded_record_id: string | null;
  review_notes: string | null;
  reconciliation_matches: ReconciliationMatchHint[];
}

export interface ImportBatchReviewDetail {
  id: string;
  user_id: string;
  document_id: string | null;
  document_type: string | null;
  original_filename: string | null;
  processing_status: string;
  review_version: number;
  total_records: number;
  accepted_records: number;
  duplicate_records: number;
  rejected_records: number;
  review_required_records: number;
  reconciliation_status: string;
  reconciliation_results: Record<string, unknown>;
  approved_at: string | null;
  reversed_at: string | null;
  records: ImportRecordReviewItem[];
}

export interface ImportPreviewItem {
  import_record_id: string;
  source_row_number: number;
  action: string;
  target_type: string;
  description: string | null;
  amount: string | null;
  direction: string | null;
  account_id: string | null;
  matched_transaction_id: string | null;
  notes: string | null;
}

export interface ImportPreviewResponse {
  import_batch_id: string;
  review_version: number;
  document_type: string | null;
  can_approve: boolean;
  blocking_reasons: string[];
  selected_for_import: ImportPreviewItem[];
  excluded_or_skipped: ImportPreviewItem[];
  matched_existing: ImportPreviewItem[];
  unresolved_records: ImportPreviewItem[];
  expected_financial_impact: Record<string, string | number>;
  remaining_reconciliation_differences: Record<string, unknown>;
}

export interface ImportApprovalResponse {
  import_batch_id: string;
  audit_id: string;
  processing_status: string;
  review_version: number;
  created_records_count: number;
  linked_evidence_count: number;
  expected_impact: Record<string, unknown>;
  actual_impact: Record<string, unknown>;
  verification_status: 'verified' | 'discrepancy_detected' | 'not_applicable';
  verification_report: Record<string, unknown>;
  approved_at: string;
}

export interface ImportReversalResponse {
  import_batch_id: string;
  audit_id: string;
  processing_status: string;
  reversed_records_count: number;
  unlinked_evidence_count: number;
  reversed_at: string;
}

export interface ImportAuditEntryResponse {
  id: string;
  import_batch_id: string;
  review_version: number;
  action: 'approved' | 'reversed';
  expected_impact: Record<string, unknown>;
  actual_impact: Record<string, unknown>;
  verification_status: string;
  verification_report: Record<string, unknown>;
  created_at: string;
}

export interface PipelineStatusResponse {
  import_batch_id: string;
  document_id: string | null;
  processing_status: string;
  dispatch_status: string;
  airflow_dag_run_id: string | null;
  airflow: {
    available: boolean;
    dag_run_id?: string;
    state: string | null;
    start_date?: string | null;
    end_date?: string | null;
    tasks: Array<{
      task_id: string;
      state: string | null;
      try_number?: number;
      duration?: number | null;
      start_date?: string | null;
      end_date?: string | null;
    }>;
  };
  latest_etl_run: {
    id: string;
    processing_status: string;
    input_record_count: number;
    accepted_count: number;
    duplicate_count: number;
    review_required_count: number;
    rejected_count: number;
    reconciliation_status: string;
    reconciliation_results: Record<string, unknown>;
    validation_failures: Array<Record<string, unknown>>;
    duration_ms: number;
    error_summary: string | null;
    started_at: string;
    completed_at: string | null;
  } | null;
  artifacts: {
    bronze: boolean;
    silver: boolean;
    quarantine: boolean;
    reconciliation: boolean;
  };
  dashboards: {
    airflow_url: string;
    spark_history_url: string;
  };
}

export interface ImportRecordResponse {
  id: string;
  import_id: string;
  source_row_number: number;
  raw_payload: Record<string, unknown>;
  transformed_payload: Record<string, unknown> | null;
  record_fingerprint: string;
  validation_status: string;
  validation_errors: Record<string, unknown> | null;
  matched_transaction_id: string | null;
  created_at: string;
}

export interface OverviewSummaryResponse {
  recorded_net_worth: string | null;
  recorded_total_assets: string;
  recorded_total_liabilities: string;
  available_cash: string;
  reserved_cash: string;
  period_start: string;
  period_end: string;
  period_received_income: string;
  period_consumption_expenditure: string;
  period_savings: string;
  upcoming_commitments_count: number;
  upcoming_commitments_total: string;
  active_goals_count: number;
  average_goal_completion_percentage: string;
  data_coverage_notes: string[];
  as_of: string;
}

export interface CategoryBreakdownItem {
  category_id: string | null;
  category_name: string;
  transaction_type: string;
  total_amount: string;
}

export interface CashflowPeriodPoint {
  period: string;
  received_income: string;
  consumption_expenditure: string;
  net_cash_movement: string;
}

export interface CashflowSummaryResponse {
  start_date: string;
  end_date: string;
  received_income: string;
  consumption_expenditure: string;
  interest_expenditure: string;
  investment_contributions: string;
  debt_principal_repayments: string;
  internal_transfers: string;
  net_cash_movement: string;
  savings_amount: string;
  savings_rate: string | null;
  savings_definition: string;
  category_breakdown: CategoryBreakdownItem[];
  series: CashflowPeriodPoint[];
}

export interface FinancialTwinStateResponse {
  accounts: AccountResponse[];
  assets: AssetResponse[];
  liabilities: LiabilityResponse[];
  income_sources: IncomeSourceResponse[];
  recurring_commitments: CommitmentResponse[];
  goals: GoalResponse[];
  recorded_total_assets: string;
  recorded_total_liabilities: string;
  recorded_net_worth: string;
  available_cash: string;
  reserved_cash: string;
  data_coverage_notes: string[];
  missing_or_stale_info: string[];
  as_of: string;
}

export interface NetWorthSnapshotItem {
  id: string;
  snapshot_date: string;
  financial_period: string;
  total_assets: string;
  total_liabilities: string;
  net_worth: string;
  available_cash: string;
  recorded_income: string;
  recorded_expenditure: string;
  calculation_version: string;
  data_coverage: string;
  created_at: string;
}

export interface NetWorthHistoryResponse {
  snapshots: NetWorthSnapshotItem[];
  missing_periods_note: string;
}

export interface ForecastValueItem {
  id: string;
  forecast_date: string;
  predicted_value: string;
  lower_bound: string;
  upper_bound: string;
}

export interface ForecastRunResponse {
  id: string;
  user_id: string;
  forecast_type: string;
  forecast_horizon: number;
  model_version: string;
  input_snapshot_id: string | null;
  execution_status: string;
  generated_at: string;
  provenance: string;
  values: ForecastValueItem[];
}

export interface TaxAssessmentResponse {
  id: string;
  user_id: string;
  financial_year: string;
  tax_regime: string;
  gross_income: string;
  eligible_deductions: string;
  taxable_income: string;
  estimated_tax: string;
  recorded_tds: string;
  advance_tax_paid: string;
  rule_version: string;
  calculation_status: string;
  calculated_at: string;
}

export interface TaxReserveResponse {
  id: string;
  user_id: string;
  financial_year: string;
  target_amount: string;
  funded_amount: string;
  remaining_shortfall: string;
  target_date: string;
  status: string;
}

export interface ScenarioStrategyItem {
  id: string;
  strategy_name: string;
  proposed_changes: Record<string, unknown>;
  projected_outcomes: Record<string, unknown>;
  constraints: Record<string, unknown>;
  feasibility_status: string;
}

export interface FinancialScenarioResponse {
  id: string;
  user_id: string;
  scenario_name: string;
  baseline_snapshot_id: string | null;
  assumptions: Record<string, unknown>;
  objective: string;
  status: string;
  provenance: string;
  created_at: string;
  updated_at: string;
  strategies: ScenarioStrategyItem[];
}

export interface ActionTaskItem {
  id: string;
  task_description: string;
  target_amount: string | null;
  due_date: string | null;
  completion_status: string;
  verification_status: string;
  completed_at: string | null;
  verified_at: string | null;
}

export interface ActionPlanResponse {
  id: string;
  user_id: string;
  strategy_id: string | null;
  objective: string;
  expected_outcome: string;
  approval_status: string;
  execution_status: string;
  approved_at: string | null;
  target_date: string | null;
  created_at: string;
  tasks: ActionTaskItem[];
}

export interface FinancialReportResponse {
  id: string;
  user_id: string;
  report_name: string;
  report_type: string;
  period_start: string;
  period_end: string;
  selected_sections: string[];
  financial_snapshot_id: string | null;
  generated_content: Record<string, unknown> | null;
  generation_status: string;
  created_at: string;
}

export interface GeneratedContentResponse {
  id: string;
  user_id: string;
  content_type: string;
  title: string;
  user_instructions: string | null;
  financial_context: Record<string, unknown> | null;
  generated_text: string | null;
  prompt_version: string;
  created_at: string;
  updated_at: string;
}
