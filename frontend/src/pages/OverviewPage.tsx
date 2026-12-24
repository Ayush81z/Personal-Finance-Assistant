import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeftRight,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ChevronRight,
  FileUp,
  Plus,
  Wallet,
} from 'lucide-react';
import { decimalStringToMinor } from '@/api/mappers';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog } from '@/components/shared/Dialog';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { PeriodSelector, type PeriodOption } from '@/components/shared/PeriodSelector';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { CommitmentFormDrawer } from '@/features/data-collection/CommitmentFormDrawer';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { TransactionFormDrawer } from '@/features/data-collection/TransactionFormDrawer';
import { TwinRecordFormDrawer } from '@/features/data-collection/TwinRecordFormDrawer';
import { IncomeExpenseChart } from '@/features/overview/IncomeExpenseChart';
import { formatShortDate } from '@/lib/currency';
import { cn } from '@/lib/utils';
import type { FinancialSnapshot, OverviewPeriod, Transaction } from '@/types/financial';

const PERIOD_OPTIONS: PeriodOption<OverviewPeriod>[] = [
  { value: 'monthly', label: 'Monthly' },
  { value: 'quarterly', label: 'Quarterly' },
  { value: 'fy', label: 'Financial Year' },
];

export function OverviewPage() {
  const {
    user,
    financialYear,
    overviewSummary,
    overviewLoading,
    overviewError,
    cashflowSummary,
    incomeSources,
    recurringCommitments,
    goals,
    transactions,
    loadOverviewData,
  } = useFinancialStore();

  const [period, setPeriod] = useState<OverviewPeriod>('fy');
  const [menuOpen, setMenuOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [txnOpen, setTxnOpen] = useState(false);
  const [assetOpen, setAssetOpen] = useState(false);
  const [commitmentOpen, setCommitmentOpen] = useState(false);

  useEffect(() => {
    void loadOverviewData(period);
  }, [loadOverviewData, period, financialYear]);

  const recentTransactions = useMemo(() => transactions.slice(0, 6), [transactions]);
  const activeIncomeSources = useMemo(() => incomeSources.filter((s) => s.active), [incomeSources]);

  const chartSnapshots = useMemo<FinancialSnapshot[]>(() => {
    if (!cashflowSummary?.series.length) return [];
    return cashflowSummary.series.map((pt, idx) => {
      const incomeMinor = decimalStringToMinor(pt.received_income);
      const expenditureMinor = decimalStringToMinor(pt.consumption_expenditure);
      const netMinor = decimalStringToMinor(pt.net_cash_movement);
      return {
        id: `snap_${pt.period}`,
        periodLabel: pt.period,
        monthIndex: idx + 1,
        quarterLabel: idx < 3 ? 'Q1' : idx < 6 ? 'Q2' : idx < 9 ? 'Q3' : 'Q4',
        financialYear,
        incomeMinor,
        expenditureMinor,
        netCashFlowMinor: netMinor,
        taxWithheldMinor: 0,
        netWorthMinor: overviewSummary?.recorded_net_worth
          ? decimalStringToMinor(overviewSummary.recorded_net_worth)
          : 0,
        provenance: 'observed',
      };
    });
  }, [cashflowSummary, financialYear, overviewSummary]);

  const transactionColumns: DataTableColumn<Transaction>[] = [
    {
      key: 'date',
      header: 'Date',
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-text-secondary tabular-nums">
          {formatShortDate(row.date)}
        </span>
      ),
    },
    {
      key: 'description',
      header: 'Description',
      render: (row) => (
        <div className="min-w-[180px]">
          <p className="font-medium text-text-primary">{row.description}</p>
          <p className="text-xs text-text-secondary">{row.accountName}</p>
        </div>
      ),
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => <span className="text-xs text-text-secondary">{row.category}</span>,
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'right',
      render: (row) => (
        <FinancialValue
          amountMinor={row.amountMinor}
          currency={row.currency}
          showSign={row.transactionType === 'income'}
          className={cn(
            row.transactionType === 'income' && 'text-positive',
            row.transactionType === 'internal_transfer' && 'text-text-secondary',
          )}
        />
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <FinancialStatusIndicator
          label={row.reviewStatus === 'verified' ? 'Verified' : 'Needs review'}
          tone={row.reviewStatus === 'verified' ? 'positive' : 'warning'}
        />
      ),
    },
  ];

  const hasAnyData = Boolean(
    overviewSummary &&
      (decimalStringToMinor(overviewSummary.available_cash) !== 0 ||
        decimalStringToMinor(overviewSummary.recorded_total_assets) !== 0 ||
        decimalStringToMinor(overviewSummary.recorded_total_liabilities) !== 0 ||
        transactions.length > 0 ||
        goals.length > 0),
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${user.preferredName || user.name || 'User'}`}
        description={`Command centre for ${financialYear} · ${user.jurisdiction}`}
        meta={
          overviewSummary ? (
            <>
              <span>
                Period {overviewSummary.period_start} to {overviewSummary.period_end}
              </span>
              <span aria-hidden="true">·</span>
              <span>As of {formatShortDate(overviewSummary.as_of)}</span>
              <span aria-hidden="true">·</span>
              <FinancialStatusIndicator label="PostgreSQL Ledger" tone="positive" />
            </>
          ) : (
            <FinancialStatusIndicator label="PostgreSQL Ledger" tone="neutral" />
          )
        }
        actions={
          <>
            <PeriodSelector
              value={period}
              options={PERIOD_OPTIONS}
              onChange={setPeriod}
              ariaLabel="Overview reporting period"
            />
            <Button variant="primary" size="md" onClick={() => setMenuOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add financial data
            </Button>
          </>
        }
      />

      {overviewLoading && !overviewSummary ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
        </div>
      ) : overviewError && !overviewSummary ? (
        <ErrorState
          title="Unable to load financial overview"
          description={overviewError}
          onRetry={() => void loadOverviewData(period)}
        />
      ) : overviewSummary ? (
        <>
          {(overviewSummary.data_coverage_notes ?? []).length > 0 && (
            <div className="rounded-lg border border-warning/25 bg-warning-subtle/40 px-4 py-3 text-xs text-text-primary">
              <p className="font-semibold text-warning">Partial Data Coverage Notice</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-text-secondary">
                {(overviewSummary.data_coverage_notes ?? []).map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Primary Financial Metrics */}
          <section
            aria-label="Primary financial metrics"
            className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
          >
            <FinancialMetricCard
              label="Received Income"
              amountMinor={decimalStringToMinor(overviewSummary.period_received_income)}
              provenance="observed"
            />
            <FinancialMetricCard
              label="Consumption Expenditure"
              amountMinor={decimalStringToMinor(overviewSummary.period_consumption_expenditure)}
              provenance="observed"
            />
            <FinancialMetricCard
              label="Period Savings"
              amountMinor={decimalStringToMinor(overviewSummary.period_savings)}
              provenance="calculated"
            />
            <FinancialMetricCard
              label="Recorded Net Worth"
              amountMinor={
                overviewSummary.recorded_net_worth !== null
                  ? decimalStringToMinor(overviewSummary.recorded_net_worth)
                  : 0
              }
              provenance="calculated"
              footnote={
                overviewSummary.recorded_net_worth === null
                  ? 'No accounts, assets, or liabilities recorded yet'
                  : `Available cash: ₹${(
                      decimalStringToMinor(overviewSummary.available_cash) / 100
                    ).toLocaleString('en-IN')}`
              }
            />
          </section>

          {!hasAnyData ? (
            <EmptyState
              title="Your PostgreSQL financial ledger is empty"
              description="Add a financial account, record your first transaction, or declare an asset or commitment to populate your Financial Digital Twin."
              action={
                <Button variant="primary" size="sm" onClick={() => setMenuOpen(true)}>
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add financial data
                </Button>
              }
            />
          ) : (
            <>
              {/* Main Chart + Upcoming Commitments */}
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="lg:col-span-8">
                  {chartSnapshots.length > 0 ? (
                    <IncomeExpenseChart snapshots={chartSnapshots} period={period} />
                  ) : (
                    <EmptyState
                      title="No cash-flow periods recorded yet"
                      description="Record income or expenditure transactions to render observed monthly trends."
                    />
                  )}
                </div>

                <section
                  aria-label="Upcoming obligations and goals"
                  className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-4"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <div>
                      <h2 className="text-base font-semibold text-text-primary">
                        Obligations & Goals
                      </h2>
                      <p className="text-xs text-text-secondary">
                        {overviewSummary.upcoming_commitments_count} active commitments ·{' '}
                        {overviewSummary.active_goals_count} active goals
                      </p>
                    </div>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div className="rounded-md border border-border bg-bg p-3">
                      <p className="text-text-secondary">Monthly/Scheduled Commitments</p>
                      <p className="mt-1 text-base font-semibold text-text-primary">
                        <FinancialValue
                          amountMinor={decimalStringToMinor(
                            overviewSummary.upcoming_commitments_total,
                          )}
                          currency={user.preferredCurrency}
                        />
                      </p>
                      <Link
                        to="/income-expenses"
                        className="mt-2 inline-flex items-center gap-1 font-medium text-accent hover:text-accent-hover"
                      >
                        Manage commitments <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    </div>

                    <div className="rounded-md border border-border bg-bg p-3">
                      <p className="text-text-secondary">Goal Funding Progress</p>
                      <p className="mt-1 text-base font-semibold tabular-nums text-text-primary">
                        {Number.parseFloat(overviewSummary.average_goal_completion_percentage).toFixed(
                          1,
                        )}
                        % average completion
                      </p>
                      <p className="mt-0.5 text-text-secondary">
                        Reserved cash:{' '}
                        <FinancialValue
                          amountMinor={decimalStringToMinor(overviewSummary.reserved_cash)}
                          currency={user.preferredCurrency}
                        />
                      </p>
                      <Link
                        to="/financial-twin"
                        className="mt-2 inline-flex items-center gap-1 font-medium text-accent hover:text-accent-hover"
                      >
                        Open Financial Twin <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                </section>
              </div>

              {/* Expected Income + Recent Transactions */}
              <div className="grid gap-6 lg:grid-cols-12">
                <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-4">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-semibold text-text-primary">
                      Declared Income Sources
                    </h2>
                    <Link
                      to="/income-expenses"
                      className="text-xs font-medium text-accent hover:text-accent-hover"
                    >
                      Manage
                    </Link>
                  </div>
                  {activeIncomeSources.length === 0 ? (
                    <p className="text-xs text-text-secondary">
                      No expected income sources declared yet.
                    </p>
                  ) : (
                    <ul className="divide-y divide-border text-xs">
                      {activeIncomeSources.slice(0, 5).map((src) => (
                        <li key={src.id} className="flex items-center justify-between py-2.5">
                          <div>
                            <p className="font-medium text-text-primary">{src.name}</p>
                            <p className="text-text-secondary">{src.paymentFrequency}</p>
                          </div>
                          <FinancialValue
                            amountMinor={src.netExpectedMinor}
                            currency={src.currency}
                            className="font-semibold text-text-primary"
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                  {recurringCommitments.length > 0 && (
                    <div className="mt-4 border-t border-border pt-3 text-xs text-text-secondary">
                      <CheckCircle2
                        className="mr-1 inline h-3.5 w-3.5 text-accent"
                        aria-hidden="true"
                      />
                      Expected income and commitments remain separate from historical transactions.
                    </div>
                  )}
                </section>

                <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-8">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-semibold text-text-primary">
                      Recent Transactions
                    </h2>
                    <Link
                      to="/transactions"
                      className="text-xs font-medium text-accent hover:text-accent-hover"
                    >
                      View all
                    </Link>
                  </div>
                  {recentTransactions.length === 0 ? (
                    <EmptyState
                      title="No transactions recorded yet"
                      description="Record an income, expense, or internal transfer to populate your ledger."
                    />
                  ) : (
                    <DataTable
                      caption="Recent transactions"
                      columns={transactionColumns}
                      rows={recentTransactions}
                      getRowKey={(r) => r.id}
                    />
                  )}
                </section>
              </div>
            </>
          )}
        </>
      ) : null}

      {/* Add Financial Data Selection Dialog */}
      <Dialog
        open={menuOpen}
        onOpenChange={setMenuOpen}
        title="Add financial data"
        description="Choose what you would like to add to your PostgreSQL financial profile."
      >
        <div className="divide-y divide-border rounded-md border border-border">
          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setUploadOpen(true);
            }}
            className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-surface-subtle"
          >
            <div className="flex items-center gap-3">
              <FileUp className="h-4 w-4 text-accent" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-text-primary">Upload financial documents</p>
                <p className="text-xs text-text-secondary">
                  Validate document type & file (ingestion enabled in Stage 3)
                </p>
              </div>
            </div>
            <ChevronRight className="h-4 w-4 text-text-secondary" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setTxnOpen(true);
            }}
            className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-surface-subtle"
          >
            <div className="flex items-center gap-3">
              <ArrowLeftRight className="h-4 w-4 text-accent" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-text-primary">Record a transaction</p>
                <p className="text-xs text-text-secondary">
                  Income, expenditure, debt repayment, or internal transfer
                </p>
              </div>
            </div>
            <ChevronRight className="h-4 w-4 text-text-secondary" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setAssetOpen(true);
            }}
            className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-surface-subtle"
          >
            <div className="flex items-center gap-3">
              <Wallet className="h-4 w-4 text-accent" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-text-primary">Declare an account or asset</p>
                <p className="text-xs text-text-secondary">
                  Add a bank account to your Financial Digital Twin
                </p>
              </div>
            </div>
            <ChevronRight className="h-4 w-4 text-text-secondary" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setCommitmentOpen(true);
            }}
            className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-surface-subtle"
          >
            <div className="flex items-center gap-3">
              <CalendarClock className="h-4 w-4 text-accent" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-text-primary">Add recurring commitment</p>
                <p className="text-xs text-text-secondary">
                  Rent, EMIs, insurance, or scheduled investments
                </p>
              </div>
            </div>
            <ChevronRight className="h-4 w-4 text-text-secondary" aria-hidden="true" />
          </button>
        </div>
      </Dialog>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="overview"
      />
      <TransactionFormDrawer open={txnOpen} onOpenChange={setTxnOpen} />
      <TwinRecordFormDrawer
        open={assetOpen}
        onOpenChange={setAssetOpen}
        recordKind="account"
      />
      <CommitmentFormDrawer open={commitmentOpen} onOpenChange={setCommitmentOpen} />
    </div>
  );
}
