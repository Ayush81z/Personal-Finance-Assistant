export type CurrencyCode = 'INR' | 'USD' | 'EUR';

export type FinancialYearId = 'FY2026-27' | 'FY2025-26';

export type OverviewPeriod = 'monthly' | 'quarterly' | 'fy';

export type RecordProvenance = 'observed' | 'simulated';

export type TransactionType =
  | 'income'
  | 'essential_expense'
  | 'discretionary_expense'
  | 'recurring_commitment'
  | 'internal_transfer';

export type ReviewStatus = 'verified' | 'needs_review' | 'corrected';

export type FinancialStatusTone = 'positive' | 'warning' | 'negative' | 'neutral' | 'accent';

export interface User {
  id: string;
  name: string;
  preferredName: string;
  email: string;
  jurisdiction: 'India';
  preferredCurrency: CurrencyCode;
  financialYear: FinancialYearId;
  employmentType: 'Salaried + Freelance' | 'Salaried' | 'Self-Employed';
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
  currency: CurrencyCode;
  lastSyncedAt: string;
  provenance: RecordProvenance;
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
  provenance: RecordProvenance;
}

export interface IncomeSource {
  id: string;
  name: string;
  type: 'employment' | 'freelance' | 'investment' | 'other';
  ytdAmountMinor: number;
  monthlyAverageMinor: number;
  currency: CurrencyCode;
  sharePercent: number;
  provenance: RecordProvenance;
}

export interface FinancialDocument {
  id: string;
  title: string;
  category:
    | 'bank_statement'
    | 'payslip'
    | 'receipt'
    | 'invoice'
    | 'investment_statement'
    | 'tax_document';
  uploadedAt: string;
  status: 'verified' | 'needs_review' | 'missing';
  fileSizeLabel: string;
  sourceName: string;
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

export interface FinancialScenario {
  id: string;
  name: string;
  strategyType: 'conservative' | 'balanced' | 'higher_benefit';
  projectedNetBenefitMinor: number;
  taxImpactMinor: number;
  liquidityImpactMinor: number;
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
}

export interface GeneratedReport {
  id: string;
  title: string;
  reportType: string;
  generatedAt: string;
  provenance: 'simulated';
}

export interface ContentDraft {
  id: string;
  title: string;
  templateType: string;
  updatedAt: string;
  provenance: 'simulated';
}

export interface DataSource {
  id: string;
  name: string;
  sourceType: 'bank_csv' | 'payslip_pdf' | 'tax_portal' | 'investment_statement';
  lastImportAt: string;
  recordCount: number;
  processingStatus: 'ready' | 'pending_review' | 'error';
  qualityScorePercent: number;
}

export interface ImportJob {
  id: string;
  sourceId: string;
  fileName: string;
  startedAt: string;
  status: 'completed' | 'preview_ready' | 'failed';
  recordsParsed: number;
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
