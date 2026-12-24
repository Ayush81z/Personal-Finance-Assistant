import { describe, expect, it } from 'vitest';
import {
  MOCK_ACCOUNTS,
  MOCK_BASE_SNAPSHOTS_FY26_27,
  MOCK_DATA_SOURCES,
  MOCK_DOCUMENTS,
  MOCK_TRANSACTIONS,
} from '@/mocks/financialProfile';
import {
  computeDataCompleteness,
  computeTwinPosition,
  isConsumptionExpenditure,
  partitionDuplicateTransactions,
  reconcileSnapshotsWithTransactions,
} from '@/services/financialStoreLogic';
import type { AssetLiabilityItem, Transaction } from '@/types/financial';

describe('financialStoreLogic', () => {
  it('prevents double counting when importing duplicate transactions', () => {
    const duplicate = { ...MOCK_TRANSACTIONS[0]!, id: 'dup_1' };
    const fresh: Transaction = {
      ...MOCK_TRANSACTIONS[0]!,
      id: 'new_1',
      date: '2026-12-24',
      description: 'New Consulting Fee',
      originalDescription: 'IMPS/NEW/CONSULT',
      amountMinor: 2500000,
    };

    const result = partitionDuplicateTransactions([duplicate, fresh], MOCK_TRANSACTIONS);
    expect(result.duplicates).toHaveLength(1);
    expect(result.unique).toHaveLength(1);
    expect(result.unique[0]?.id).toBe('new_1');
  });

  it('excludes internal transfers and investment allocations from consumption expenditure', () => {
    expect(isConsumptionExpenditure('internal_transfer')).toBe(false);
    expect(isConsumptionExpenditure('investment_allocation')).toBe(false);
    expect(isConsumptionExpenditure('essential_expense')).toBe(true);
    expect(isConsumptionExpenditure('discretionary_expense')).toBe(true);
    expect(isConsumptionExpenditure('recurring_commitment')).toBe(true);
  });

  it('reconciles Dec 2026 snapshot totals directly with transactions', () => {
    const extraIncome: Transaction = {
      ...MOCK_TRANSACTIONS[0]!,
      id: 'extra_inc',
      date: '2026-12-24',
      amountMinor: 5000000, // +₹50,000
      transactionType: 'income',
    };
    const reconciled = reconcileSnapshotsWithTransactions(MOCK_BASE_SNAPSHOTS_FY26_27, [
      ...MOCK_TRANSACTIONS,
      extraIncome,
    ]);
    const dec = reconciled.find((s) => s.monthIndex === 8)!;
    const baseDec = MOCK_BASE_SNAPSHOTS_FY26_27.find((s) => s.monthIndex === 8)!;

    expect(dec.incomeMinor).toBe(baseDec.incomeMinor + 5000000);
    expect(dec.expenditureMinor).toBe(baseDec.expenditureMinor);
  });

  it('increases assets and net worth when adding a property without changing available cash', () => {
    const base = computeTwinPosition(MOCK_ACCOUNTS, []);
    expect(base.totalAssets).toBe(183250000); // ₹18,32,500
    expect(base.totalLiabilities).toBe(4280000); // ₹42,800
    expect(base.netWorth).toBe(178970000); // ₹17,89,700

    const property: AssetLiabilityItem = {
      id: 'prop_1',
      name: 'Whitefield 2BHK',
      kind: 'asset',
      category: 'Property',
      amountMinor: 650000000, // ₹65,00,000
      currency: 'INR',
      liquidityLabel: 'Illiquid asset',
      valuationDate: '2026-12-24',
      sourceName: 'User Declaration',
      provenance: 'user_declared',
    };

    const updated = computeTwinPosition(MOCK_ACCOUNTS, [property]);
    expect(updated.availableCash).toBe(base.availableCash);
    expect(updated.totalAssets).toBe(base.totalAssets + 650000000);
    expect(updated.netWorth).toBe(base.netWorth + 650000000);
  });

  it('increases liabilities and reduces net worth when adding a loan', () => {
    const base = computeTwinPosition(MOCK_ACCOUNTS, []);
    const loan: AssetLiabilityItem = {
      id: 'loan_1',
      name: 'SBI Home Loan',
      kind: 'liability',
      category: 'Home Loan',
      amountMinor: 400000000, // ₹40,00,000
      currency: 'INR',
      liquidityLabel: 'EMI ₹35,000/mo',
      valuationDate: '2026-12-24',
      sourceName: 'User Declaration',
      provenance: 'user_declared',
    };

    const updated = computeTwinPosition(MOCK_ACCOUNTS, [loan]);
    expect(updated.totalLiabilities).toBe(base.totalLiabilities + 400000000);
    expect(updated.netWorth).toBe(base.netWorth - 400000000);
  });

  it('derives data completeness dynamically from sources, documents, and transactions', () => {
    const result = computeDataCompleteness(MOCK_DATA_SOURCES, MOCK_DOCUMENTS, MOCK_TRANSACTIONS);
    expect(result.percent).toBeGreaterThan(0);
    expect(result.percent).toBeLessThanOrEqual(100);
    expect(result.notes).toHaveLength(3);
  });
});
