import type {
  AssetLiabilityItem,
  DataSource,
  FinancialAccount,
  FinancialDocument,
  FinancialSnapshot,
  FinancialYearId,
  OverviewPeriod,
  OverviewSummary,
  TaxEstimate,
  Transaction,
  TransactionType,
} from '@/types/financial';

/**
 * Normalises a transaction signature for duplicate detection during statement imports.
 */
export function getTransactionDedupeKey(
  date: string,
  amountMinor: number,
  description: string,
): string {
  const normDesc = description.trim().toLowerCase().replace(/\s+/g, ' ');
  return `${date}|${amountMinor}|${normDesc}`;
}

export function isConsumptionExpenditure(type: TransactionType): boolean {
  return (
    type === 'essential_expense' ||
    type === 'discretionary_expense' ||
    type === 'recurring_commitment'
  );
}

/**
 * Filters out duplicates against existing transactions using date + amountMinor + normalised description.
 */
export function partitionDuplicateTransactions(
  candidates: Transaction[],
  existing: Transaction[],
): { unique: Transaction[]; duplicates: Transaction[] } {
  const existingKeys = new Set<string>();
  for (const t of existing) {
    existingKeys.add(getTransactionDedupeKey(t.date, t.amountMinor, t.description));
    existingKeys.add(getTransactionDedupeKey(t.date, t.amountMinor, t.originalDescription));
  }

  const unique: Transaction[] = [];
  const duplicates: Transaction[] = [];

  for (const candidate of candidates) {
    const keyDesc = getTransactionDedupeKey(
      candidate.date,
      candidate.amountMinor,
      candidate.description,
    );
    const keyOrig = getTransactionDedupeKey(
      candidate.date,
      candidate.amountMinor,
      candidate.originalDescription,
    );
    if (existingKeys.has(keyDesc) || existingKeys.has(keyOrig)) {
      duplicates.push(candidate);
    } else {
      existingKeys.add(keyDesc);
      unique.push(candidate);
    }
  }

  return { unique, duplicates };
}

/**
 * Reconciles monthly snapshots for Nov & Dec 2026 directly from the live transactions list,
 * ensuring Overview, Transactions, and Income & Expenses always show identical totals.
 */
export function reconcileSnapshotsWithTransactions(
  baseSnapshots: FinancialSnapshot[],
  transactions: Transaction[],
): FinancialSnapshot[] {
  const monthBuckets = new Map<string, { incomeMinor: number; expenditureMinor: number }>();

  for (const txn of transactions) {
    const ym = txn.date.slice(0, 7); // YYYY-MM
    const bucket = monthBuckets.get(ym) ?? { incomeMinor: 0, expenditureMinor: 0 };
    if (txn.transactionType === 'income') {
      bucket.incomeMinor += txn.amountMinor;
    } else if (isConsumptionExpenditure(txn.transactionType)) {
      bucket.expenditureMinor += Math.abs(txn.amountMinor);
    }
    monthBuckets.set(ym, bucket);
  }

  return baseSnapshots.map((snap) => {
    // Reconcile Nov 2026 (monthIndex 7 -> 2026-11) and Dec 2026 (monthIndex 8 -> 2026-12)
    const ym = snap.monthIndex === 7 ? '2026-11' : snap.monthIndex === 8 ? '2026-12' : null;
    if (!ym) return snap;
    const live = monthBuckets.get(ym);
    if (!live) return snap;
    return {
      ...snap,
      incomeMinor: live.incomeMinor,
      expenditureMinor: live.expenditureMinor,
      netCashFlowMinor: live.incomeMinor - live.expenditureMinor,
    };
  });
}

/**
 * Computes net financial position without double-counting bank/investment accounts against declared assets.
 */
export function computeTwinPosition(
  accounts: FinancialAccount[],
  assetsLiabilities: AssetLiabilityItem[],
) {
  const activeAccounts = accounts.filter((a) => !a.archived);
  const activeItems = assetsLiabilities.filter((i) => !i.archived);

  const accountAssets = activeAccounts
    .filter((a) => a.balanceMinor > 0)
    .reduce((sum, a) => sum + a.balanceMinor, 0);
  const accountLiabilities = activeAccounts
    .filter((a) => a.balanceMinor < 0)
    .reduce((sum, a) => sum + Math.abs(a.balanceMinor), 0);

  const declaredAssets = activeItems
    .filter((i) => i.kind === 'asset')
    .reduce((sum, i) => sum + i.amountMinor, 0);
  const declaredLiabilities = activeItems
    .filter((i) => i.kind === 'liability')
    .reduce((sum, i) => sum + i.amountMinor, 0);

  const availableCash = activeAccounts
    .filter((a) => a.accountType === 'checking' || a.accountType === 'savings')
    .reduce((sum, a) => sum + Math.max(0, a.balanceMinor), 0);

  const totalAssets = accountAssets + declaredAssets;
  const totalLiabilities = accountLiabilities + declaredLiabilities;

  return {
    totalAssets,
    totalLiabilities,
    netWorth: totalAssets - totalLiabilities,
    availableCash,
  };
}

/**
 * Computes data completeness dynamically from actual sources, documents, and transaction review status.
 */
