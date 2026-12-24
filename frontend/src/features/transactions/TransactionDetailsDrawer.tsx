import { useEffect, useState } from 'react';
import { Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { Button } from '@/components/ui/Button';
import { formatShortDate } from '@/lib/currency';
import type { ReviewStatus, Transaction } from '@/types/financial';

interface TransactionDetailsDrawerProps {
  transaction: Transaction | null;
  categories: string[];
  onClose: () => void;
  onUpdateTransaction: (id: string, category: string, reviewStatus: ReviewStatus) => void;
  onEditManualTransaction?: (transaction: Transaction) => void;
}

export function TransactionDetailsDrawer({
  transaction,
  categories,
  onClose,
  onUpdateTransaction,
  onEditManualTransaction,
}: TransactionDetailsDrawerProps) {
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedStatus, setSelectedStatus] = useState<ReviewStatus>('verified');

  useEffect(() => {
    if (transaction) {
      setSelectedCategory(transaction.category);
      setSelectedStatus(transaction.reviewStatus);
    }
  }, [transaction]);

  if (!transaction) {
    return null;
  }

  const confidencePct =
    typeof transaction.mlConfidence === 'number'
      ? `${Math.round(transaction.mlConfidence * 100)}%`
      : 'N/A';

  return (
    <Drawer
      open={Boolean(transaction)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      title="Transaction Details"
      description="Inspect provenance, simulated ML classification, and apply category corrections."
    >
      <div className="space-y-5">
        <div className="rounded-lg border border-border bg-bg p-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-text-primary">{transaction.description}</p>
              <p className="mt-0.5 text-xs text-text-secondary">
                {formatShortDate(transaction.date)} · {transaction.accountName}
              </p>
            </div>
            <FinancialValue
              amountMinor={transaction.amountMinor}
              currency={transaction.currency}
              showSign={transaction.transactionType === 'income'}
              className="text-lg font-semibold"
            />
          </div>
          {transaction.transactionType === 'internal_transfer' && (
            <p className="mt-2 rounded bg-surface px-2.5 py-1.5 text-xs text-text-secondary">
              Internal transfer: excluded from Income and Expenditure totals.
            </p>
          )}
        </div>

        <dl className="divide-y divide-border rounded-lg border border-border bg-surface px-4 text-xs">
          <div className="flex justify-between gap-4 py-2.5">
            <dt className="text-text-secondary">Original description</dt>
            <dd className="text-right font-mono text-text-primary">{transaction.originalDescription}</dd>
          </div>
          <div className="flex justify-between gap-4 py-2.5">
            <dt className="text-text-secondary">Source account</dt>
            <dd className="text-right font-medium text-text-primary">{transaction.accountName}</dd>
          </div>
          <div className="flex justify-between gap-4 py-2.5">
            <dt className="text-text-secondary">Source feed</dt>
            <dd className="text-right text-text-primary">{transaction.sourceName}</dd>
          </div>
          <div className="flex justify-between gap-4 py-2.5">
            <dt className="text-text-secondary">Current category</dt>
            <dd className="text-right font-medium text-text-primary">{transaction.category}</dd>
          </div>
          <div className="flex justify-between gap-4 py-2.5">
            <dt className="text-text-secondary">Review status</dt>
            <dd>
              <FinancialStatusIndicator
                label={
                  transaction.reviewStatus === 'verified'
                    ? 'Verified'
                    : transaction.reviewStatus === 'corrected'
                      ? 'Corrected'
                      : 'Needs review'
                }
                tone={
                  transaction.reviewStatus === 'verified'
                    ? 'positive'
                    : transaction.reviewStatus === 'corrected'
                      ? 'accent'
                      : 'warning'
                }
              />
            </dd>
          </div>
        </dl>

        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-text-secondary">
              Simulated ML Classification
            </h3>
            <FinancialStatusIndicator label="Simulated" tone="warning" />
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
            <div>
              <p className="text-text-secondary">Suggested category</p>
              <p className="mt-0.5 font-medium text-text-primary">
                {transaction.mlSuggestedCategory ?? '—'}
              </p>
            </div>
            <div>
              <p className="text-text-secondary">Model confidence</p>
              <p className="mt-0.5 font-medium tabular-nums text-text-primary">{confidencePct}</p>
            </div>
          </div>
          <p className="mt-2.5 text-[11px] text-text-secondary">
            Illustrative mock classification output. Human confirmation is required before tax or
            optimisation rules treat this record as verified.
          </p>
        </div>

        <form
          className="space-y-3 rounded-lg border border-border bg-surface p-4"
          onSubmit={(e) => {
            e.preventDefault();
            onUpdateTransaction(transaction.id, selectedCategory, selectedStatus);
            onClose();
          }}
        >
          <h3 className="text-xs font-semibold uppercase tracking-wide text-text-secondary">
            Category Correction Control
          </h3>
          <div>
            <label htmlFor="txn-cat-edit" className="block text-xs font-medium text-text-primary">
              Category
            </label>
            <select
              id="txn-cat-edit"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="txn-status-edit" className="block text-xs font-medium text-text-primary">
              Review status
            </label>
            <select
              id="txn-status-edit"
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value as ReviewStatus)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="verified">Verified</option>
              <option value="corrected">Corrected</option>
              <option value="needs_review">Needs review</option>
            </select>
          </div>
          <div className="flex justify-between gap-2 pt-1">
            {transaction.sourceKind === 'manual' && onEditManualTransaction ? (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  onClose();
                  onEditManualTransaction(transaction);
                }}
              >
                Edit manual entry
              </Button>
            ) : (
              <span />
            )}
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" size="sm">
                Save correction
              </Button>
            </div>
          </div>
        </form>
      </div>
    </Drawer>
  );
}
