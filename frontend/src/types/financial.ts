export type CurrencyCode = 'INR' | 'USD' | 'EUR';

export type FinancialYearId = 'FY2026-27' | 'FY2025-26';

export type OverviewPeriod = 'monthly' | 'quarterly' | 'fy';

export type RecordProvenance =
  | 'observed'
  | 'imported'
  | 'user_declared'
  | 'calculated'
  | 'predicted'
  | 'simulated';

export type TransactionType =
  | 'income'
  | 'essential_expense'
  | 'discretionary_expense'
  | 'recurring_commitment'
  | 'internal_transfer'
  | 'investment_allocation'
  | 'debt_repayment';

export type ReviewStatus = 'verified' | 'needs_review' | 'corrected';

export type FinancialStatusTone = 'positive' | 'warning' | 'negative' | 'neutral' | 'accent';

export type DocumentCategory =
  | 'bank_statement'
  | 'credit_card_statement'
  | 'payslip'
  | 'form_16'
  | 'investment_statement'
  | 'loan_statement'
  | 'insurance_document'
  | 'receipt_invoice'
  | 'asset_document'
  | 'other';

export type UploadEntryPoint =
  | 'overview'
  | 'transactions'
  | 'income-expenses'
  | 'financial-twin'
  | 'attachment';

export type LinkedRecordType =
  | 'transaction'
  | 'income_source'
  | 'commitment'
  | 'account'
  | 'asset'
  | 'liability'
  | 'goal';

export interface FinancialPreferences {
  preferredFinancialYear: FinancialYearId;
  displayCurrency: CurrencyCode;
  minCashReserveMinor: number;
  emergencyFundTargetMinor: number;
  planningStyle: 'conservative' | 'balanced' | 'growth_oriented';
  obligationAlertsEnabled: boolean;
  aiGroundingEnabled: boolean;
}

export interface User {
  id: string;
  name: string;
  preferredName: string;
  email: string;
  dateOfBirth?: string;
  jurisdiction: 'India';
  taxResidencyStatus?: string;
  preferredCurrency: CurrencyCode;
  financialYear: FinancialYearId;
  employmentType:
    | 'Salaried + Freelance'
    | 'Salaried'
    | 'Self-Employed'
    | 'Freelance'
    | 'Business Owner';
  primaryGoals: string[];
  lastDataSyncAt: string;
  isSimulatedProfile: boolean;
}

export interface FinancialAccount {
  id: string;
  name: string;
  institution: string;
  accountType: 'checking' | 'savings' | 'tax_reserve' | 'investment' | 'credit_card';
  maskedNumber: string;
  balanceMinor: number;
  balanceDate: string;
  currency: CurrencyCode;
  lastSyncedAt: string;
  provenance: RecordProvenance;
  archived?: boolean;
  supportingDocumentId?: string;
}

export interface Transaction {
  id: string;
  date: string;
  description: string;
  originalDescription: string;
  accountId: string;
  accountName: string;
  category: string;
  transactionType: TransactionType;
  amountMinor: number;
  currency: CurrencyCode;
  reviewStatus: ReviewStatus;
  mlSuggestedCategory?: string;
  mlConfidence?: number;
  sourceName: string;
  sourceKind: 'imported' | 'manual';
  provenance: RecordProvenance;
  notes?: string;
  principalMinor?: number;
  interestMinor?: number;
  supportingDocumentId?: string;
}

export interface IncomeSource {
  id: string;
  name: string;
  type: 'employment' | 'freelance' | 'business' | 'rental' | 'investment' | 'other';
  paymentFrequency: 'Monthly' | 'Quarterly' | 'Irregular' | 'Annual';
  grossAmountMinor: number;
  netExpectedMinor: number;
  tdsMinor: number;
  ytdAmountMinor: number;
  monthlyAverageMinor: number;
  receivingAccountId?: string;
  receivingAccountName?: string;
  currency: CurrencyCode;
  sharePercent: number;
  provenance: RecordProvenance;
  active: boolean;
  supportingDocumentId?: string;
}

export interface AssetLiabilityItem {
  id: string;
  name: string;
  kind: 'asset' | 'liability';
  category: string;
  amountMinor: number;
  currency: CurrencyCode;
  liquidityLabel: string;
  valuationDate: string;
  ownershipPercent?: number;
  lender?: string;
  interestRatePercent?: number;
  emiMinor?: number;
  sourceName: string;
  provenance: RecordProvenance;
  archived?: boolean;
  supportingDocumentId?: string;
}

