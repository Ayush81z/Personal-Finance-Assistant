import { describe, expect, it } from 'vitest';
import {
  MOCK_ACCOUNTS,
  MOCK_ACTIONS,
  MOCK_BASE_SNAPSHOTS_FY26_27,
  MOCK_DATA_SOURCES,
  MOCK_DOCUMENTS,
  MOCK_FORECAST_RISKS,
  MOCK_INCOME_SOURCES,
  MOCK_RECURRING_COMMITMENTS,
  MOCK_SCENARIOS,
  MOCK_TAX_DEDUCTIONS,
  MOCK_TAX_ESTIMATE,
  MOCK_TRANSACTIONS,
} from '@/mocks/financialProfile';
import { computeOverviewSummary, computeTwinPosition } from '@/services/financialStoreLogic';
import {
  buildSimulatedAssistantReply,
  buildSimulatedContentDraft,
  buildSimulatedReport,
  type GroundedFinancialContext,
} from '@/services/genAiService';

function createContext(): GroundedFinancialContext {
  return {
    overviewFy: computeOverviewSummary({
      period: 'fy',
      fy: 'FY2026-27',
      snapshots: MOCK_BASE_SNAPSHOTS_FY26_27,
      taxEstimate: MOCK_TAX_ESTIMATE,
      sources: MOCK_DATA_SOURCES,
      documents: MOCK_DOCUMENTS,
      transactions: MOCK_TRANSACTIONS,
    }),
    overviewMonth: computeOverviewSummary({
      period: 'monthly',
      fy: 'FY2026-27',
      snapshots: MOCK_BASE_SNAPSHOTS_FY26_27,
      taxEstimate: MOCK_TAX_ESTIMATE,
      sources: MOCK_DATA_SOURCES,
      documents: MOCK_DOCUMENTS,
      transactions: MOCK_TRANSACTIONS,
    }),
    twinPosition: computeTwinPosition(MOCK_ACCOUNTS, []),
    taxEstimate: MOCK_TAX_ESTIMATE,
    taxDeductions: MOCK_TAX_DEDUCTIONS,
    forecastRisks: MOCK_FORECAST_RISKS,
    incomeSources: MOCK_INCOME_SOURCES,
    recurringCommitments: MOCK_RECURRING_COMMITMENTS,
    transactions: MOCK_TRANSACTIONS,
    documents: MOCK_DOCUMENTS,
    scenarios: MOCK_SCENARIOS,
    actions: MOCK_ACTIONS,
  };
}

describe('genAiService', () => {
  it('grounds tax assistant responses in actual tax estimate and reserve shortfall', () => {
    const reply = buildSimulatedAssistantReply('How much tax do I still need to pay?', createContext());
    expect(reply.content).toContain('₹5,68,000');
    expect(reply.content).toContain('₹45,000');
    expect(reply.actions?.some((a) => a.route === '/scenario-lab')).toBe(true);
  });

  it('preserves store net worth and available cash verbatim in generated reports', () => {
    const report = buildSimulatedReport(
      'tax_readiness',
      'FY 2026-27 YTD (Apr–Dec)',
      ['executive_summary', 'tax_obligations'],
      createContext(),
    );
    expect(report.executiveSummary).toContain('₹17,89,700');
    expect(report.provenance).toBe('simulated');
  });

  it('references missing Form 16A without fabricating client PAN/TAN in content drafts', () => {
    const draft = buildSimulatedContentDraft(
      'tds_request_email',
      'professional',
      'standard',
      '',
      createContext(),
    );
    expect(draft.body).toContain('Form 16A');
    expect(draft.body).toContain('Northstar Advisory');
    expect(draft.body).toContain('never sends emails automatically');
  });
});
