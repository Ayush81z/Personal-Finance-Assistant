import { useEffect, useState } from 'react';
import {
  Archive,
  ChevronDown,
  Edit2,
  Plus,
  Target,
  Upload,
} from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { Dialog } from '@/components/shared/Dialog';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/shared/DropdownMenu';
import { FinancialMetricCard } from '@/components/shared/FinancialMetricCard';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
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
} from '@/types/financial';

export function FinancialTwinPage() {
  const {
    accounts,
    assetsLiabilities,
    goals,
    twinState,
    twinPosition,
    twinLoading,
    twinError,
    loadTwinData,
    allocateGoalFunds,
    archiveAccount,
    archiveAssetOrLiability,
    archiveGoal,
  } = useFinancialStore();
  const { pushToast } = useToast();

  useEffect(() => {
    void loadTwinData();
  }, [loadTwinData]);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [recordKind, setRecordKind] = useState<TwinRecordKind>('account');
  const [editingAccount, setEditingAccount] = useState<FinancialAccount | null>(null);
  const [editingItem, setEditingItem] = useState<AssetLiabilityItem | null>(null);
  const [editingGoal, setEditingGoal] = useState<FinancialGoal | null>(null);

  const [allocGoal, setAllocGoal] = useState<FinancialGoal | null>(null);
  const [allocAccountId, setAllocAccountId] = useState('');
  const [allocRupees, setAllocRupees] = useState('');
  const [allocDate, setAllocDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [allocSubmitting, setAllocSubmitting] = useState(false);
  const [allocError, setAllocError] = useState<string | null>(null);

  const assets = assetsLiabilities.filter((i) => i.kind === 'asset');
  const liabilities = assetsLiabilities.filter((i) => i.kind === 'liability');

  const openCreate = (kind: TwinRecordKind) => {
    setRecordKind(kind);
    setEditingAccount(null);
    setEditingItem(null);
    setEditingGoal(null);
    setFormOpen(true);
  };

  const handleAllocateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!allocGoal) return;
    setAllocError(null);
    const minor = Math.round(Number(allocRupees || 0) * 100);
    if (!allocAccountId || minor <= 0) {
      setAllocError('Select an account and enter a positive amount.');
      return;
    }
    setAllocSubmitting(true);
    try {
      await allocateGoalFunds(allocGoal.id, allocAccountId, minor, allocDate);
      pushToast({
        title: 'Funds allocated',
        description: `Allocated to ${allocGoal.title} in PostgreSQL.`,
        tone: 'positive',
      });
      setAllocGoal(null);
    } catch (err) {
      setAllocError(formatApiErrorMessage(err, 'Unable to allocate funds.'));
    } finally {
      setAllocSubmitting(false);
    }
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
      header: 'Recorded / Ledger Balance',
      align: 'right',
      render: (row) => (
        <div className="text-right">
          <FinancialValue
            amountMinor={row.balanceMinor}
            currency={row.currency}
            className="font-semibold text-text-primary"
          />
          <p className="text-[11px] text-text-secondary">
            {formatShortDate(row.balanceDate)} · {row.provenance.replace(/_/g, ' ')}
          </p>
        </div>
      ),
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      render: (row) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            aria-label={`Edit ${row.name}`}
            onClick={() => {
              setRecordKind('account');
              setEditingAccount(row);
              setEditingItem(null);
              setEditingGoal(null);
              setFormOpen(true);
            }}
            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-text-primary"
          >
            <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            aria-label={`Archive ${row.name}`}
            onClick={() => void archiveAccount(row.id)}
            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
          >
            <Archive className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Digital Twin"
        description="Structured PostgreSQL state of your accounts, assets, liabilities, and goals without double counting."
        meta={
          twinState ? (
            <>
              <span>As of {formatShortDate(twinState.as_of)}</span>
              <span aria-hidden="true">·</span>
              <FinancialStatusIndicator label="Recorded State" tone="positive" />
            </>
          ) : undefined
        }
        actions={
          <>
            <Button variant="secondary" size="md" onClick={() => setUploadOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload documents
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="primary" size="md">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add record
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent>
                <DropdownMenuItem onSelect={() => openCreate('account')}>
                  Financial account
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => openCreate('asset')}>Asset</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => openCreate('liability')}>
                  Liability
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => openCreate('goal')}>
                  Financial goal
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        }
      />

      {twinLoading && !twinState ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
          <LoadingSkeleton className="h-28" />
        </div>
      ) : twinError && !twinState ? (
        <ErrorState
          title="Unable to load Financial Digital Twin"
          description={twinError}
          onRetry={() => void loadTwinData()}
        />
      ) : (
        <>
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <FinancialMetricCard
              label="Recorded Net Worth"
              amountMinor={twinPosition.netWorthMinor}
              provenance="calculated"
            />
            <FinancialMetricCard
              label="Total Assets (incl. cash)"
              amountMinor={twinPosition.totalAssetsMinor}
              provenance="observed"
            />
            <FinancialMetricCard
              label="Total Liabilities"
              amountMinor={twinPosition.totalLiabilitiesMinor}
              provenance="observed"
            />
            <FinancialMetricCard
              label="Available Cash"
              amountMinor={twinPosition.availableCashMinor}
              provenance="calculated"
              footnote={`Reserved for goals: ₹${(
                twinPosition.reservedCashMinor / 100
              ).toLocaleString('en-IN')}`}
            />
          </section>

          {twinState?.missing_or_stale_info.length ? (
            <div className="rounded-lg border border-warning/25 bg-warning-subtle/40 px-4 py-3 text-xs">
              <p className="font-semibold text-warning">Missing or Stale Information</p>
              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-text-secondary">
                {twinState.missing_or_stale_info.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {/* Accounts */}
          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-text-primary">Financial Accounts</h2>
              <Button variant="ghost" size="sm" onClick={() => openCreate('account')}>
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add account
              </Button>
            </div>
            {accounts.length === 0 ? (
              <EmptyState
                title="No financial accounts recorded"
                description="Add a savings, checking, investment, or credit card account."
              />
            ) : (
              <DataTable
                caption="Financial accounts"
                columns={accountColumns}
                rows={accounts}
                getRowKey={(r) => r.id}
              />
            )}
          </section>

          {/* Assets & Liabilities */}
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold text-text-primary">Declared Assets</h2>
                <Button variant="ghost" size="sm" onClick={() => openCreate('asset')}>
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add asset
                </Button>
              </div>
              {assets.length === 0 ? (
                <EmptyState
                  title="No assets declared"
                  description="Declare property, gold, equity, or other assets."
                />
              ) : (
                <ul className="divide-y divide-border">
                  {assets.map((item) => (
                    <li key={item.id} className="flex items-center justify-between py-3 text-xs">
                      <div>
                        <p className="font-medium text-text-primary">{item.name}</p>
                        <p className="text-text-secondary">
                          {item.category} · {item.ownershipPercent ?? 100}% ownership ·{' '}
                          {formatShortDate(item.valuationDate)}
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
                          aria-label={`Edit ${item.name}`}
                          onClick={() => {
                            setRecordKind('asset');
                            setEditingItem(item);
                            setEditingAccount(null);
                            setEditingGoal(null);
                            setFormOpen(true);
                          }}
                          className="rounded p-1 text-text-secondary hover:bg-surface-subtle"
                        >
                          <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Archive ${item.name}`}
                          onClick={() => void archiveAssetOrLiability(item.id, 'asset')}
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
                <h2 className="text-base font-semibold text-text-primary">Liabilities</h2>
                <Button variant="ghost" size="sm" onClick={() => openCreate('liability')}>
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add liability
                </Button>
              </div>
              {liabilities.length === 0 ? (
                <EmptyState
                  title="No liabilities recorded"
                  description="Declare loans or credit liabilities to calculate net worth."
                />
              ) : (
                <ul className="divide-y divide-border">
                  {liabilities.map((item) => (
                    <li key={item.id} className="flex items-center justify-between py-3 text-xs">
                      <div>
                        <p className="font-medium text-text-primary">{item.name}</p>
                        <p className="text-text-secondary">
                          {item.lender} · {item.interestRatePercent ?? 0}% p.a. ·{' '}
                          {formatShortDate(item.valuationDate)}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <FinancialValue
                          amountMinor={item.amountMinor}
                          currency={item.currency}
                          className="font-semibold text-negative"
                        />
                        <button
                          type="button"
                          aria-label={`Edit ${item.name}`}
                          onClick={() => {
                            setRecordKind('liability');
                            setEditingItem(item);
                            setEditingAccount(null);
                            setEditingGoal(null);
                            setFormOpen(true);
                          }}
                          className="rounded p-1 text-text-secondary hover:bg-surface-subtle"
                        >
                          <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Archive ${item.name}`}
                          onClick={() => void archiveAssetOrLiability(item.id, 'liability')}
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

          {/* Financial Goals */}
          <section className="rounded-lg border border-border bg-surface p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-text-primary">Financial Goals</h2>
              <Button variant="ghost" size="sm" onClick={() => openCreate('goal')}>
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add goal
              </Button>
            </div>
            {goals.length === 0 ? (
              <EmptyState
                title="No financial goals created"
                description="Create a goal and allocate cash from an account."
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {goals.map((goal) => {
                  const pct =
                    goal.targetAmountMinor > 0
                      ? Math.min(
                          100,
                          Math.round((goal.currentAmountMinor / goal.targetAmountMinor) * 100),
                        )
                      : 0;
                  return (
                    <div key={goal.id} className="rounded-md border border-border p-4 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-text-primary">{goal.title}</p>
                          <p className="text-text-secondary">
                            Target {formatShortDate(goal.targetDate)} · {goal.priority} priority
                          </p>
                        </div>
                        <FinancialStatusIndicator label={goal.statusLabel} tone="accent" />
                      </div>
                      <div className="mt-3 flex items-center justify-between">
                        <span>
                          Allocated:{' '}
                          <FinancialValue
                            amountMinor={goal.currentAmountMinor}
                            currency={goal.currency}
                            className="font-semibold"
                          />
                        </span>
                        <span>
                          Target:{' '}
                          <FinancialValue
                            amountMinor={goal.targetAmountMinor}
                            currency={goal.currency}
                            className="font-semibold"
                          />
                        </span>
                      </div>
                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-surface-subtle">
                        <div className="h-full bg-accent" style={{ width: `${pct}%` }} />
                      </div>
                      <div className="mt-3 flex items-center justify-between">
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={accounts.length === 0}
                          onClick={() => {
                            setAllocGoal(goal);
                            setAllocAccountId(accounts[0]?.id ?? '');
                            setAllocRupees('');
                            setAllocError(null);
                          }}
                        >
                          <Target className="h-3.5 w-3.5" aria-hidden="true" />
                          Allocate funds
                        </Button>
                        <div className="flex gap-1">
                          <button
                            type="button"
                            aria-label={`Edit ${goal.title}`}
                            onClick={() => {
                              setRecordKind('goal');
                              setEditingGoal(goal);
                              setEditingAccount(null);
                              setEditingItem(null);
                              setFormOpen(true);
                            }}
                            className="rounded p-1 text-text-secondary hover:bg-surface-subtle"
                          >
                            <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            aria-label={`Archive ${goal.title}`}
                            onClick={() => void archiveGoal(goal.id)}
                            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
                          >
                            <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </>
      )}

      {/* Goal Allocation Dialog */}
      <Dialog
        open={Boolean(allocGoal)}
        onOpenChange={(o) => !o && setAllocGoal(null)}
        title={`Allocate funds to ${allocGoal?.title ?? 'Goal'}`}
        description="Allocations reserve cash in PostgreSQL and prevent over-allocating beyond unreserved account funds."
      >
        <form onSubmit={handleAllocateSubmit} className="space-y-4">
          {allocError && (
            <p role="alert" className="rounded-md bg-negative-subtle px-3 py-2 text-xs text-negative">
              {allocError}
            </p>
          )}
          <div>
            <label htmlFor="alloc-acc" className="block text-xs font-medium text-text-primary">
              Source account
            </label>
            <select
              id="alloc-acc"
              value={allocAccountId}
              onChange={(e) => setAllocAccountId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              {accounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="alloc-amt" className="block text-xs font-medium text-text-primary">
                Amount (INR)
              </label>
              <input
                id="alloc-amt"
                type="number"
                min="1"
                step="0.01"
                required
                value={allocRupees}
                onChange={(e) => setAllocRupees(e.target.value)}
                className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="alloc-date" className="block text-xs font-medium text-text-primary">
                Allocation date
              </label>
              <input
                id="alloc-date"
                type="date"
                required
                value={allocDate}
                onChange={(e) => setAllocDate(e.target.value)}
                className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setAllocGoal(null)}>
              Cancel
            </Button>
            <Button type="submit" disabled={allocSubmitting}>
              {allocSubmitting ? 'Allocating...' : 'Confirm allocation'}
            </Button>
          </div>
        </form>
      </Dialog>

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
        editingAssetLiability={editingItem}
        editingGoal={editingGoal}
      />
    </div>
  );
}