export interface RecurringCommitment {
  id: string;
  title: string;
  category: string;
  cadence: 'Monthly' | 'Quarterly' | 'Annual';
  nextDueDate: string;
  amountMinor: number;
  currency: CurrencyCode;
  accountId?: string;
  accountName: string;
  essential: boolean;
  active: boolean;
  provenance: RecordProvenance;
  supportingDocumentId?: string;
}

export interface FinancialGoal {
  id: string;
  title: string;
  targetAmountMinor: number;
  currentAmountMinor: number;
  targetDate: string;
  currency: CurrencyCode;
  priority: 'High' | 'Medium';
  statusLabel: string;
  archived?: boolean;
  supportingDocumentId?: string;
}

export interface TwinTimelineEvent {
  id: string;
  timestamp: string;
  title: string;
  detail: string;
  source: string;
  impactLabel: string;
  tone: FinancialStatusTone;
}

export interface SimulatedClusterInsight {
  id: string;
  clusterName: string;
  patternSummary: string;
  monthlyAverageMinor: number;
  transactionCount: number;
  planningImplication: string;
  stabilityLabel: 'Stable' | 'Variable' | 'Seasonal';
}

export interface FinancialDocument {
  id: string;
  title: string;
  category: DocumentCategory;
  financialPeriod?: string;
  uploadedAt: string;
  status: 'verified' | 'needs_review' | 'corrected' | 'missing';
  fileSizeLabel: string;
  mimeType?: string;
  sourceName: string;
  notes?: string;
  archived?: boolean;
  previewDataUrl?: string;
  previewText?: string;
  importJobId?: string;
  linkedRecordId?: string;
  linkedRecordType?: LinkedRecordType;
  linkedRecordLabel?: string;
}

export interface FinancialSnapshot {
  id: string;
  periodLabel: string;
  monthIndex: number;
  quarterLabel: 'Q1' | 'Q2' | 'Q3' | 'Q4';
  financialYear: FinancialYearId;
  incomeMinor: number;
  expenditureMinor: number;
  netCashFlowMinor: number;
  taxWithheldMinor: number;
  netWorthMinor: number;
  provenance: RecordProvenance;
}

export interface Forecast {
  id: string;
  horizonDays: 30 | 90 | 180 | 365;
  projectedIncomeMinor: number;
  projectedExpenditureMinor: number;
  projectedCashPositionMinor: number;
  projectedTaxReserveMinor: number;
  confidenceLowMinor: number;
  confidenceHighMinor: number;
  provenance: 'simulated';
}

export interface TaxEstimate {
  financialYear: FinancialYearId;
  currency: CurrencyCode;
  estimatedTaxableIncomeMinor: number;
  estimatedAnnualLiabilityMinor: number;
  taxWithheldMinor: number;
  currentTaxReserveMinor: number;
  targetTaxReserveMinor: number;
  outstandingObligationMinor: number;
  ruleVersion: string;
  provenance: 'simulated';
}

export interface ForecastRisk {
  id: string;
  title: string;
  expectedTiming: string;
  estimatedImpactMinor: number;
  contributingFactors: string[];
  severity: 'warning' | 'negative';
  scenarioPreset: {
    problemTitle: string;
    discretionaryDeltaMinor: number;
    taxReserveAllocationMinor: number;
    minCashReserveMinor: number;
  };
}

export interface TaxDeductionItem {
  id: string;
  section: string;
  title: string;
  claimedAmountMinor: number;
  maxLimitMinor: number;
  status: 'verified' | 'potential';
  evidenceLabel: string;
}

export interface FinancialScenario {
  id: string;
  name: string;
  strategyType: 'conservative' | 'balanced' | 'higher_benefit';
  monthlyIncomeDeltaMinor: number;
  freelanceIncomeDeltaMinor: number;
  discretionaryDeltaMinor: number;
  savingsAllocationMinor: number;
  taxReserveAllocationMinor: number;
  deductionAssumptionMinor: number;
  contributionAssumptionMinor: number;
  minCashReserveMinor: number;
  projectedNetBenefitMinor: number;
  taxImpactMinor: number;
  liquidityImpactMinor: number;
  proposedActions: string[];
  assumptions: string[];
  constraints: string[];
  disadvantages: string[];
  provenance: 'simulated';
}

