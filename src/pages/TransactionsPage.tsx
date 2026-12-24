import { useMemo, useState } from 'react';
import { ArrowUpDown, Plus, Upload } from 'lucide-react';
import { DataTable, type DataTableColumn } from '@/components/shared/DataTable';
import { EmptyState } from '@/components/shared/StateFeedback';
import { FilterControl } from '@/components/shared/FilterControl';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { PageHeader } from '@/components/shared/PageHeader';
import { Pagination } from '@/components/shared/Pagination';
import { SearchField } from '@/components/shared/SearchField';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import { TransactionFormDrawer } from '@/features/data-collection/TransactionFormDrawer';
import { TransactionDetailsDrawer } from '@/features/transactions/TransactionDetailsDrawer';
import { formatShortDate } from '@/lib/currency';
import { cn } from '@/lib/utils';
import { isConsumptionExpenditure } from '@/services/financialStoreLogic';
import type { ReviewStatus, Transaction, TransactionType } from '@/types/financial';

const PAGE_SIZE = 8;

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
  const { transactions, updateTransaction, bulkUpdateTransactions } = useFinancialStore();
  const [search, setSearch] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [accountFilter, setAccountFilter] = useState('all');
  const [typeFilter, setTypeFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState<'date' | 'amount' | 'description'>('date');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkCategory, setBulkCategory] = useState('Professional Expense');
  const [activeTxnId, setActiveTxnId] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [editingManualTxn, setEditingManualTxn] = useState<Transaction | null>(null);
  const { pushToast } = useToast();

  const categories = useMemo(() => {
    const base = new Set(transactions.map((t) => t.category));
    base.add('Professional Expense');
    base.add('Eligible 80D Candidate');
    return Array.from(base).sort();
  }, [transactions]);

  const accounts = useMemo(
    () => Array.from(new Set(transactions.map((t) => t.accountName))).sort(),
    [transactions],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return transactions
      .filter((t) => {
        if (
          q &&
          !t.description.toLowerCase().includes(q) &&
          !t.originalDescription.toLowerCase().includes(q) &&
          !t.category.toLowerCase().includes(q)
        ) {
          return false;
        }
        if (dateFrom && t.date < dateFrom) return false;
        if (dateTo && t.date > dateTo) return false;
        if (categoryFilter !== 'all' && t.category !== categoryFilter) return false;
        if (accountFilter !== 'all' && t.accountName !== accountFilter) return false;
        if (typeFilter !== 'all' && t.transactionType !== typeFilter) return false;
        if (statusFilter !== 'all' && t.reviewStatus !== statusFilter) return false;
        return true;
      })
      .sort((a, b) => {
        const mult = sortDir === 'asc' ? 1 : -1;
        if (sortBy === 'amount') return (a.amountMinor - b.amountMinor) * mult;
        if (sortBy === 'description') return a.description.localeCompare(b.description) * mult;
        return a.date.localeCompare(b.date) * mult;
      });
  }, [
    transactions,
    search,
    dateFrom,
    dateTo,
    categoryFilter,
    accountFilter,
    typeFilter,
    statusFilter,
    sortBy,
    sortDir,
  ]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const activeTransaction = useMemo(
    () => transactions.find((t) => t.id === activeTxnId) ?? null,
    [transactions, activeTxnId],
  );

  const summaryTotals = useMemo(() => {
    let inflow = 0;
    let outflow = 0;
    let transfers = 0;
    for (const t of filtered) {
      if (t.transactionType === 'internal_transfer') {
        transfers += Math.abs(t.amountMinor);
      } else if (t.transactionType === 'income') {
        inflow += t.amountMinor;
      } else if (isConsumptionExpenditure(t.transactionType)) {
        outflow += Math.abs(t.amountMinor);
      }
    }
    return { inflow, outflow, transfers };
  }, [filtered]);

  const toggleRowSelection = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleBulkCategoryApply = () => {
    if (selectedIds.length === 0) return;
    bulkUpdateTransactions(selectedIds, bulkCategory, 'corrected');
    pushToast({
      title: 'Bulk category updated',
      description: `Updated ${selectedIds.length} transaction(s) to "${bulkCategory}".`,
      tone: 'positive',
    });
    setSelectedIds([]);
  };

  const handleUpdateTransaction = (id: string, category: string, reviewStatus: ReviewStatus) => {
    updateTransaction(id, { category, reviewStatus });
    pushToast({
      title: 'Transaction updated',
      description: `Category saved as "${category}" (${reviewStatus.replace('_', ' ')}).`,
      tone: 'positive',
    });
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
          onChange={() => toggleRowSelection(row.id)}
          className="h-4 w-4 rounded border-border accent-accent"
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
          <p className="text-[11px] text-text-secondary">
            {row.originalDescription} · {row.sourceKind === 'manual' ? 'Manual' : 'Imported'}
          </p>
        </div>
      ),
    },
    {
      key: 'account',
      header: 'Account',
      render: (row) => <span className="whitespace-nowrap text-xs text-text-secondary">{row.accountName}</span>,
    },
    {
      key: 'category',
      header: 'Category',
      render: (row) => <span className="text-xs font-medium text-text-primary">{row.category}</span>,
    },
    {
      key: 'type',
      header: 'Transaction Type',
      render: (row) => (
        <span className="whitespace-nowrap text-xs text-text-secondary">
          {TYPE_LABEL[row.transactionType]}
        </span>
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
      header: 'Review Status',
      render: (row) => (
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
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Transactions"
        description="Review imported statements, record manual entries, and confirm simulated ML categories."
        meta={
          <>
            <span>Internal transfers & investment allocations excluded from consumption spend</span>
            <span aria-hidden="true">·</span>
            <FinancialStatusIndicator label="Simulated ML Labels" tone="warning" />
          </>
        }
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

      {/* Filtered Summary Strip */}
      <div className="grid gap-3 rounded-lg border border-border bg-surface p-4 shadow-xs sm:grid-cols-3">
        <div>
          <p className="text-xs text-text-secondary">Filtered Income</p>
          <FinancialValue amountMinor={summaryTotals.inflow} className="mt-0.5 text-base font-semibold text-positive" />
        </div>
        <div>
          <p className="text-xs text-text-secondary">Filtered Expenditure</p>
          <FinancialValue amountMinor={summaryTotals.outflow} className="mt-0.5 text-base font-semibold" />
        </div>
        <div>
          <p className="text-xs text-text-secondary">Internal Transfers (Excluded)</p>
          <FinancialValue amountMinor={summaryTotals.transfers} className="mt-0.5 text-base font-semibold text-text-secondary" />
        </div>
      </div>

      {/* Filters & Sorting */}
      <section aria-label="Transaction filters" className="space-y-3 rounded-lg border border-border bg-surface p-4 shadow-xs">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <SearchField
            value={search}
            onChange={(val) => {
              setSearch(val);
              setPage(1);
            }}
            placeholder="Search description, reference, or category..."
            ariaLabel="Search transactions"
            className="w-full lg:max-w-xs"
          />

          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-1.5 text-xs text-text-secondary">
              <span>From</span>
              <input
                type="date"
                value={dateFrom}
                onChange={(e) => {
                  setDateFrom(e.target.value);
                  setPage(1);
                }}
                className="h-9 rounded-md border border-border bg-surface px-2 text-xs text-text-primary focus:border-accent focus:outline-none"
              />
            </label>
            <label className="inline-flex items-center gap-1.5 text-xs text-text-secondary">
              <span>To</span>
              <input
                type="date"
                value={dateTo}
                onChange={(e) => {
                  setDateTo(e.target.value);
                  setPage(1);
                }}
                className="h-9 rounded-md border border-border bg-surface px-2 text-xs text-text-primary focus:border-accent focus:outline-none"
              />
            </label>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setSortDir((d) => (d === 'desc' ? 'asc' : 'desc'))}
            >
              <ArrowUpDown className="h-3.5 w-3.5" aria-hidden="true" />
              Sort: {sortBy} ({sortDir})
            </Button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <FilterControl
            label="Category"
            value={categoryFilter}
            onChange={(v) => {
              setCategoryFilter(v);
              setPage(1);
            }}
            options={[
              { value: 'all', label: 'All categories' },
              ...categories.map((c) => ({ value: c, label: c })),
            ]}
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
              ...accounts.map((a) => ({ value: a, label: a })),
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
              { value: 'recurring_commitment', label: 'Recurring' },
              { value: 'investment_allocation', label: 'Investment Allocation' },
              { value: 'debt_repayment', label: 'Debt Repayment' },
              { value: 'internal_transfer', label: 'Internal Transfer' },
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
          <FilterControl
            label="Sort field"
            value={sortBy}
            onChange={(v) => setSortBy(v as 'date' | 'amount' | 'description')}
            options={[
              { value: 'date', label: 'Date' },
              { value: 'amount', label: 'Amount' },
              { value: 'description', label: 'Description' },
            ]}
          />
        </div>
      </section>

      {selectedIds.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-accent/30 bg-accent-subtle px-4 py-2.5 text-xs">
          <span className="font-medium text-accent">
            {selectedIds.length} transaction(s) selected
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="bulk-category" className="visually-hidden">
              Bulk category
            </label>
            <select
              id="bulk-category"
              value={bulkCategory}
              onChange={(e) => setBulkCategory(e.target.value)}
              className="h-8 rounded-md border border-border bg-surface px-2 text-xs text-text-primary"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <Button variant="primary" size="sm" onClick={handleBulkCategoryApply}>
              Apply category
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setSelectedIds([])}>
              Clear
            </Button>
          </div>
        </div>
      )}

      <DataTable
        caption="Transactions ledger"
        columns={columns}
        rows={pageRows}
        getRowKey={(row) => row.id}
        onRowClick={(row) => setActiveTxnId(row.id)}
        emptyState={
          <EmptyState
            title="No matching transactions"
            description="Adjust your search query or filter criteria to inspect records."
            action={
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSearch('');
                  setDateFrom('');
                  setDateTo('');
                  setCategoryFilter('all');
                  setAccountFilter('all');
                  setTypeFilter('all');
                  setStatusFilter('all');
                }}
              >
                Reset filters
              </Button>
            }
          />
        }
      />

      <Pagination
        page={safePage}
        totalPages={totalPages}
        totalItems={filtered.length}
        onPageChange={setPage}
      />

      <TransactionDetailsDrawer
        transaction={activeTransaction}
        categories={categories}
        onClose={() => setActiveTxnId(null)}
        onUpdateTransaction={handleUpdateTransaction}
        onEditManualTransaction={(txn) => {
          setEditingManualTxn(txn);
          setFormOpen(true);
        }}
      />

      <FinancialDocumentUploadDrawer
        open={importOpen}
        onOpenChange={setImportOpen}
        entryPoint="transactions"
      />

      <TransactionFormDrawer
        open={formOpen}
        onOpenChange={setFormOpen}
        editingTransaction={editingManualTxn}
      />
    </div>
  );
}
