import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Upload } from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog } from '@/components/shared/Dialog';
import { FileUpload } from '@/components/shared/DocumentAndCalc';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { PeriodSelector, type PeriodOption } from '@/components/shared/PeriodSelector';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { IncomeExpenseChart } from '@/features/overview/IncomeExpenseChart';
import { formatShortDate } from '@/lib/currency';
import { cn } from '@/lib/utils';
import { financialService } from '@/services/financialService';
import type { FinancialYearId, OverviewPeriod, Transaction } from '@/types/financial';

const PERIOD_OPTIONS: PeriodOption<OverviewPeriod>[] = [
  { value: 'monthly', label: 'Monthly' },
  { value: 'quarterly', label: 'Quarterly' },
  { value: 'fy', label: 'Financial Year' },
];

interface OverviewPageProps {
  financialYear: FinancialYearId;
}

export function OverviewPage({ financialYear }: OverviewPageProps) {
  const [period, setPeriod] = useState<OverviewPeriod>('monthly');
  const [importOpen, setImportOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const { pushToast } = useToast();

  const user = financialService.getCurrentUser();
  const summary = useMemo(
    () => financialService.getOverviewSummary(period, financialYear),
    [period, financialYear],
  );
  const snapshots = useMemo(() => financialService.getSnapshots(financialYear), [financialYear]);
  const priorities = financialService.getPriorities();
  const incomeSources = financialService.getIncomeSources();
  const recentTransactions = financialService.getRecentTransactions(6);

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
            <span>Last financial data update: 23 Dec 2026, 2:15 PM IST</span>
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
            <Button variant="primary" size="md" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Import financial data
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
        {/* Income Source Breakdown */}
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Income Source Breakdown</h2>
            <span className="text-xs text-text-secondary">FY YTD</span>
          </div>
          <ul className="mt-4 space-y-3.5">
            {incomeSources.map((source) => (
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

        {/* Tax Reserve Progress */}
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

        {/* Financial Data Completeness */}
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
              Latest observed entries across connected accounts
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

      {/* Import Financial Data Dialog */}
      <Dialog
        open={importOpen}
        onOpenChange={setImportOpen}
        title="Import financial data"
        description="Preview a CSV or statement locally. Full PySpark/Airflow ingestion will be connected in later stages."
      >
        <div className="space-y-4">
          <FileUpload
            label={selectedFile ? selectedFile.name : 'Choose a bank statement CSV or PDF'}
            onFileSelect={setSelectedFile}
          />
          <div className="flex items-center justify-between gap-2 pt-1">
            <Link
              to="/data-sources"
              onClick={() => setImportOpen(false)}
              className="text-xs font-medium text-accent hover:text-accent-hover"
            >
              Open full Data Sources workflow
            </Link>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={() => setImportOpen(false)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={!selectedFile}
                onClick={() => {
                  pushToast({
                    title: 'Local preview staged',
                    description: `${selectedFile?.name} ready for simulated ingestion.`,
                    tone: 'positive',
                  });
                  setSelectedFile(null);
                  setImportOpen(false);
                }}
              >
                Stage preview
              </Button>
            </div>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