export interface FinancialAction {
  id: string;
  title: string;
  reason: string;
  expectedImpactMinor: number;
  observedImpactMinor?: number;
  effortOrCost: string;
  deadline: string;
  status:
    | 'proposed'
    | 'pending_approval'
    | 'approved'
    | 'in_progress'
    | 'completed'
    | 'verified'
    | 'rejected'
    | 'cancelled'
    | 'failed';
  sourceScenario: string;
  verificationNote?: string;
}

export type ReportType =
  | 'monthly_summary'
  | 'quarterly_review'
  | 'annual_report'
  | 'tax_readiness'
  | 'cash_flow_forecast'
  | 'assets_liabilities'
  | 'action_progress'
  | 'custom';

export type ReportSectionId =
  | 'executive_summary'
  | 'income_expenditure'
  | 'financial_position'
  | 'tax_obligations'
  | 'forecasts'
  | 'risks'
  | 'recommended_actions'
  | 'action_progress';

export interface GeneratedReport {
  id: string;
  title: string;
  reportType: ReportType;
  periodLabel: string;
  sections: ReportSectionId[];
  generatedAt: string;
  executiveSummary: string;
  findings: string[];
  assumptions: string[];
  nextSteps: string[];
  provenance: 'simulated';
}

export type ContentTemplateType =
  | 'action_checklist'
  | 'tax_doc_checklist'
  | 'tds_request_email'
  | 'ca_communication'
  | 'invoice_reminder'
  | 'planning_summary'
  | 'spend_reduction_plan'
  | 'prep_guide';

export interface ContentDraft {
  id: string;
  title: string;
  templateType: ContentTemplateType;
  tone: 'professional' | 'concise' | 'detailed';
  detailLevel: 'brief' | 'standard' | 'comprehensive';
  body: string;
  updatedAt: string;
  provenance: 'simulated';
}

export interface AssistantContextualAction {
  label: string;
  route: string;
  state?: Record<string, unknown>;
}

export interface AssistantMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
  table?: {
    headers: string[];
    rows: string[][];
  };
  assumptions?: string[];
  references?: string[];
  actions?: AssistantContextualAction[];
  attachedContextLabels?: string[];
  error?: boolean;
}

export interface AssistantConversation {
  id: string;
  title: string;
  updatedAt: string;
  messages: AssistantMessage[];
}

export interface DataSource {
  id: string;
  name: string;
  sourceType: 'bank_csv' | 'payslip_pdf' | 'tax_portal' | 'investment_statement' | 'manual_records';
  associatedAccount?: string;
  availablePeriod?: string;
  freshnessLabel?: string;
  lastImportAt: string;
  recordCount: number;
  processingStatus: 'ready' | 'pending_review' | 'error';
  qualityScorePercent: number;
  archived?: boolean;
}

export interface ImportJob {
  id: string;
  sourceId: string;
  sourceName?: string;
  documentId?: string;
  fileName: string;
  documentCategory: DocumentCategory;
  startedAt: string;
  status: 'uploaded' | 'awaiting_review' | 'completed' | 'partially_completed' | 'failed';
  recordsParsed: number;
  acceptedRecords?: number;
  duplicatesSkipped: number;
  reviewRequiredCount?: number;
  rejectedCount?: number;
  rejectionReasons?: string[];
}

export interface FinancialPriority {
  id: string;
  title: string;
  description: string;
  category: 'obligation' | 'tax_reserve' | 'review' | 'document' | 'opportunity';
  tone: FinancialStatusTone;
  dueLabel: string;
  amountMinor?: number;
  route: string;
  actionLabel: string;
}

export interface OverviewSummary {
  period: OverviewPeriod;
  periodLabel: string;
  comparisonLabel: string;
  coversFullSelectedPeriod: boolean;
  periodCoverageNote: string;
  totalIncomeMinor: number;
  incomeDeltaPercent: number;
  totalExpenditureMinor: number;
  expenditureDeltaPercent: number;
  netCashFlowMinor: number;
  netCashFlowDeltaPercent: number;
  estimatedTaxLiabilityMinor: number;
  taxWithheldMinor: number;
  taxReserveMinor: number;
  targetTaxReserveMinor: number;
  dataCompletenessPercent: number;
  completenessNotes: string[];
}
