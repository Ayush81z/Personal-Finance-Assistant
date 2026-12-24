import { useMemo, useState } from 'react';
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
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog } from '@/components/shared/Dialog';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { PeriodSelector, type PeriodOption } from '@/components/shared/PeriodSelector';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { CommitmentFormDrawer } from '@/features/data-collection/CommitmentFormDrawer';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { TransactionFormDrawer } from '@/features/data-collection/TransactionFormDrawer';
import { TwinRecordFormDrawer } from '@/features/data-collection/TwinRecordFormDrawer';
import { IncomeExpenseChart } from '@/features/overview/IncomeExpenseChart';
import { formatShortDate } from '@/lib/currency';
import { cn } from '@/lib/utils';
import type { OverviewPeriod, Transaction } from '@/types/financial';

const PERIOD_OPTIONS: PeriodOption<OverviewPeriod>[] = [
  { value: 'monthly', label: 'Monthly' },
  { value: 'quarterly', label: 'Quarterly' },
  { value: 'fy', label: 'Financial Year' },
];

export function OverviewPage() {
  const {
    user,
    financialYear,
    snapshots,
    priorities,
    incomeSources,
    transactions,
    getOverviewSummary,
  } = useFinancialStore();

  const [period, setPeriod] = useState<OverviewPeriod>('monthly');
  const [menuOpen, setMenuOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [txnOpen, setTxnOpen] = useState(false);
  const [assetOpen, setAssetOpen] = useState(false);
  const [commitmentOpen, setCommitmentOpen] = useState(false);

  const summary = useMemo(() => getOverviewSummary(period), [getOverviewSummary, period]);
  const recentTransactions = useMemo(() => transactions.slice(0, 6), [transactions]);
  const activeIncomeSources = useMemo(
    () => incomeSources.filter((s) => s.active),
    [incomeSources],
  );

  const taxReserveProgress = Math.min(
    100,
    Math.round((summary.taxReserveMinor / summary.targetTaxReserveMinor) * 100),
  );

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

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${user.preferredName}`}
        description={`Command centre for ${summary.periodLabel} · ${user.jurisdiction} (${financialYear})`}
        meta={
          <>
            <span>{summary.periodCoverageNote}</span>
            <span aria-hidden="true">·</span>
            <FinancialStatusIndicator label="Synthetic Sandbox" tone="neutral" />
          </>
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

      {/* Primary Financial Metrics */}
      <section aria-label="Primary financial metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <FinancialMetricCard
          label="Total Income"
          amountMinor={summary.totalIncomeMinor}
          deltaPercent={summary.incomeDeltaPercent}
          deltaLabel={summary.comparisonLabel}
          provenance="observed"
        />
        <FinancialMetricCard
          label="Total Expenditure"
          amountMinor={summary.totalExpenditureMinor}
          deltaPercent={summary.expenditureDeltaPercent}
          deltaLabel={summary.comparisonLabel}
          invertDeltaTone
          provenance="observed"
        />
        <FinancialMetricCard
          label="Net Cash Flow"
          amountMinor={summary.netCashFlowMinor}
          deltaPercent={summary.netCashFlowDeltaPercent}
          deltaLabel={summary.comparisonLabel}
          provenance="observed"
        />
        <FinancialMetricCard
          label="Estimated Tax Liability (FY)"
          amountMinor={summary.estimatedTaxLiabilityMinor}
          provenance="simulated"
          footnote={`Withheld YTD: ₹${(summary.taxWithheldMinor / 100).toLocaleString('en-IN')}`}
        />
      </section>

      {/* Main Chart + Financial Priorities */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <IncomeExpenseChart snapshots={snapshots} period={period} />
        </div>

        <section
          aria-label="Financial priorities"
          className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-4"
        >
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-text-primary">Financial Priorities</h2>
              <p className="text-xs text-text-secondary">Actionable items requiring attention</p>
            </div>
          </div>

          <ul className="divide-y divide-border">
            {priorities.map((item) => (
              <li key={item.id} className="py-3 first:pt-1 last:pb-0">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-medium text-text-primary">{item.title}</p>
                  <FinancialStatusIndicator label={item.dueLabel} tone={item.tone} className="shrink-0" />
                </div>
                <p className="mt-1 text-xs text-text-secondary">{item.description}</p>
                <div className="mt-2">
                  <Link
                    to={item.route}
                    className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
                  >
                    <span>{item.actionLabel}</span>
                    <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Secondary Structured Row */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Income Source Breakdown</h2>
            <span className="text-xs text-text-secondary">FY YTD</span>
          </div>
          <ul className="mt-4 space-y-3.5">
            {activeIncomeSources.map((source) => (
              <li key={source.id}>
                <div className="flex items-baseline justify-between text-xs">
                  <span className="font-medium text-text-primary">{source.name}</span>
                  <span className="tabular-nums text-text-secondary">
                    <FinancialValue amountMinor={source.ytdAmountMinor} /> ({source.sharePercent}%)
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
                  <div
                    className="h-full rounded-full bg-accent"
                    style={{ width: `${source.sharePercent}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Tax Reserve Progress</h2>
            <FinancialStatusIndicator label="Illustrative" tone="warning" />
          </div>
          <div className="mt-4">
            <div className="flex items-baseline justify-between">
              <FinancialValue
                amountMinor={summary.taxReserveMinor}
                className="text-xl font-semibold"
              />
              <span className="text-xs text-text-secondary tabular-nums">
                of <FinancialValue amountMinor={summary.targetTaxReserveMinor} /> target
              </span>
            </div>
            <div
              role="progressbar"
              aria-valuenow={taxReserveProgress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Tax reserve progress"
              className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
            >
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${taxReserveProgress}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-text-secondary tabular-nums">
              {taxReserveProgress}% funded · ₹45,000 remaining before Q4 advance tax
            </p>
          </div>
          <div className="mt-4 border-t border-border pt-3">
            <Link
              to="/tax-centre"
              className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
            >
              <span>Inspect Tax Centre breakdown</span>
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </Link>
          </div>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Data Completeness</h2>
            <span className="text-xs font-semibold text-accent tabular-nums">
              {summary.dataCompletenessPercent}%
            </span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={summary.dataCompletenessPercent}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Financial data completeness"
            className="mt-3 h-2 w-full overflow-hidden rounded-full bg-surface-subtle"
          >
            <div
              className="h-full rounded-full bg-positive"
              style={{ width: `${summary.dataCompletenessPercent}%` }}
            />
          </div>
          <ul className="mt-3.5 space-y-2 text-xs text-text-secondary">
            {summary.completenessNotes.map((note) => (
              <li key={note} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
          <div className="mt-4 border-t border-border pt-3">
            <Link
              to="/data-sources"
              className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
            >
              <span>Manage data sources</span>
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </Link>
          </div>
        </section>
      </div>

      {/* Recent Transactions */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-text-primary">Recent Transactions</h2>
            <p className="text-xs text-text-secondary">
              Latest entries across connected accounts and manual declarations
            </p>
          </div>
          <Link
            to="/transactions"
            className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:text-accent-hover"
          >
            <span>View all transactions</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>

        <DataTable
          caption="Recent transactions"
          columns={transactionColumns}
          rows={recentTransactions}
          getRowKey={(row) => row.id}
        />
      </section>

      {/* Unified Add Financial Data Selection Dialog */}
      <Dialog
        open={menuOpen}
        onOpenChange={setMenuOpen}
        title="Add financial data"
        description="Choose what you would like to add to your financial profile."
      >
        <div className="divide-y divide-border rounded-lg border border-border">
          {[
            {
              title: 'Upload financial documents',
              subtitle: 'Bank statements, payslips, investment and loan statements',
              icon: FileUp,
              onSelect: () => setUploadOpen(true),
            },
            {
              title: 'Record a transaction',
              subtitle: 'Manually record income or expenditure',
              icon: ArrowLeftRight,
              onSelect: () => setTxnOpen(true),
            },
            {
              title: 'Declare an asset or liability',
              subtitle: 'Property, gold, investments, loans and debts',
              icon: Wallet,
              onSelect: () => setAssetOpen(true),
            },
            {
              title: 'Add recurring income or commitment',
              subtitle: 'Salary, rent, EMIs and subscriptions',
              icon: CalendarClock,
              onSelect: () => setCommitmentOpen(true),
            },
          ].map((opt) => {
            const Icon = opt.icon;
            return (
              <button
                key={opt.title}
                type="button"
                onClick={() => {
                  setMenuOpen(false);
                  opt.onSelect();
                }}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-surface-subtle"
              >
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-bg text-accent">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-text-primary">{opt.title}</p>
                    <p className="text-xs text-text-secondary">{opt.subtitle}</p>
                  </div>
                </div>
                <ChevronRight className="h-4 w-4 shrink-0 text-text-secondary" aria-hidden="true" />
              </button>
            );
          })}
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
        recordKind="asset"
      />
      <CommitmentFormDrawer open={commitmentOpen} onOpenChange={setCommitmentOpen} />
    </div>
  );
}
