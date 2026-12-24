import { useMemo, useState } from 'react';
import {
  CheckCircle2,
  ChevronRight,
  CreditCard,
  Eye,
  Home,
  Landmark,
  Pencil,
  Plus,
  Target,
  Upload,
} from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog, Drawer } from '@/components/shared/Dialog';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import {
  TwinRecordFormDrawer,
  type TwinRecordKind,
} from '@/features/data-collection/TwinRecordFormDrawer';
import { formatShortDate } from '@/lib/currency';
import type {
  AssetLiabilityItem,
  FinancialAccount,
  FinancialGoal,
  FinancialSnapshot,
} from '@/types/financial';

interface InspectTarget {
  title: string;
  subtitle: string;
  records: Array<{ label: string; valueMinor: number; meta: string }>;
}

export function FinancialTwinPage() {
  const {
    user,
    financialYear,
    accounts,
    assetsLiabilities,
    incomeSources,
    recurringCommitments,
    goals,
    snapshots,
    timeline,
    taxEstimate,
    twinPosition,
    getOverviewSummary,
    updateAccount,
    updateAssetOrLiability,
    updateGoal,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const [inspectTarget, setInspectTarget] = useState<InspectTarget | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [recordMenuOpen, setRecordMenuOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [recordKind, setRecordKind] = useState<TwinRecordKind>('asset');
  const [editingAccount, setEditingAccount] = useState<FinancialAccount | null>(null);
  const [editingAssetLiability, setEditingAssetLiability] = useState<AssetLiabilityItem | null>(
    null,
  );
  const [editingGoal, setEditingGoal] = useState<FinancialGoal | null>(null);

  const overview = useMemo(() => getOverviewSummary('fy'), [getOverviewSummary]);
  const activeAccounts = useMemo(() => accounts.filter((a) => !a.archived), [accounts]);
  const activeItems = useMemo(
    () => assetsLiabilities.filter((i) => !i.archived),
    [assetsLiabilities],
  );
  const activeGoals = useMemo(() => goals.filter((g) => !g.archived), [goals]);
  const activeCommitments = useMemo(
    () => recurringCommitments.filter((c) => c.active),
    [recurringCommitments],
  );

  const monthlyObligations = useMemo(
    () =>
      activeCommitments
        .filter((r) => r.cadence === 'Monthly')
        .reduce((s, r) => s + r.amountMinor, 0) + 4280000,
    [activeCommitments],
  );

  const projectedTaxAdjustedNetWorth =
    twinPosition.netWorth - taxEstimate.outstandingObligationMinor;

  const openNewRecord = (kind: TwinRecordKind) => {
    setRecordMenuOpen(false);
    setRecordKind(kind);
    setEditingAccount(null);
    setEditingAssetLiability(null);
    setEditingGoal(null);
    setFormOpen(true);
  };

  const accountColumns: DataTableColumn<FinancialAccount>[] = [
    {
      key: 'name',
      header: 'Account',
      render: (row) => (
        <div>
          <p className="font-medium text-text-primary">{row.name}</p>
          <p className="text-xs text-text-secondary">
            {row.institution} · {row.maskedNumber}
          </p>
        </div>
      ),
    },
    {
      key: 'type',
      header: 'Type',
      render: (row) => (
        <span className="text-xs capitalize text-text-secondary">
          {row.accountType.replace('_', ' ')}
        </span>
      ),
    },
    {
      key: 'balance',
      header: 'Balance',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.balanceMinor} currency={row.currency} />,
    },
    {
      key: 'provenance',
      header: 'Provenance',
      render: (row) => (
        <FinancialStatusIndicator
          label={row.provenance === 'user_declared' ? 'Declared' : 'Observed'}
          tone={row.provenance === 'user_declared' ? 'accent' : 'positive'}
        />
      ),
    },
    {
      key: 'manage',
      header: 'Manage',
      align: 'right',
      render: (row) => (
        <div className="inline-flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Edit ${row.name}`}
            onClick={() => {
              setRecordKind('account');
              setEditingAccount(row);
              setEditingAssetLiability(null);
              setEditingGoal(null);
              setFormOpen(true);
            }}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              updateAccount(row.id, { archived: true });
              pushToast({ title: 'Account archived', description: row.name, tone: 'info' });
            }}
          >
            Archive
          </Button>
        </div>
      ),
    },
  ];

  const snapshotColumns: DataTableColumn<FinancialSnapshot>[] = [
    {
      key: 'period',
      header: 'Period',
      render: (row) => <span className="font-medium text-text-primary">{row.periodLabel}</span>,
    },
    {
      key: 'income',
      header: 'Income',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.incomeMinor} />,
    },
    {
      key: 'expenditure',
      header: 'Expenditure',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.expenditureMinor} />,
    },
    {
      key: 'net',
      header: 'Net Cash Flow',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.netCashFlowMinor} className="text-positive" />,
    },
    {
      key: 'netWorth',
      header: 'Snapshot Net Worth',
      align: 'right',
      render: (row) => <FinancialValue amountMinor={row.netWorthMinor} className="font-semibold" />,
    },
  ];

  const openBalanceInspect = () => {
    setInspectTarget({
      title: 'Contributing Balance Sheet Records',
      subtitle: 'Accounts and declared assets/liabilities backing your Current Net Worth.',
      records: [
        ...activeAccounts.map((a) => ({
          label: a.name,
          valueMinor: a.balanceMinor,
          meta: `${a.institution} · ${a.provenance}`,
        })),
        ...activeItems.map((i) => ({
          label: i.name,
          valueMinor: i.kind === 'liability' ? -i.amountMinor : i.amountMinor,
          meta: `${i.category} · ${i.provenance}`,
        })),
      ],
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Digital Twin"
        description="Consolidated, provenance-tracked financial position across accounts, assets, liabilities, and goals."
        meta={
          <>
            <span>Last state update: 23 Dec 2026, 2:15 PM IST ({user.jurisdiction})</span>
            <span aria-hidden="true">·</span>
            <span>
              Projected tax-adjusted position (illustrative):{' '}
              <FinancialValue amountMinor={projectedTaxAdjustedNetWorth} />
            </span>
          </>
        }
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={openBalanceInspect}>
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              Inspect records
            </Button>
            <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload documents
            </Button>
            <Button variant="primary" size="md" onClick={() => setRecordMenuOpen(true)}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add record
            </Button>
          </>
        }
      />

      {/* Top Financial Position Metrics */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <FinancialMetricCard
          label="Current Net Worth"
          amountMinor={twinPosition.netWorth}
          provenance="calculated"
          footnote="Excludes projected future tax"
        />
        <FinancialMetricCard
          label="Total Assets"
          amountMinor={twinPosition.totalAssets}
          provenance="observed"
          footnote="Accounts + declared assets"
        />
        <FinancialMetricCard
          label="Recorded Liabilities"
          amountMinor={twinPosition.totalLiabilities}
          provenance="observed"
          footnote="Credit cards + declared loans"
        />
        <FinancialMetricCard
          label="Available Cash"
          amountMinor={twinPosition.availableCash}
          provenance="observed"
          footnote="Immediate checking & savings"
        />
        <FinancialMetricCard
          label="Monthly Obligations"
          amountMinor={monthlyObligations}
          provenance="observed"
          footnote="Card balance + scheduled cycle"
        />
      </section>

      {/* Accounts + Declared Assets & Liabilities */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-3 lg:col-span-7">
          <div>
            <h2 className="text-base font-semibold text-text-primary">Financial Accounts</h2>
            <p className="text-xs text-text-secondary">
              Bank, reserve, investment, and credit card accounts (not double-counted as separate assets)
            </p>
          </div>
          <DataTable
            caption="Financial accounts"
            columns={accountColumns}
            rows={activeAccounts}
            getRowKey={(a) => a.id}
          />
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-text-primary">
                Declared Assets & Liabilities
              </h2>
              <p className="text-xs text-text-secondary">
                Property, gold, vehicles, and loans
              </p>
            </div>
            <Button variant="ghost" size="sm" onClick={() => setRecordMenuOpen(true)}>
              + Declare
            </Button>
          </div>

          {activeItems.length === 0 ? (
            <div className="mt-4 rounded-md border border-dashed border-border bg-bg/50 p-5 text-center text-xs text-text-secondary">
              No non-account properties or loans declared yet. Use <strong>Add record</strong> to declare an asset or liability.
            </div>
          ) : (
            <ul className="mt-3 divide-y divide-border text-sm">
              {activeItems.map((item) => (
                <li key={item.id} className="flex items-start justify-between gap-3 py-3">
                  <div>
                    <p className="font-medium text-text-primary">{item.name}</p>
                    <p className="text-xs text-text-secondary">
                      {item.category} · {item.liquidityLabel}
                    </p>
                    <div className="mt-1.5 flex items-center gap-2">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setRecordKind(item.kind);
                          setEditingAssetLiability(item);
                          setEditingAccount(null);
                          setEditingGoal(null);
                          setFormOpen(true);
                        }}
                      >
                        Edit
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          updateAssetOrLiability(item.id, { archived: true });
                          pushToast({
                            title: `${item.kind === 'asset' ? 'Asset' : 'Liability'} archived`,
                            description: item.name,
                            tone: 'info',
                          });
                        }}
                      >
                        Archive
                      </Button>
                    </div>
                  </div>
                  <div className="text-right">
                    <FinancialValue
                      amountMinor={item.kind === 'liability' ? -item.amountMinor : item.amountMinor}
                      className={item.kind === 'liability' ? 'text-negative' : 'text-text-primary'}
                    />
                    <div className="mt-1">
                      <FinancialStatusIndicator
                        label={item.kind === 'asset' ? 'Asset' : 'Liability'}
                        tone={item.kind === 'asset' ? 'positive' : 'warning'}
                      />
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Income Sources, Goals, Data Completeness */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <h2 className="text-sm font-semibold text-text-primary">Active Income Sources</h2>
          <ul className="mt-3 divide-y divide-border text-xs">
            {incomeSources.filter((s) => s.active).map((src) => (
              <li key={src.id} className="flex items-baseline justify-between py-2.5">
                <div>
                  <p className="font-medium text-text-primary">{src.name}</p>
                  <p className="text-text-secondary">
                    {src.paymentFrequency} · Expected{' '}
                    <FinancialValue amountMinor={src.netExpectedMinor} />
                  </p>
                </div>
                <FinancialValue amountMinor={src.ytdAmountMinor} className="font-semibold" />
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Financial Goals</h2>
            <Button variant="ghost" size="sm" onClick={() => openNewRecord('goal')}>
              + Goal
            </Button>
          </div>
          <ul className="mt-3 space-y-3.5">
            {activeGoals.map((goal) => {
              const pct =
                goal.targetAmountMinor > 0
                  ? Math.min(
                      100,
                      Math.round((goal.currentAmountMinor / goal.targetAmountMinor) * 100),
                    )
                  : 0;
              return (
                <li key={goal.id}>
                  <div className="flex items-baseline justify-between text-xs">
                    <button
                      type="button"
                      onClick={() => {
                        setRecordKind('goal');
                        setEditingGoal(goal);
                        setEditingAccount(null);
                        setEditingAssetLiability(null);
                        setFormOpen(true);
                      }}
                      className="font-medium text-text-primary hover:text-accent"
                    >
                      {goal.title}
                    </button>
                    <div className="flex items-center gap-2">
                      <span className="tabular-nums text-text-secondary">{pct}%</span>
                      <button
                        type="button"
                        onClick={() => {
                          updateGoal(goal.id, { archived: true });
                          pushToast({ title: 'Goal archived', description: goal.title, tone: 'info' });
                        }}
                        className="text-[11px] text-text-secondary hover:text-negative"
                      >
                        Archive
                      </button>
                    </div>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
                    <div className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
                  </div>
                  <p className="mt-1 text-[11px] text-text-secondary tabular-nums">
                    <FinancialValue amountMinor={goal.currentAmountMinor} /> /{' '}
                    <FinancialValue amountMinor={goal.targetAmountMinor} /> · Target{' '}
                    {formatShortDate(goal.targetDate)}
                  </p>
                </li>
              );
            })}
          </ul>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-text-primary">Twin Data Completeness</h2>
            <span className="text-xs font-semibold text-accent tabular-nums">
              {overview.dataCompletenessPercent}%
            </span>
          </div>
          <p className="mt-1 text-xs text-text-secondary">
            Derived dynamically from connected sources, verified documents, and reviewed transactions.
          </p>
          <ul className="mt-3 space-y-2 text-xs text-text-secondary">
            {overview.completenessNotes.map((note) => (
              <li key={note} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Recurring Commitments + State Timeline */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-5">
          <h2 className="text-base font-semibold text-text-primary">Recurring Commitments</h2>
          <ul className="mt-3 divide-y divide-border text-xs">
            {activeCommitments.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-2 py-2.5">
                <div>
                  <p className="font-medium text-text-primary">{item.title}</p>
                  <p className="text-text-secondary">
                    {item.cadence} · Next: {formatShortDate(item.nextDueDate)}
                  </p>
                </div>
                <FinancialValue amountMinor={item.amountMinor} className="font-semibold" />
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-lg border border-border bg-surface p-5 shadow-xs lg:col-span-7">
          <h2 className="text-base font-semibold text-text-primary">Financial State Timeline</h2>
          <p className="mt-0.5 text-xs text-text-secondary">
            Chronological provenance log of state updates and reconciliations
          </p>
          <ol className="mt-4 space-y-4 border-l border-border pl-4">
            {timeline.map((evt) => (
              <li key={evt.id} className="relative">
                <span
                  aria-hidden="true"
                  className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-surface bg-accent"
                />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-text-primary">{evt.title}</p>
                  <FinancialStatusIndicator label={evt.impactLabel} tone={evt.tone} />
                </div>
                <p className="mt-1 text-xs text-text-secondary">{evt.detail}</p>
                <p className="mt-1 text-[11px] text-text-secondary">
                  {formatShortDate(evt.timestamp)} · Source: {evt.source}
                </p>
              </li>
            ))}
          </ol>
        </section>
      </div>

      {/* Historical Financial Snapshots */}
      <section className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-text-primary">
            Historical Financial Snapshots ({financialYear})
          </h2>
          <p className="text-xs text-text-secondary">
            Monthly observed state progression backing forecasts and optimisation baselines
          </p>
        </div>
        <DataTable
          caption="Historical financial snapshots"
          columns={snapshotColumns}
          rows={snapshots}
          getRowKey={(s) => s.id}
        />
      </section>

      {/* Add Financial Record Menu Dialog */}
      <Dialog
        open={recordMenuOpen}
        onOpenChange={setRecordMenuOpen}
        title="Add financial record"
        description="Select the type of information you want to declare."
      >
        <div className="divide-y divide-border rounded-lg border border-border">
          {[
            {
              kind: 'account' as TwinRecordKind,
              title: 'Financial account',
              subtitle: 'Bank accounts, deposits and cash holdings',
              icon: Landmark,
            },
            {
              kind: 'asset' as TwinRecordKind,
              title: 'Asset',
              subtitle: 'Property, gold, vehicles and investments',
              icon: Home,
            },
            {
              kind: 'liability' as TwinRecordKind,
              title: 'Liability',
              subtitle: 'Loans, credit card debt and borrowings',
              icon: CreditCard,
            },
            {
              kind: 'goal' as TwinRecordKind,
              title: 'Financial goal',
              subtitle: 'Savings targets and future financial plans',
              icon: Target,
            },
          ].map((opt) => {
            const Icon = opt.icon;
            return (
              <button
                key={opt.kind}
                type="button"
                onClick={() => openNewRecord(opt.kind)}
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

      <Drawer
        open={Boolean(inspectTarget)}
        onOpenChange={(open) => {
          if (!open) setInspectTarget(null);
        }}
        title={inspectTarget?.title ?? 'Inspect Records'}
        description={inspectTarget?.subtitle}
      >
        {inspectTarget && (
          <ul className="divide-y divide-border text-sm">
            {inspectTarget.records.map((rec) => (
              <li key={rec.label} className="flex items-start justify-between gap-3 py-3">
                <div>
                  <p className="font-medium text-text-primary">{rec.label}</p>
                  <p className="text-xs text-text-secondary">{rec.meta}</p>
                </div>
                <FinancialValue amountMinor={rec.valueMinor} className="font-semibold" />
              </li>
            ))}
          </ul>
        )}
      </Drawer>

      <FinancialDocumentUploadDrawer
        open={uploadOpen}
        onOpenChange={setUploadOpen}
        entryPoint="financial-twin"
      />

      <TwinRecordFormDrawer
        open={formOpen}
        onOpenChange={setFormOpen}
        recordKind={recordKind}
        editingAccount={editingAccount}
        editingAssetLiability={editingAssetLiability}
        editingGoal={editingGoal}
      />
    </div>
  );
}
