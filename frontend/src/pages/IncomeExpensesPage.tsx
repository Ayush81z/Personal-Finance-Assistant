import { useEffect, useMemo, useState } from 'react';
import { Archive, Edit2, Plus, Upload } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { decimalStringToMinor } from '@/api/mappers';
import { ChartContainer } from '@/components/shared/ChartContainer';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import {
  getFinancialYearDateRange,
  useFinancialStore,
} from '@/context/FinancialStoreContext';
import { CommitmentFormDrawer } from '@/features/data-collection/CommitmentFormDrawer';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { IncomeSourceFormDrawer } from '@/features/data-collection/IncomeSourceFormDrawer';
import { formatCurrency, formatShortDate } from '@/lib/currency';
import type { IncomeSource, RecurringCommitment } from '@/types/financial';

export function IncomeExpensesPage() {
  const {
    user,
    financialYear,
    cashflowSummary,
    cashflowLoading,
    cashflowError,
    incomeSources,
    recurringCommitments,
    loadCashflowData,
    updateIncomeSource,
    archiveIncomeSource,
    updateCommitment,
    archiveCommitment,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const fyRange = useMemo(() => getFinancialYearDateRange(financialYear), [financialYear]);
  const [startDate, setStartDate] = useState(fyRange.startDate);
  const [endDate, setEndDate] = useState(fyRange.endDate);

  useEffect(() => {
    setStartDate(fyRange.startDate);
    setEndDate(fyRange.endDate);
  }, [fyRange]);

  useEffect(() => {
    void loadCashflowData(startDate, endDate);
  }, [loadCashflowData, startDate, endDate]);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [incomeDrawerOpen, setIncomeDrawerOpen] = useState(false);
  const [editingIncome, setEditingIncome] = useState<IncomeSource | null>(null);
  const [commitmentDrawerOpen, setCommitmentDrawerOpen] = useState(false);
  const [editingCommitment, setEditingCommitment] = useState<RecurringCommitment | null>(null);

  const chartData = useMemo(() => {
    if (!cashflowSummary?.series.length) return [];
    return cashflowSummary.series.map((p) => ({
      period: p.period,
      income: decimalStringToMinor(p.received_income) / 100,
      expenditure: decimalStringToMinor(p.consumption_expenditure) / 100,
      net: decimalStringToMinor(p.net_cash_movement) / 100,
    }));
  }, [cashflowSummary]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Income & Expenses"
        description="Backend-calculated cash-flow analytics separated from expected income and scheduled commitments."
        meta={<span>{financialYear} · PostgreSQL Cash-Flow Summary</span>}
        actions={
          <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload documents
          </Button>
        }
      />

      {/* Date Range Filter */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-surface px-4 py-3 text-xs shadow-xs">
        <span className="font-medium text-text-primary">Reporting period:</span>
        <label htmlFor="cf-start" className="text-text-secondary">
          From
        </label>
        <input
          id="cf-start"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
          className="rounded-md border border-border bg-surface px-2.5 py-1 text-xs"
        />
        <label htmlFor="cf-end" className="text-text-secondary">
          To
        </label>
        <input
          id="cf-end"
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
          className="rounded-md border border-border bg-surface px-2.5 py-1 text-xs"
        />
      </div>

      {cashflowLoading && !cashflowSummary ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
        </div>
      ) : cashflowError && !cashflowSummary ? (
        <ErrorState
          title="Unable to load cash-flow summary"
          description={cashflowError}
          onRetry={() => void loadCashflowData(startDate, endDate)}
        />
      ) : cashflowSummary ? (
        <>
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <FinancialMetricCard
              label="Received Income"
              amountMinor={decimalStringToMinor(cashflowSummary.received_income)}
              provenance="observed"
            />
            <FinancialMetricCard
              label="Consumption Expenditure"
              amountMinor={decimalStringToMinor(cashflowSummary.consumption_expenditure)}
              provenance="observed"
              footnote={`Interest: ₹${(
                decimalStringToMinor(cashflowSummary.interest_expenditure) / 100
              ).toLocaleString('en-IN')}`}
            />
            <FinancialMetricCard
              label="Savings"
              amountMinor={decimalStringToMinor(cashflowSummary.savings_amount)}
              provenance="calculated"
              footnote={cashflowSummary.savings_definition}
            />
            <div className="rounded-lg border border-border bg-surface p-4 shadow-xs">
              <p className="text-xs font-medium text-text-secondary">Savings Rate</p>
              <p className="mt-2 text-2xl font-semibold tabular-nums text-text-primary">
                {cashflowSummary.savings_rate !== null
                  ? `${Number.parseFloat(cashflowSummary.savings_rate).toFixed(1)}%`
                  : '—'}
              </p>
              <p className="mt-1 text-[11px] text-text-secondary">
                Transfers excluded:{' '}
                <FinancialValue
                  amountMinor={decimalStringToMinor(cashflowSummary.internal_transfers)}
                  currency={user.preferredCurrency}
                />
              </p>
            </div>
          </section>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <ChartContainer
                title="Monthly Cash-Flow Trend"
                subtitle="Observed received income vs consumption expenditure"
              >
                {chartData.length === 0 ? (
                  <EmptyState
                    title="No cash-flow data for selected period"
                    description="Record transactions within this date range to view monthly trends."
                  />
                ) : (
                  <div className="h-[260px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E4E7EC" vertical={false} />
                        <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#667085' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#667085' }} />
                        <RechartsTooltip
                          formatter={(val: number) =>
                            formatCurrency(Math.round(val * 100), user.preferredCurrency)
                          }
                        />
                        <Bar dataKey="income" name="Received Income" fill="#176B5B" radius={[4, 4, 0, 0]} />
                        <Bar
                          dataKey="expenditure"
                          name="Consumption Expenditure"
                          fill="#B45309"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </ChartContainer>
            </div>

            <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5">
              <h2 className="text-base font-semibold text-text-primary">Category Breakdown</h2>
              <p className="text-xs text-text-secondary">
                Classification excludes internal transfers and debt principal repayments
              </p>
              {cashflowSummary.category_breakdown.length === 0 ? (
                <p className="mt-4 text-xs text-text-secondary">No categorized transactions yet.</p>
              ) : (
                <ul className="mt-4 divide-y divide-border text-xs">
                  {cashflowSummary.category_breakdown.map((item) => (
                    <li
                      key={`${item.category_name}-${item.transaction_type}`}
                      className="flex items-center justify-between py-2.5"
                    >
                      <div>
                        <p className="font-medium text-text-primary">{item.category_name}</p>
                        <p className="text-[11px] text-text-secondary">
                          {item.transaction_type.replace(/_/g, ' ')}
                        </p>
                      </div>
                      <FinancialValue
                        amountMinor={decimalStringToMinor(item.total_amount)}
                        currency={user.preferredCurrency}
                        className="font-semibold text-text-primary"
                      />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      ) : null}

      {/* Declared Income Sources & Recurring Commitments */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Expected Income Sources
              </h2>
              <p className="text-xs text-text-secondary">
                Separate from actual received transactions
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setEditingIncome(null);
                setIncomeDrawerOpen(true);
              }}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add income source
            </Button>
          </div>

          {incomeSources.length === 0 ? (
            <EmptyState
              title="No income sources declared"
              description="Declare salary, freelance, or rental income expectations."
            />
          ) : (
            <ul className="divide-y divide-border">
              {incomeSources.map((src) => (
                <li key={src.id} className="flex items-center justify-between gap-3 py-3 text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-medium text-text-primary">{src.name}</p>
                      <FinancialStatusIndicator
                        label={src.active ? 'Active' : 'Inactive'}
                        tone={src.active ? 'positive' : 'neutral'}
                      />
                    </div>
                    <p className="mt-0.5 text-text-secondary">
                      {src.paymentFrequency} · Gross{' '}
                      <FinancialValue amountMinor={src.grossAmountMinor} currency={src.currency} />
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <FinancialValue
                      amountMinor={src.netExpectedMinor}
                      currency={src.currency}
                      className="font-semibold text-text-primary"
                    />
                    <button
                      type="button"
                      aria-label={`Edit ${src.name}`}
                      onClick={() => {
                        setEditingIncome(src);
                        setIncomeDrawerOpen(true);
                      }}
                      className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
                    >
                      <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Toggle ${src.name}`}
                      onClick={() => void updateIncomeSource(src.id, { active: !src.active })}
                      className="rounded px-2 py-1 text-[11px] text-text-secondary hover:bg-surface-subtle"
                    >
                      {src.active ? 'Pause' : 'Activate'}
                    </button>
                    <button
                      type="button"
                      aria-label={`Archive ${src.name}`}
                      onClick={() => {
                        void archiveIncomeSource(src.id).then(() =>
                          pushToast({
                            title: 'Income source archived',
                            description: `${src.name} archived.`,
                            tone: 'info',
                          }),
                        );
                      }}
                      className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
                    >
                      <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-text-primary">Recurring Commitments</h2>
              <p className="text-xs text-text-secondary">
                Scheduled obligations separate from completed expenditure
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setEditingCommitment(null);
                setCommitmentDrawerOpen(true);
              }}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add commitment
            </Button>
          </div>

          {recurringCommitments.length === 0 ? (
            <EmptyState
              title="No recurring commitments"
              description="Add rent, EMIs, insurance premiums, or SIP commitments."
            />
          ) : (
            <ul className="divide-y divide-border">
              {recurringCommitments.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 py-3 text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-medium text-text-primary">{item.title}</p>
                      <FinancialStatusIndicator
                        label={item.essential ? 'Mandatory' : 'Optional'}
                        tone={item.essential ? 'accent' : 'neutral'}
                      />
                    </div>
                    <p className="mt-0.5 text-text-secondary">
                      {item.cadence} · Due {formatShortDate(item.nextDueDate)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <FinancialValue
                      amountMinor={item.amountMinor}
                      currency={item.currency}
                      className="font-semibold text-text-primary"
                    />
                    <button
                      type="button"
                      aria-label={`Edit ${item.title}`}
                      onClick={() => {
                        setEditingCommitment(item);
                        setCommitmentDrawerOpen(true);
                      }}
                      className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
                    >
                      <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      aria-label={`Pause ${item.title}`}
                      onClick={() => void updateCommitment(item.id, { active: !item.active })}
                      className="rounded px-2 py-1 text-[11px] text-text-secondary hover:bg-surface-subtle"
                    >
                      {item.active ? 'Pause' : 'Resume'}
                    </button>
                    <button
                      type="button"
                      aria-label={`Archive ${item.title}`}
                      onClick={() => {
                        void archiveCommitment(item.id).then(() =>
                          pushToast({
                            title: 'Commitment archived',
                            description: `${item.title} archived.`,
                            tone: 'info',
                          }),
                        );
                      }}
                      className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
                    >
                      <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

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
