import { useEffect, useMemo, useState } from 'react';
import { ArrowUpDown, Plus, Trash2, Upload } from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { FilterControl } from '@/components/shared/FilterControl';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { Pagination } from '@/components/shared/Pagination';
import { SearchField } from '@/components/shared/SearchField';
import { EmptyState, ErrorState, LoadingSkeleton } from '@/components/shared/StateFeedback';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { TransactionFormDrawer } from '@/features/data-collection/TransactionFormDrawer';
import { TransactionDetailsDrawer } from '@/features/transactions/TransactionDetailsDrawer';
import { formatShortDate } from '@/lib/currency';
import { cn } from '@/lib/utils';
import type { Transaction, TransactionType } from '@/types/financial';

const PAGE_SIZE = 20;

const TYPE_LABEL: Record<TransactionType, string> = {
  income: 'Income',
  essential_expense: 'Essential',
  discretionary_expense: 'Discretionary',
  recurring_commitment: 'Recurring',
  internal_transfer: 'Internal Transfer',
  investment_allocation: 'Investment Allocation',
  debt_repayment: 'Debt Repayment',
};

export function TransactionsPage() {
  const {
    accounts,
    categories,
    transactions,
    transactionsPagination,
    transactionsLoading,
    transactionsError,
    loadTransactionsData,
    updateTransaction,
    archiveTransaction,
    bulkUpdateTransactions,
  } = useFinancialStore();

  const [search, setSearch] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [accountFilter, setAccountFilter] = useState('all');
  const [typeFilter, setTypeFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState<'transaction_date' | 'amount' | 'created_at'>(
    'transaction_date',
  );
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkCategoryId, setBulkCategoryId] = useState('');
  const [activeTxnId, setActiveTxnId] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [editingManualTxn, setEditingManualTxn] = useState<Transaction | null>(null);
  const { pushToast } = useToast();

  const queryParams = useMemo(
    () => ({
      page,
      page_size: PAGE_SIZE,
      search: search.trim() || undefined,
      start_date: dateFrom || undefined,
      end_date: dateTo || undefined,
      category_id: categoryFilter !== 'all' ? categoryFilter : undefined,
      account_id: accountFilter !== 'all' ? accountFilter : undefined,
      transaction_type: typeFilter !== 'all' ? typeFilter : undefined,
      verification_status: statusFilter !== 'all' ? statusFilter : undefined,
      sort_by: sortBy,
      sort_order: sortDir,
    }),
    [
      page,
      search,
      dateFrom,
      dateTo,
      categoryFilter,
      accountFilter,
      typeFilter,
      statusFilter,
      sortBy,
      sortDir,
    ],
  );

  useEffect(() => {
    const timer = globalThis.setTimeout(() => {
      void loadTransactionsData(queryParams);
    }, 150);
    return () => globalThis.clearTimeout(timer);
  }, [loadTransactionsData, queryParams]);

  useEffect(() => {
    if (!bulkCategoryId && categories.length > 0) {
      setBulkCategoryId(categories[0]!.id);
    }
  }, [categories, bulkCategoryId]);

  const activeTxn = useMemo(
    () => transactions.find((t) => t.id === activeTxnId) ?? null,
    [transactions, activeTxnId],
  );

  const toggleSort = (col: 'transaction_date' | 'amount' | 'created_at') => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('desc');
    }
    setPage(1);
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleBulkApply = async () => {
    if (selectedIds.length === 0 || !bulkCategoryId) return;
    try {
      await bulkUpdateTransactions(selectedIds, bulkCategoryId, 'corrected');
      pushToast({
        title: 'Categories updated',
        description: `${selectedIds.length} transaction(s) updated in PostgreSQL.`,
        tone: 'positive',
      });
      setSelectedIds([]);
    } catch {
      pushToast({
        title: 'Update failed',
        description: 'Could not update selected transactions.',
        tone: 'negative',
      });
    }
  };

  const columns: DataTableColumn<Transaction>[] = [
    {
      key: 'select',
      header: 'Select',
      render: (row) => (
        <input
          type="checkbox"
          aria-label={`Select ${row.description}`}
          checked={selectedIds.includes(row.id)}
          onClick={(e) => e.stopPropagation()}
          onChange={() => toggleSelect(row.id)}
        />
      ),
    },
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
        <div className="min-w-[200px]">
          <p className="font-medium text-text-primary">{row.description}</p>
          <p className="text-[11px] text-text-secondary">{row.provenance.replace(/_/g, ' ')}</p>
        </div>
      ),
    },
    {
      key: 'account',
      header: 'Account',
      render: (row) => <span className="text-xs text-text-secondary">{row.accountName}</span>,
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => <span className="text-xs text-text-primary">{row.category}</span>,
    },
    {
      key: 'type',
      header: 'Type',
      render: (row) => (
        <span className="text-xs text-text-secondary">{TYPE_LABEL[row.transactionType]}</span>
      ),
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
        <div className="flex items-center gap-2">
          <FinancialStatusIndicator
            label={
              row.reviewStatus === 'verified'
                ? 'Verified'
                : row.reviewStatus === 'corrected'
                  ? 'Corrected'
                  : 'Needs review'
            }
            tone={
              row.reviewStatus === 'verified'
                ? 'positive'
                : row.reviewStatus === 'corrected'
                  ? 'accent'
                  : 'warning'
            }
          />
          <button
            type="button"
            aria-label={`Archive ${row.description}`}
            onClick={(e) => {
              e.stopPropagation();
              void archiveTransaction(row.id)
                .then(() =>
                  pushToast({
                    title: 'Transaction archived',
                    description: `${row.description} archived.`,
                    tone: 'info',
                  }),
                )
                .catch(() =>
                  pushToast({
                    title: 'Archive failed',
                    description: 'Could not archive transaction.',
                    tone: 'negative',
                  }),
                );
            }}
            className="rounded p-1 text-text-secondary hover:bg-surface-subtle hover:text-negative"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Transactions"
        description="Server-paginated PostgreSQL ledger with atomic internal transfers and provenance tracking."
        meta={<span>{transactionsPagination.total} matching records</span>}
        actions={
          <>
            <Button variant="secondary" size="md" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Import statement
            </Button>
            <Button
              variant="primary"
              size="md"
              onClick={() => {
                setEditingManualTxn(null);
                setFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add transaction
            </Button>
          </>
        }
      />

      {/* Filters */}
      <div className="rounded-lg border border-border bg-surface p-4 shadow-xs">
        <div className="grid gap-3 md:grid-cols-6">
          <SearchField
            value={search}
            onChange={(val) => {
              setSearch(val);
              setPage(1);
            }}
            placeholder="Search description..."
            ariaLabel="Search transactions"
            className="md:col-span-2"
          />

          <FilterControl
            label="Account"
            value={accountFilter}
            onChange={(v) => {
              setAccountFilter(v);
              setPage(1);
            }}
            options={[
              { value: 'all', label: 'All accounts' },
              ...accounts.map((a) => ({ value: a.id, label: a.name })),
            ]}
          />

          <FilterControl
            label="Category"
            value={categoryFilter}
            onChange={(v) => {
              setCategoryFilter(v);
              setPage(1);
            }}
            options={[
              { value: 'all', label: 'All categories' },
              ...categories.map((c) => ({ value: c.id, label: c.name })),
            ]}
          />

          <FilterControl
            label="Type"
            value={typeFilter}
            onChange={(v) => {
              setTypeFilter(v);
              setPage(1);
            }}
            options={[
              { value: 'all', label: 'All types' },
              { value: 'income', label: 'Income' },
              { value: 'essential_expense', label: 'Essential' },
              { value: 'discretionary_expense', label: 'Discretionary' },
              { value: 'internal_transfer', label: 'Internal Transfer' },
              { value: 'investment_allocation', label: 'Investment' },
              { value: 'debt_repayment', label: 'Debt Repayment' },
            ]}
          />

          <FilterControl
            label="Status"
            value={statusFilter}
            onChange={(v) => {
              setStatusFilter(v);
              setPage(1);
            }}
            options={[
              { value: 'all', label: 'All statuses' },
              { value: 'verified', label: 'Verified' },
              { value: 'needs_review', label: 'Needs review' },
              { value: 'corrected', label: 'Corrected' },
            ]}
          />
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-border pt-3 text-xs">
          <Button variant="ghost" size="sm" onClick={() => toggleSort('transaction_date')}>
            <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
            Sort: Date ({sortBy === 'transaction_date' ? sortDir : 'desc'})
          </Button>
          <Button variant="ghost" size="sm" onClick={() => toggleSort('amount')}>
            <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
            Sort: Amount ({sortBy === 'amount' ? sortDir : 'desc'})
          </Button>
          <div className="flex items-center gap-2">
            <label htmlFor="txn-from" className="text-text-secondary">
              From
            </label>
            <input
              id="txn-from"
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="rounded-md border border-border bg-surface px-2 py-1 text-xs"
            />
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="txn-to" className="text-text-secondary">
              To
            </label>
            <input
              id="txn-to"
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="rounded-md border border-border bg-surface px-2 py-1 text-xs"
            />
          </div>
          {(search ||
            dateFrom ||
            dateTo ||
            categoryFilter !== 'all' ||
            accountFilter !== 'all' ||
            typeFilter !== 'all' ||
            statusFilter !== 'all') && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearch('');
                setDateFrom('');
                setDateTo('');
                setCategoryFilter('all');
                setAccountFilter('all');
                setTypeFilter('all');
                setStatusFilter('all');
                setPage(1);
              }}
            >
              Reset filters
            </Button>
          )}
        </div>
      </div>

      {/* Bulk action bar */}
      {selectedIds.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-accent/25 bg-accent-subtle px-4 py-2.5 text-xs">
          <span className="font-medium text-text-primary">
            {selectedIds.length} transaction(s) selected
          </span>
          <div className="flex items-center gap-2">
            <select
              value={bulkCategoryId}
              onChange={(e) => setBulkCategoryId(e.target.value)}
              className="rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs"
            >
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <Button variant="primary" size="sm" onClick={() => void handleBulkApply()}>
              Apply category
            </Button>
          </div>
        </div>
      )}

      {/* Table */}
      <div className="rounded-lg border border-border bg-surface shadow-xs">
        {transactionsLoading && transactions.length === 0 ? (
          <div className="space-y-2 p-6">
            <LoadingSkeleton className="h-8 w-full" />
            <LoadingSkeleton className="h-8 w-full" />
            <LoadingSkeleton className="h-8 w-full" />
          </div>
        ) : transactionsError && transactions.length === 0 ? (
          <ErrorState
            title="Unable to load transactions"
            description={transactionsError}
            onRetry={() => void loadTransactionsData(queryParams)}
          />
        ) : transactions.length === 0 ? (
          <EmptyState
            title="No transactions found"
            description="No PostgreSQL transactions match your current filters, or your ledger is empty."
            action={
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  setEditingManualTxn(null);
                  setFormOpen(true);
                }}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add transaction
              </Button>
            }
          />
        ) : (
          <>
            <DataTable
              caption="Transactions"
              columns={columns}
              rows={transactions}
              getRowKey={(row) => row.id}
              onRowClick={(row) => setActiveTxnId(row.id)}
            />
            <div className="border-t border-border px-4 py-3">
              <Pagination
                page={transactionsPagination.page}
                totalPages={Math.max(1, transactionsPagination.totalPages)}
                totalItems={transactionsPagination.total}
                onPageChange={setPage}
              />
            </div>
          </>
        )}
      </div>

      <TransactionDetailsDrawer
        transaction={activeTxn}
        categories={categories.map((c) => c.name)}
        onClose={() => setActiveTxnId(null)}
        onEditManualTransaction={(txn) => {
          setActiveTxnId(null);
          setEditingManualTxn(txn);
          setFormOpen(true);
        }}
        onUpdateTransaction={(id, categoryName, reviewStatus) => {
          const cat = categories.find((c) => c.name === categoryName);
          void updateTransaction(id, {
            category: categoryName,
            categoryId: cat?.id ?? null,
            reviewStatus,
          })
            .then(() => {
              pushToast({
                title: 'Transaction updated',
                description: `Saved as ${reviewStatus.replace('_', ' ')} (${categoryName}).`,
                tone: 'positive',
              });
            })
            .catch(() => {
              pushToast({
                title: 'Update failed',
                description: 'Could not save transaction changes.',
                tone: 'negative',
              });
            });
        }}
      />

      <TransactionFormDrawer
        open={formOpen}
        onOpenChange={setFormOpen}
        editingTransaction={editingManualTxn}
      />

      <FinancialDocumentUploadDrawer
        open={importOpen}
        onOpenChange={setImportOpen}
        entryPoint="transactions"
      />
    </div>
  );
}
