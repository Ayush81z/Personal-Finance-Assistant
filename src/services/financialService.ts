import {
  MOCK_ACCOUNTS,
  MOCK_ACTIONS,
  MOCK_DATA_SOURCES,
  MOCK_DOCUMENTS,
  MOCK_INCOME_SOURCES,
  MOCK_PRIORITIES,
  MOCK_SNAPSHOTS_FY26_27,
  MOCK_TAX_ESTIMATE,
  MOCK_TRANSACTIONS,
  MOCK_USER,
} from '@/mocks/financialProfile';
import type {
  FinancialAccount,
  FinancialAction,
  FinancialDocument,
  FinancialPriority,
  FinancialSnapshot,
  FinancialYearId,
  IncomeSource,
  OverviewPeriod,
  OverviewSummary,
  TaxEstimate,
  Transaction,
  User,
} from '@/types/financial';

/**
 * Typed service abstraction over Fiscally's synthetic financial profile.
 * Designed to be swapped cleanly for FastAPI REST endpoints in later stages.
 */
export interface FinancialService {
  getCurrentUser(): User;
  getAccounts(): FinancialAccount[];
  getSnapshots(fy: FinancialYearId): FinancialSnapshot[];
  getOverviewSummary(period: OverviewPeriod, fy: FinancialYearId): OverviewSummary;
  getIncomeSources(): IncomeSource[];
  getTaxEstimate(fy: FinancialYearId): TaxEstimate;
  getPriorities(): FinancialPriority[];
  getRecentTransactions(limit?: number): Transaction[];
  getDocuments(): FinancialDocument[];
  getActions(): FinancialAction[];
}

function sumSnapshots(snapshots: FinancialSnapshot[]) {
  return snapshots.reduce(
    (acc, item) => ({
      incomeMinor: acc.incomeMinor + item.incomeMinor,
      expenditureMinor: acc.expenditureMinor + item.expenditureMinor,
      netCashFlowMinor: acc.netCashFlowMinor + item.netCashFlowMinor,
      taxWithheldMinor: acc.taxWithheldMinor + item.taxWithheldMinor,
    }),
    { incomeMinor: 0, expenditureMinor: 0, netCashFlowMinor: 0, taxWithheldMinor: 0 },
  );
}

export const financialService: FinancialService = {
  getCurrentUser() {
    return MOCK_USER;
  },

  getAccounts() {
    return MOCK_ACCOUNTS;
  },

  getSnapshots(_fy: FinancialYearId) {
    return MOCK_SNAPSHOTS_FY26_27;
  },

  getOverviewSummary(period: OverviewPeriod, fy: FinancialYearId): OverviewSummary {
    const snapshots = this.getSnapshots(fy);
    const latest = snapshots[snapshots.length - 1]!;
    const previous = snapshots[snapshots.length - 2]!;
    const q3 = snapshots.filter((s) => s.quarterLabel === 'Q3');
    const q2 = snapshots.filter((s) => s.quarterLabel === 'Q2');

    let totalIncomeMinor = latest.incomeMinor;
    let totalExpenditureMinor = latest.expenditureMinor;
    let netCashFlowMinor = latest.netCashFlowMinor;
    let periodLabel = 'December 2026';
    let comparisonLabel = 'vs Nov 2026';
    let incomeDeltaPercent =
      ((latest.incomeMinor - previous.incomeMinor) / previous.incomeMinor) * 100;
    let expenditureDeltaPercent =
      ((latest.expenditureMinor - previous.expenditureMinor) / previous.expenditureMinor) * 100;
    let netCashFlowDeltaPercent =
      ((latest.netCashFlowMinor - previous.netCashFlowMinor) / previous.netCashFlowMinor) * 100;

    if (period === 'quarterly') {
      const q3Totals = sumSnapshots(q3);
      const q2Totals = sumSnapshots(q2);
      totalIncomeMinor = q3Totals.incomeMinor;
      totalExpenditureMinor = q3Totals.expenditureMinor;
      netCashFlowMinor = q3Totals.netCashFlowMinor;
      periodLabel = 'Q3 FY 2026-27 (Oct–Dec)';
      comparisonLabel = 'vs Q2 FY 2026-27';
      incomeDeltaPercent =
        ((q3Totals.incomeMinor - q2Totals.incomeMinor) / q2Totals.incomeMinor) * 100;
      expenditureDeltaPercent =
        ((q3Totals.expenditureMinor - q2Totals.expenditureMinor) / q2Totals.expenditureMinor) * 100;
      netCashFlowDeltaPercent =
        ((q3Totals.netCashFlowMinor - q2Totals.netCashFlowMinor) / q2Totals.netCashFlowMinor) * 100;
    } else if (period === 'fy') {
      const fyTotals = sumSnapshots(snapshots);
      totalIncomeMinor = fyTotals.incomeMinor;
      totalExpenditureMinor = fyTotals.expenditureMinor;
      netCashFlowMinor = fyTotals.netCashFlowMinor;
      periodLabel = 'FY 2026-27 YTD (Apr–Dec)';
      comparisonLabel = '9-month observed total';
      incomeDeltaPercent = 8.4;
      expenditureDeltaPercent = 4.1;
      netCashFlowDeltaPercent = 13.8;
    }

    const verifiedDocs = MOCK_DOCUMENTS.filter((d) => d.status === 'verified').length;
    const totalDocs = MOCK_DOCUMENTS.length;
    const verifiedSources = MOCK_DATA_SOURCES.filter((s) => s.processingStatus === 'ready').length;

    return {
      period,
      periodLabel,
      comparisonLabel,
      totalIncomeMinor,
      incomeDeltaPercent,
      totalExpenditureMinor,
      expenditureDeltaPercent,
      netCashFlowMinor,
      netCashFlowDeltaPercent,
      estimatedTaxLiabilityMinor: MOCK_TAX_ESTIMATE.estimatedAnnualLiabilityMinor,
      taxWithheldMinor: MOCK_TAX_ESTIMATE.taxWithheldMinor,
      taxReserveMinor: MOCK_TAX_ESTIMATE.currentTaxReserveMinor,
      targetTaxReserveMinor: MOCK_TAX_ESTIMATE.targetTaxReserveMinor,
      dataCompletenessPercent: 86,
      completenessNotes: [
        `${verifiedSources}/${MOCK_DATA_SOURCES.length} bank & payslip sources synced`,
        `${verifiedDocs}/${totalDocs} core tax documents verified`,
        'Q3 freelance Form 16A pending upload',
      ],
    };
  },

  getIncomeSources() {
    return MOCK_INCOME_SOURCES;
  },

  getTaxEstimate(_fy: FinancialYearId) {
    return MOCK_TAX_ESTIMATE;
  },

  getPriorities() {
    return MOCK_PRIORITIES;
  },

  getRecentTransactions(limit = 6) {
    return MOCK_TRANSACTIONS.slice(0, limit);
  },

  getDocuments() {
    return MOCK_DOCUMENTS;
  },

  getActions() {
    return MOCK_ACTIONS;
  },
};
