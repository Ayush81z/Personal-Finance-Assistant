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
  verification_status?: 'needs_review' | 'verified' | 'corrected';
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
  verification_status?: 'needs_review' | 'verified' | 'corrected';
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

export interface SimplePreviewRecord {
  sequence_number: number;
  transaction_date: string | null;
  description: string;
  amount: string | null;
  direction: string | null;
  transaction_type: string;
  status: 'valid' | 'duplicate' | 'invalid';
  skip_reason: string | null;
}

export interface SimpleImportPreviewResponse {
  document_id: string;
  import_batch_id: string | null;
  original_filename: string;
  document_category: string;
  account_id: string | null;
  extraction_method: string;
  total_extracted: number;
  valid_count: number;
  duplicate_count: number;
  invalid_count: number;
  can_import: boolean;
  records: SimplePreviewRecord[];
}

export interface SimpleImportConfirmResponse {
  document_id: string;
  import_batch_id: string | null;
  imported_count: number;
  skipped_duplicates: number;
  skipped_invalid: number;
  processing_status: string;
}

export interface MonthlyAnalyticsResponse {
  id: string;
  user_id: string;
  month_key: string;
  total_income: string;
  total_expenditure: string;
  net_savings: string;
  savings_rate: string;
  transaction_count: number;
  top_category: string | null;
  category_breakdown: Record<string, string>;
  ml_features: Record<string, string | number | null>;
  computed_at: string;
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

export interface TwinAssetAllocationItem {
  category: string;
  amount: string;
  percentage: string;
  liquidity: 'liquid' | 'illiquid';
}

export interface TwinHealthIndicator {
  key: string;
  label: string;
  value: string | null;
  unit: 'currency' | 'percent' | 'months' | 'ratio';
  status: 'good' | 'moderate' | 'attention' | 'unavailable';
  unavailable_reason: string | null;
  explanation: string;
}

export interface TwinMonthlyCashflowSummary {
  period_start: string;
  period_end: string;
  actual_income: string | null;
  expected_income: string;
  actual_expenditure: string | null;
  essential_expenses: string | null;
  discretionary_expenses: string | null;
  interest_expenditure: string | null;
  expected_commitments: string;
  monthly_debt_emi: string;
  monthly_surplus: string | null;
  excluded_transfers: string;
  excluded_investments: string;
  excluded_debt_principal: string;
}

export interface TwinMonthlyTrendPoint {
  period: string;
  received_income: string;
  consumption_expenditure: string;
  interest_expenditure: string;
  savings_amount: string;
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
  available_unreserved_cash: string;
  reserved_cash: string;
  liquid_assets: string;
  illiquid_assets: string;
  asset_allocation: TwinAssetAllocationItem[];
  monthly_cashflow: TwinMonthlyCashflowSummary;
  health_indicators: TwinHealthIndicator[];
  monthly_trends: TwinMonthlyTrendPoint[];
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
  monthly_trends?: TwinMonthlyTrendPoint[];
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
  is_overdue: boolean;
}

export interface ActionPlanResponse {
  id: string;
  user_id: string;
  strategy_id: string | null;
  recommendation_id: string | null;
  recommendation_category: string | null;
  title: string | null;
  objective: string;
  expected_outcome: Record<string, unknown>;
  target_amount: string | null;
  monthly_contribution: string | null;
  duration_months: number | null;
  decision_notes: string | null;
  baseline_position: Record<string, unknown>;
  baseline_captured_at: string | null;
  approval_status: string;
  execution_status: string;
  approved_at: string | null;
  rejected_at: string | null;
  completed_at: string | null;
  target_date: string | null;
  created_at: string;
  updated_at: string | null;
  tasks: ActionTaskItem[];
  task_total: number;
  task_completed: number;
  task_progress_pct: string;
  days_remaining: number | null;
  is_overdue: boolean;
  verification_count: number;
  latest_verification_status: string | null;
}

export interface ActionHistoryResponse {
  id: string;
  action_plan_id: string;
  user_id: string;
  event_type: string;
  summary: string;
  changes: Record<string, unknown>;
  created_at: string;
}

export interface RecommendationResponse {
  id: string;
  category: string;
  title: string;
  reason: string;
  expected_impact: string;
  impact_description: string;
  priority: 'high' | 'medium' | 'low' | string;
  supporting_figures: Record<string, unknown>;
  potential_risks: string[];
  suggested_action: string;
  calculation_trace: string;
  expected_monthly_savings: string | null;
  suggested_target_amount: string | null;
  suggested_monthly_contribution: string | null;
  suggested_duration_months: number | null;
  plan_expected_outcome: Record<string, unknown>;
}

export interface RecommendationsResponse {
  recommendations: RecommendationResponse[];
  generated_at: string;
  snapshot_note: string;
}

export interface MetricComparison {
  metric: string;
  expected: string | null;
  actual: string | null;
  difference: string | null;
  achieved: boolean | null;
  note: string;
  achievement_pct: string | null;
  direction: string | null;
}

export interface OutcomeVerificationResponse {
  id: string | null;
  action_plan_id: string;
  recommendation_id: string | null;
  category: string | null;
  objective: string;
  verification_period_start: string;
  verification_period_end: string;
  overall_status: 'achieved' | 'partially_achieved' | 'not_achieved' | 'insufficient_data';
  achievement_score: string;
  metrics: MetricComparison[];
  failure_reasons: string[];
  baseline_position: Record<string, unknown>;
  actual_position: Record<string, unknown>;
  expected_outcome: Record<string, unknown>;
  financial_improvement: string | null;
  notes: string;
  attribution_note: string;
  verified_at: string;
}

export interface RecommendationEffectivenessResponse {
  id: string;
  user_id: string;
  recommendation_key: string;
  category: string | null;
  attempts: number;
  achieved_count: number;
  partially_achieved_count: number;
  not_achieved_count: number;
  insufficient_count: number;
  average_achievement_pct: string;
  last_status: string | null;
  last_verified_at: string | null;
  updated_at: string | null;
}

export type ReportSectionKey =
  | 'overview'
  | 'cashflow'
  | 'transactions'
  | 'goals'
  | 'forecasts'
  | 'tax'
  | 'recommendations'
  | 'risk_and_cluster'
  | 'action_plans';

export type ReportType =
  | 'comprehensive'
  | 'cashflow'
  | 'net_worth'
  | 'goals'
  | 'tax'
  | 'custom';

export interface GenerateReportRequest {
  report_name?: string | null;
  report_type: ReportType;
  period_start: string;
  period_end: string;
  selected_sections: ReportSectionKey[];
  user_instructions?: string | null;
}

export interface GeneratedReportSection {
  key: string;
  title: string;
  content: string;
  highlights?: string[];
}

export interface GeneratedReportContent {
  executive_summary?: string;
  sections?: GeneratedReportSection[];
  recommended_focus?: string[];
  source_figures?: SourceFigureResponse[];
  tools_used?: string[];
  ai_model?: string | null;
  provider?: string;
  prompt_version?: string;
  generated_at?: string;
  user_instructions?: string | null;
  grounding_notice?: string;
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
  generated_content: GeneratedReportContent | null;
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

// ---------------------------------------------------------------------------
// Stage 7 — ML Classification types
// ---------------------------------------------------------------------------

export interface RiskFeatureContribution {
  feature: string;
  value: number;
  importance: number;
  explanation: string;
}

export interface RiskClassificationResponse {
  risk_label: 'Low' | 'Moderate' | 'High';
  confidence: number;
  probabilities: Record<string, number>;
  feature_contributions: RiskFeatureContribution[];
  input_features: Record<string, number>;
  model_version: string;
  data_note: string;
}

export interface TransactionCategoryResponse {
  description: string;
  amount: number;
  category: string;
  confidence: number;
  probabilities: Record<string, number>;
  model_version: string;
  data_note: string;
}

export interface FinancialProfileFeaturesResponse {
  income_monthly: number;
  expenses_monthly: number;
  savings_rate_pct: number;
  dti_ratio_pct: number;
  emergency_fund_months: number;
  total_liabilities: number;
  net_worth: number;
  num_active_liabilities: number;
  data_note: string;
}

export interface FullMlInsightsResponse {
  profile_features: FinancialProfileFeaturesResponse;
  risk: RiskClassificationResponse;
  recent_transaction_predictions: TransactionCategoryResponse[];
  generated_at: string;
}

export interface ModelMetricsResponse {
  model_name: string;
  accuracy: number;
  precision_macro: number;
  recall_macro: number;
  f1_macro: number;
  confusion_matrix: number[][];
  classification_report: string;
  data_note: string;
}

export interface RetrainResponse {
  risk: ModelMetricsResponse;
  transaction_category: ModelMetricsResponse;
}

// ---------------------------------------------------------------------------
// Stage 8 — Forecasting types
// ---------------------------------------------------------------------------

export interface ForecastPointSchema {
  month_key: string;
  predicted: number;
  lower_bound: number;
  upper_bound: number;
}

export interface ForecastResultSchema {
  target: string;
  horizon_months: number;
  model_used: string;
  mae: number;
  rmse: number;
  r2: number | null;
  train_months: number;
  test_months: number;
  points: ForecastPointSchema[];
  insufficient_data: boolean;
  data_note: string;
}

export interface FullForecastResponse {
  expenses: ForecastResultSchema;
  income: ForecastResultSchema;
  savings: ForecastResultSchema;
  cash_flow: ForecastResultSchema;
  net_worth: ForecastResultSchema | null;
  history_months: number;
  generated_at: string;
}

// ---------------------------------------------------------------------------
// Stage 9 — Clustering types
// ---------------------------------------------------------------------------

export interface ClusterProfileSchema {
  cluster_id: number;
  label: string;
  description: string;
  typical_savings_rate: string;
  typical_income_range: string;
  typical_expense_ratio: string;
  improvement_areas: string[];
}

export interface ClusteringResultResponse {
  assigned_cluster_id: number;
  assigned_label: string;
  assigned_description: string;
  improvement_areas: string[];
  silhouette_score: number | null;
  all_profiles: ClusterProfileSchema[];
  input_features: Record<string, number>;
  model_version: string;
  data_note: string;
}

// ---------------------------------------------------------------------------
// Stage 10 — Tax Engine types
// ---------------------------------------------------------------------------

export interface TaxSlabItem {
  from_amount: number;
  to_amount: number | null;
  rate_pct: number;
  tax_on_slab: number;
}

export interface TaxDeductionInput {
  section_80c?: number;
  section_80d?: number;
  section_80ccd_1b?: number;
  section_80tta?: number;
  hra_exempt?: number;
  lta_exempt?: number;
  other_deductions?: number;
}

export interface TaxCalculationRequest {
  financial_year?: string;
  regime?: 'new' | 'old';
  gross_salary_income?: number;
  other_income?: number;
  tds_already_deducted?: number;
  advance_tax_paid?: number;
  deductions?: TaxDeductionInput;
  age?: number;
}

export interface TaxCalculationResponse {
  financial_year: string;
  regime: string;
  gross_total_income: number;
  standard_deduction: number;
  total_deductions: number;
  taxable_income: number;
  slabs: TaxSlabItem[];
  tax_before_rebate: number;
  rebate_87a: number;
  tax_after_rebate: number;
  surcharge: number;
  health_education_cess: number;
  total_tax_liability: number;
  tds_already_deducted: number;
  advance_tax_paid: number;
  net_tax_payable: number;
  is_estimate: boolean;
  estimate_note: string;
  rule_version: string;
}

export interface TaxRegimeComparisonResponse {
  financial_year: string;
  old_regime: TaxCalculationResponse;
  new_regime: TaxCalculationResponse;
  recommended_regime: string;
  tax_saving: number;
  recommendation_reason: string;
}

// ---------------------------------------------------------------------------
// Stage 14 - Generative AI Financial Assistant types
// ---------------------------------------------------------------------------

export interface AiConversationSummaryResponse {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message_preview: string | null;
}

export interface PendingActionProposal {
  proposal_id: string;
  status: 'pending_approval' | string;
  action: string;
  proposal: Record<string, unknown>;
  requires_user_approval: boolean;
  summary?: string;
  plan_id?: string;
  resolved_at?: string;
}

export interface AiMessageResponse {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  context_references: {
    provider?: string;
    model?: string;
    source_figures?: SourceFigureResponse[];
    tools_used?: string[];
    pending_action?: PendingActionProposal;
    action_approval?: {
      proposal_id?: string;
      status?: string;
      action_plan_id?: string;
    };
    [key: string]: unknown;
  };
  model_identifier: string | null;
  prompt_version: string | null;
  created_at: string;
}

export interface AiConversationResponse {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: AiMessageResponse[];
}

export interface SourceFigureItem {
  label: string;
  value: unknown;
  unit: string | null;
}

export interface SourceFigureResponse {
  tool: string;
  title: string;
  arguments: Record<string, unknown>;
  figures: SourceFigureItem[];
  data: Record<string, unknown>;
}

export interface ChatResponse {
  conversation_id: string;
  user_message: AiMessageResponse;
  assistant_message: AiMessageResponse;
  model_identifier: string;
  source_figures: SourceFigureResponse[];
  pending_action: PendingActionProposal | null;
}

export interface AiStatusResponse {
  configured: boolean;
  provider: string;
  selected_model: string | null;
  available_models: string[];
  fallback_models: string[];
  preferred_models: string[];
  detail: string | null;
  suggested_questions: string[];
}

export interface ActionApprovalResponse {
  status: 'approved' | 'rejected';
  message: string;
  action_plan: ActionPlanResponse | null;
  assistant_message: AiMessageResponse;
}
