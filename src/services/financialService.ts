import {
  MOCK_ACCOUNTS,
  MOCK_ACTIONS,
  MOCK_ASSETS_LIABILITIES,
  MOCK_CLUSTER_INSIGHTS,
  MOCK_DATA_SOURCES,
  MOCK_DOCUMENTS,
  MOCK_FINANCIAL_GOALS,
  MOCK_INCOME_SOURCES,
  MOCK_PRIORITIES,
  MOCK_RECURRING_COMMITMENTS,
  MOCK_BASE_SNAPSHOTS_FY26_27,
  MOCK_TAX_ESTIMATE,
  MOCK_TRANSACTIONS,
  MOCK_TWIN_TIMELINE,
  MOCK_USER,
} from '@/mocks/financialProfile';
import { computeOverviewSummary } from '@/services/financialStoreLogic';
import type {
  AssetLiabilityItem,
  FinancialAccount,
  FinancialAction,
  FinancialDocument,
  FinancialGoal,
  FinancialPriority,
  FinancialSnapshot,
  FinancialYearId,
  IncomeSource,
  OverviewPeriod,
  OverviewSummary,
  RecurringCommitment,
  SimulatedClusterInsight,
  TaxEstimate,
  Transaction,
  TwinTimelineEvent,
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
  getAllTransactions(): Transaction[];
  getAssetsAndLiabilities(): AssetLiabilityItem[];
  getRecurringCommitments(): RecurringCommitment[];
  getFinancialGoals(): FinancialGoal[];
  getTwinTimeline(): TwinTimelineEvent[];
  getClusterInsights(): SimulatedClusterInsight[];
  getDocuments(): FinancialDocument[];
  getActions(): FinancialAction[];
}

export const financialService: FinancialService = {
  getCurrentUser() {
    return MOCK_USER;
  },

  getAccounts() {
    return MOCK_ACCOUNTS;
  },

  getSnapshots(_fy: FinancialYearId) {
    return MOCK_BASE_SNAPSHOTS_FY26_27;
  },

  getOverviewSummary(period: OverviewPeriod, fy: FinancialYearId): OverviewSummary {
    return computeOverviewSummary({
      period,
      fy,
      snapshots: this.getSnapshots(fy),
      taxEstimate: MOCK_TAX_ESTIMATE,
      sources: MOCK_DATA_SOURCES,
      documents: MOCK_DOCUMENTS,
      transactions: MOCK_TRANSACTIONS,
    });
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

  getAllTransactions() {
    return MOCK_TRANSACTIONS;
  },

  getAssetsAndLiabilities() {
    return MOCK_ASSETS_LIABILITIES;
  },

  getRecurringCommitments() {
    return MOCK_RECURRING_COMMITMENTS;
  },

  getFinancialGoals() {
    return MOCK_FINANCIAL_GOALS;
  },

  getTwinTimeline() {
    return MOCK_TWIN_TIMELINE;
  },

  getClusterInsights() {
    return MOCK_CLUSTER_INSIGHTS;
  },

  getDocuments() {
    return MOCK_DOCUMENTS;
  },

  getActions() {
    return MOCK_ACTIONS;
  },
};