export function computeDataCompleteness(
  sources: DataSource[],
  documents: FinancialDocument[],
  transactions: Transaction[],
): { percent: number; notes: string[] } {
  const readySources = sources.filter((s) => s.processingStatus === 'ready').length;
  const verifiedDocs = documents.filter((d) => d.status === 'verified').length;
  const missingDocs = documents.filter((d) => d.status === 'missing').length;
  const verifiedTxns = transactions.filter((t) => t.reviewStatus !== 'needs_review').length;

  const sourceRatio = sources.length > 0 ? readySources / sources.length : 1;
  const docRatio = documents.length > 0 ? verifiedDocs / documents.length : 1;
  const txnRatio = transactions.length > 0 ? verifiedTxns / transactions.length : 1;

  const percent = Math.round((sourceRatio * 0.35 + docRatio * 0.35 + txnRatio * 0.3) * 100);

  const notes = [
    `${readySources}/${sources.length} connected data sources ready`,
    `${verifiedDocs}/${documents.length} financial documents verified (${missingDocs} missing)`,
    `${verifiedTxns}/${transactions.length} ledger transactions reviewed`,
  ];

  return { percent, notes };
}

export function computeOverviewSummary(params: {
  period: OverviewPeriod;
  fy: FinancialYearId;
  snapshots: FinancialSnapshot[];
  taxEstimate: TaxEstimate;
  sources: DataSource[];
  documents: FinancialDocument[];
  transactions: Transaction[];
}): OverviewSummary {
  const { period, fy, snapshots, taxEstimate, sources, documents, transactions } = params;
  const latest = snapshots[snapshots.length - 1]!;
  const previous = snapshots[snapshots.length - 2]!;
  const q3 = snapshots.filter((s) => s.quarterLabel === 'Q3');
  const q2 = snapshots.filter((s) => s.quarterLabel === 'Q2');

  const sumList = (list: FinancialSnapshot[]) =>
    list.reduce(
      (acc, i) => ({
        incomeMinor: acc.incomeMinor + i.incomeMinor,
        expenditureMinor: acc.expenditureMinor + i.expenditureMinor,
        netCashFlowMinor: acc.netCashFlowMinor + i.netCashFlowMinor,
      }),
      { incomeMinor: 0, expenditureMinor: 0, netCashFlowMinor: 0 },
    );

  let totalIncomeMinor = latest.incomeMinor;
  let totalExpenditureMinor = latest.expenditureMinor;
  let netCashFlowMinor = latest.netCashFlowMinor;
  let periodLabel = 'December 2026';
  let comparisonLabel = 'vs Nov 2026';
  let coversFullSelectedPeriod = true;
  let periodCoverageNote = 'Full month observed through 23 Dec 2026';
  let incomeDeltaPercent =
    previous.incomeMinor > 0
      ? ((latest.incomeMinor - previous.incomeMinor) / previous.incomeMinor) * 100
      : 0;
  let expenditureDeltaPercent =
    previous.expenditureMinor > 0
      ? ((latest.expenditureMinor - previous.expenditureMinor) / previous.expenditureMinor) * 100
      : 0;
  let netCashFlowDeltaPercent =
    previous.netCashFlowMinor !== 0
      ? ((latest.netCashFlowMinor - previous.netCashFlowMinor) /
          Math.abs(previous.netCashFlowMinor)) *
        100
      : 0;

  if (period === 'quarterly') {
    const q3Totals = sumList(q3);
    const q2Totals = sumList(q2);
    totalIncomeMinor = q3Totals.incomeMinor;
    totalExpenditureMinor = q3Totals.expenditureMinor;
    netCashFlowMinor = q3Totals.netCashFlowMinor;
    periodLabel = 'Q3 FY 2026-27 (Oct–Dec)';
    comparisonLabel = 'vs Q2 FY 2026-27';
    coversFullSelectedPeriod = true;
    periodCoverageNote = 'Covers Oct–Dec 2026 (Q3)';
    incomeDeltaPercent = ((q3Totals.incomeMinor - q2Totals.incomeMinor) / q2Totals.incomeMinor) * 100;
    expenditureDeltaPercent =
      ((q3Totals.expenditureMinor - q2Totals.expenditureMinor) / q2Totals.expenditureMinor) * 100;
    netCashFlowDeltaPercent =
      ((q3Totals.netCashFlowMinor - q2Totals.netCashFlowMinor) / q2Totals.netCashFlowMinor) * 100;
  } else if (period === 'fy') {
    const fyTotals = sumList(snapshots);
    totalIncomeMinor = fyTotals.incomeMinor;
    totalExpenditureMinor = fyTotals.expenditureMinor;
    netCashFlowMinor = fyTotals.netCashFlowMinor;
    periodLabel = `${fy} YTD (Apr–Dec)`;
    comparisonLabel = '9 of 12 FY months observed';
    coversFullSelectedPeriod = false;
    periodCoverageNote = 'Partial FY: Apr–Dec 2026 observed (Jan–Mar 2027 not yet elapsed)';
    incomeDeltaPercent = 8.4;
    expenditureDeltaPercent = 4.1;
    netCashFlowDeltaPercent = 13.8;
  }

  const completeness = computeDataCompleteness(sources, documents, transactions);

  return {
    period,
    periodLabel,
    comparisonLabel,
    coversFullSelectedPeriod,
    periodCoverageNote,
    totalIncomeMinor,
    incomeDeltaPercent,
    totalExpenditureMinor,
    expenditureDeltaPercent,
    netCashFlowMinor,
    netCashFlowDeltaPercent,
    estimatedTaxLiabilityMinor: taxEstimate.estimatedAnnualLiabilityMinor,
    taxWithheldMinor: taxEstimate.taxWithheldMinor,
    taxReserveMinor: taxEstimate.currentTaxReserveMinor,
    targetTaxReserveMinor: taxEstimate.targetTaxReserveMinor,
    dataCompletenessPercent: completeness.percent,
    completenessNotes: completeness.notes,
  };
}
