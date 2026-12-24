import { useMemo, useState } from 'react';
import { Pencil, Plus, Upload } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartContainer } from '@/components/shared/ChartContainer';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { PeriodSelector, type PeriodOption } from '@/components/shared/PeriodSelector';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { CommitmentFormDrawer } from '@/features/data-collection/CommitmentFormDrawer';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { IncomeSourceFormDrawer } from '@/features/data-collection/IncomeSourceFormDrawer';
import { formatCurrency, formatPercent, formatShortDate } from '@/lib/currency';
import type { IncomeSource, OverviewPeriod, RecurringCommitment } from '@/types/financial';

const PERIOD_OPTIONS: PeriodOption<OverviewPeriod>[] = [
  { value: 'monthly', label: 'Monthly' },
  { value: 'quarterly', label: 'Quarterly' },
  { value: 'fy', label: 'Financial Year' },
];

export function IncomeExpensesPage() {
  const {
    snapshots,
    incomeSources,
    recurringCommitments,
    clusterInsights,
    getOverviewSummary,
    updateIncomeSource,
    updateCommitment,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const [period, setPeriod] = useState<OverviewPeriod>('fy');
  const [uploadOpen, setUploadOpen] = useState(false);
  const [incomeDrawerOpen, setIncomeDrawerOpen] = useState(false);
  const [editingIncome, setEditingIncome] = useState<IncomeSource | null>(null);
  const [commitmentDrawerOpen, setCommitmentDrawerOpen] = useState(false);
  const [editingCommitment, setEditingCommitment] = useState<RecurringCommitment | null>(null);

  const summary = useMemo(() => getOverviewSummary(period), [getOverviewSummary, period]);

  const savingsRate =
    summary.totalIncomeMinor > 0
      ? (summary.netCashFlowMinor / summary.totalIncomeMinor) * 100
      : 0;

  const expenditureCategories = useMemo(
    () => [
      { name: 'Essential Expenditure', amount: 618000 / 100 },
      { name: 'Recurring Commitments', amount: 274000 / 100 },
      { name: 'Discretionary Expenditure', amount: 198000 / 100 },
      { name: 'Other Expenditure', amount: 35000 / 100 },
    ],
    [],
  );

  const trendData = useMemo(
    () =>
      snapshots.map((s) => ({
        label: s.periodLabel.replace(' 2026', ''),
        income: s.incomeMinor / 100,
        expenditure: s.expenditureMinor / 100,
        netCashFlow: s.netCashFlowMinor / 100,
      })),
    [snapshots],
  );

  const recurringColumns: DataTableColumn<RecurringCommitment>[] = [
    {
      key: 'title',
      header: 'Commitment',
      render: (row) => (
        <div className={!row.active ? 'opacity-60' : undefined}>
          <p className="font-medium text-text-primary">{row.title}</p>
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
      key: 'cadence',
      header: 'Cadence',
      render: (row) => <span className="text-xs text-text-secondary">{row.cadence}</span>,
    },
    {
      key: 'nextDue',
      header: 'Next Due',
      render: (row) => (
        <span className="text-xs text-text-secondary tabular-nums">
          {formatShortDate(row.nextDueDate)}
        </span>
      ),
    },
    {
      key: 'type',
      header: 'Classification',
      render: (row) => (
        <FinancialStatusIndicator
          label={row.active ? (row.essential ? 'Essential' : 'Discretionary') : 'Inactive'}
          tone={!row.active ? 'neutral' : row.essential ? 'neutral' : 'accent'}
        />
      ),
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.amountMinor} currency={row.currency} />,
    },
    {
      key: 'actions',
      header: 'Manage',
      align: 'right',
      render: (row) => (
        <div className="inline-flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Edit ${row.title}`}
            onClick={() => {
              setEditingCommitment(row);
              setCommitmentDrawerOpen(true);
            }}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              updateCommitment(row.id, { active: !row.active });
              pushToast({
                title: row.active ? 'Commitment deactivated' : 'Commitment reactivated',
                description: row.title,
                tone: 'info',
              });
            }}
          >
            {row.active ? 'Deactivate' : 'Activate'}
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Income & Expenses"
        description={`Cash-flow analytics, declared income sources, and scheduled commitments for ${summary.periodLabel}.`}
        meta={<span>{summary.periodCoverageNote}</span>}
        actions={
          <>
            <PeriodSelector
              value={period}
              options={PERIOD_OPTIONS}
              onChange={setPeriod}
              ariaLabel="Income and expenses period"
            />
            <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload documents
            </Button>
          </>
        }
      />

      {/* Primary KPIs */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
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
        <div className="rounded-lg border border-border bg-surface p-4 shadow-xs">
          <div className="flex items-start justify-between gap-2">
            <span className="text-xs font-medium text-text-secondary">Savings Rate</span>
            <FinancialStatusIndicator label="Observed" tone="neutral" />
          </div>
          <p className="mt-2.5 text-2xl font-semibold tabular-nums text-text-primary">
            {formatPercent(savingsRate)}
          </p>
          <p className="mt-2 text-xs text-text-secondary">
            Net cash flow divided by total observed income
          </p>
        </div>
      </section>

      {/* Trends + Category Breakdown */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <ChartContainer
            title="Monthly Income & Expenditure Trends"
            subtitle="Observed monthly trajectory across FY 2026-27 (Apr–Dec)"
          >
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
                  <CartesianGrid stroke="#E4E7EC" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: '#667085', fontSize: 12 }} tickLine={false} />
                  <YAxis
                    tick={{ fill: '#667085', fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                    width={64}
                    tickFormatter={(v: number) =>
                      formatCurrency(Math.round(v * 100), 'INR', { compact: true })
                    }
                  />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E4E7EC',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                    formatter={(val: number, name: string) => [
                      formatCurrency(Math.round(val * 100), 'INR'),
                      name,
                    ]}
                  />
                  <Line
                    type="monotone"
                    dataKey="income"
                    name="Income"
                    stroke="#176B5B"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="expenditure"
                    name="Expenditure"
                    stroke="#667085"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </ChartContainer>
        </div>

        <div className="lg:col-span-5">
          <ChartContainer
            title="Expenditure Analysis (FY YTD)"
            subtitle="Distribution across essential, recurring, and discretionary spend"
          >
            <div className="h-[260px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={expenditureCategories}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 8, bottom: 0 }}
                >
                  <CartesianGrid stroke="#E4E7EC" strokeDasharray="3 3" horizontal={false} />
                  <XAxis
                    type="number"
                    tick={{ fill: '#667085', fontSize: 11 }}
                    tickFormatter={(v: number) =>
                      formatCurrency(Math.round(v * 10000), 'INR', { compact: true })
                    }
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={136}
                    tick={{ fill: '#182230', fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E4E7EC',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                    formatter={(val: number) => [
                      formatCurrency(Math.round(val * 10000), 'INR'),
                      'FY YTD',
                    ]}
                  />
                  <Bar dataKey="amount" fill="#176B5B" radius={[0, 4, 4, 0]} barSize={20} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartContainer>
        </div>
      </div>

      {/* Income Source Breakdown with Add / Edit / Deactivate */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-text-primary">Income Source Breakdown</h2>
            <p className="mt-0.5 text-xs text-text-secondary">
              Declared expected sources remain separate from actual historical receipts.
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="text-accent hover:text-accent-hover"
            onClick={() => {
              setEditingIncome(null);
              setIncomeDrawerOpen(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add income source
          </Button>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {incomeSources.map((src) => (
            <div
              key={src.id}
              className={`rounded-md border border-border bg-bg/60 p-3.5 ${!src.active ? 'opacity-60' : ''}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-xs font-semibold text-text-primary">{src.name}</p>
                  <p className="text-[11px] text-text-secondary">
                    {src.paymentFrequency} · {src.receivingAccountName ?? 'Unassigned'}
                  </p>
                </div>
                <FinancialStatusIndicator
                  label={!src.active ? 'Inactive' : src.provenance === 'user_declared' ? 'Declared' : 'Observed'}
                  tone={!src.active ? 'neutral' : src.provenance === 'user_declared' ? 'accent' : 'positive'}
                />
              </div>
              <FinancialValue
                amountMinor={src.ytdAmountMinor > 0 ? src.ytdAmountMinor : src.netExpectedMinor}
                className="mt-2 block text-lg font-semibold"
              />
              <p className="mt-1 text-xs text-text-secondary tabular-nums">
                Expected net: <FinancialValue amountMinor={src.netExpectedMinor} /> · TDS:{' '}
                <FinancialValue amountMinor={src.tdsMinor} />
              </p>
              <div className="mt-3 flex items-center justify-end gap-1 border-t border-border pt-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setEditingIncome(src);
                    setIncomeDrawerOpen(true);
                  }}
                >
                  Edit
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    updateIncomeSource(src.id, { active: !src.active });
                    pushToast({
                      title: src.active ? 'Income source deactivated' : 'Income source activated',
                      description: src.name,
                      tone: 'info',
                    });
                  }}
                >
                  {src.active ? 'Deactivate' : 'Activate'}
                </Button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Recurring Commitments with Add / Edit / Deactivate */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-text-primary">Recurring Commitments</h2>
            <p className="text-xs text-text-secondary">
              Scheduled obligations tracked separately from historical expenditure
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="text-accent hover:text-accent-hover"
            onClick={() => {
              setEditingCommitment(null);
              setCommitmentDrawerOpen(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add commitment
          </Button>
        </div>
        <DataTable
          caption="Recurring commitments"
          columns={recurringColumns}
          rows={recurringCommitments}
          getRowKey={(r) => r.id}
        />
      </section>

      {/* Simulated Clustering Insights */}
      <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-text-primary">
              Spending Pattern Exploration (Simulated Clustering Insights)
            </h2>
            <p className="mt-0.5 text-xs text-text-secondary">
              Illustrative behavioural groupings showing how unsupervised clustering informs cash-flow planning. No live clustering model is running in Stage 1.
            </p>
          </div>
          <FinancialStatusIndicator label="Simulated Clustering" tone="warning" />
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          {clusterInsights.map((cluster) => (
            <div key={cluster.id} className="rounded-md border border-border bg-bg/50 p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-text-primary">{cluster.clusterName}</h3>
                <FinancialStatusIndicator
                  label={cluster.stabilityLabel}
                  tone={
                    cluster.stabilityLabel === 'Stable'
                      ? 'positive'
                      : cluster.stabilityLabel === 'Seasonal'
                        ? 'warning'
                        : 'accent'
                  }
                />
              </div>
              <p className="mt-2 text-xs text-text-secondary">{cluster.patternSummary}</p>
              <div className="mt-3 flex items-baseline justify-between border-t border-border pt-2.5 text-xs">
                <span className="text-text-secondary">
                  Avg ({cluster.transactionCount} txns)
                </span>
                <FinancialValue amountMinor={cluster.monthlyAverageMinor} className="font-semibold" />
              </div>
              <p className="mt-2 text-xs font-medium text-accent">{cluster.planningImplication}</p>
            </div>
          ))}
        </div>
      </section>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="income-expenses"
      />
      <IncomeSourceFormDrawer
        open={incomeDrawerOpen}
        onOpenChange={setIncomeDrawerOpen}
        editingSource={editingIncome}
      />
      <CommitmentFormDrawer
        open={commitmentDrawerOpen}
        onOpenChange={setCommitmentDrawerOpen}
        editingCommitment={editingCommitment}
      />
    </div>
  );
}
