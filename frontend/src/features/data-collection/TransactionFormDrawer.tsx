import { useEffect, useState } from 'react';
import { AlertCircle } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import type { Transaction, TransactionType } from '@/types/financial';

interface TransactionFormDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingTransaction?: Transaction | null;
}

const TXN_TYPE_OPTIONS: Array<{ value: TransactionType; label: string }> = [
  { value: 'essential_expense', label: 'Essential expenditure' },
  { value: 'discretionary_expense', label: 'Discretionary expenditure' },
  { value: 'income', label: 'Income' },
  { value: 'internal_transfer', label: 'Internal transfer' },
  { value: 'investment_allocation', label: 'Investment allocation' },
  { value: 'debt_repayment', label: 'Debt repayment' },
];

export function TransactionFormDrawer({
  open,
  onOpenChange,
  editingTransaction,
}: TransactionFormDrawerProps) {
  const { accounts, categories, addTransaction, createTransfer, updateTransaction } =
    useFinancialStore();
  const { pushToast } = useToast();

  const [description, setDescription] = useState('');
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [amountRupees, setAmountRupees] = useState('');
  const [accountId, setAccountId] = useState('');
  const [destinationAccountId, setDestinationAccountId] = useState('');
  const [transactionType, setTransactionType] = useState<TransactionType>('essential_expense');
  const [categoryId, setCategoryId] = useState<string>('');
  const [notes, setNotes] = useState('');
  const [principalRupees, setPrincipalRupees] = useState('');
  const [interestRupees, setInterestRupees] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setFormError(null);
    if (editingTransaction) {
      setDescription(editingTransaction.description);
      setDate(editingTransaction.date);
      setAmountRupees(String(Math.abs(editingTransaction.amountMinor) / 100));
      setAccountId(editingTransaction.accountId);
      setDestinationAccountId(accounts[1]?.id ?? '');
      setTransactionType(editingTransaction.transactionType);
      const matchedCat = categories.find(
        (c) => c.name.toLowerCase() === editingTransaction.category.toLowerCase(),
      );
      setCategoryId(matchedCat?.id ?? '');
      setNotes(editingTransaction.notes ?? '');
      setPrincipalRupees(
        editingTransaction.principalMinor ? String(editingTransaction.principalMinor / 100) : '',
      );
      setInterestRupees(
        editingTransaction.interestMinor ? String(editingTransaction.interestMinor / 100) : '',
      );
    } else {
      setDescription('');
      setDate(new Date().toISOString().slice(0, 10));
      setAmountRupees('');
      setAccountId(accounts[0]?.id ?? '');
      setDestinationAccountId(accounts[1]?.id ?? '');
      setTransactionType('essential_expense');
      setCategoryId('');
      setNotes('');
      setPrincipalRupees('');
      setInterestRupees('');
    }
  }, [open, editingTransaction, accounts, categories]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const numeric = Number(amountRupees);
    if (!description.trim()) {
      setFormError('Description is required.');
      return;
    }
    if (Number.isNaN(numeric) || numeric <= 0) {
      setFormError('Enter a valid positive amount.');
      return;
    }
    if (!accountId) {
      setFormError('Select a financial account first.');
      return;
    }

    const absMinor = Math.round(numeric * 100);
    const acc = accounts.find((a) => a.id === accountId);

    setSubmitting(true);
    try {
      if (!editingTransaction && transactionType === 'internal_transfer') {
        if (!destinationAccountId || destinationAccountId === accountId) {
          setFormError('Select a different destination account for an internal transfer.');
          setSubmitting(false);
          return;
        }
        await createTransfer({
          sourceAccountId: accountId,
          destinationAccountId,
          transferDate: date,
          amountMinor: absMinor,
          description: description.trim(),
          notes: notes.trim() || undefined,
        });
        pushToast({
          title: 'Internal transfer recorded',
          description: 'Both debit and credit legs persisted atomically.',
          tone: 'positive',
        });
        onOpenChange(false);
        return;
      }

      const signedMinor = transactionType === 'income' ? absMinor : -absMinor;
      const selectedCategory = categories.find((c) => c.id === categoryId);

      if (editingTransaction) {
        await updateTransaction(editingTransaction.id, {
          description: description.trim(),
          date,
          amountMinor: signedMinor,
          accountId,
          accountName: acc?.name ?? '',
          transactionType,
          category: selectedCategory?.name ?? editingTransaction.category,
          categoryId: categoryId || null,
          notes: notes.trim() || undefined,
        });
        pushToast({
          title: 'Transaction updated',
          description: `${description.trim()} saved to PostgreSQL.`,
          tone: 'positive',
        });
      } else {
        await addTransaction({
          description: description.trim(),
          originalDescription: description.trim(),
          date,
          amountMinor: signedMinor,
          currency: acc?.currency ?? 'INR',
          accountId,
          accountName: acc?.name ?? '',
          transactionType,
          category: selectedCategory?.name ?? transactionType.replace(/_/g, ' '),
          categoryId: categoryId || null,
          reviewStatus: 'verified',
          sourceName: 'Manual entry',
          notes: notes.trim() || undefined,
          principalMinor: principalRupees ? Math.round(Number(principalRupees) * 100) : undefined,
          interestMinor: interestRupees ? Math.round(Number(interestRupees) * 100) : undefined,
        });
        pushToast({
          title: 'Transaction recorded',
          description: `${description.trim()} persisted to PostgreSQL.`,
          tone: 'positive',
        });
      }
      onOpenChange(false);
    } catch (err) {
      setFormError(formatApiErrorMessage(err, 'Unable to save transaction.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title={editingTransaction ? 'Edit Transaction' : 'Record Transaction'}
      description="Persists directly to your PostgreSQL ledger with user-declared provenance."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {formError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-negative/25 bg-negative-subtle px-3 py-2 text-xs text-negative"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{formError}</span>
          </div>
        )}

        <div>
          <label htmlFor="txn-desc" className="block text-xs font-medium text-text-primary">
            Description
          </label>
          <input
            id="txn-desc"
            type="text"
            required
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="e.g. Monthly Rent or Salary Credit"
            className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="txn-date" className="block text-xs font-medium text-text-primary">
              Date
            </label>
            <input
              id="txn-date"
              type="date"
              required
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="txn-amount" className="block text-xs font-medium text-text-primary">
              Amount (INR)
            </label>
            <input
              id="txn-amount"
              type="number"
              min="0.01"
              step="0.01"
              required
              value={amountRupees}
              onChange={(e) => setAmountRupees(e.target.value)}
              placeholder="0.00"
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm tabular-nums text-text-primary focus:border-accent focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="txn-type" className="block text-xs font-medium text-text-primary">
              Transaction type
            </label>
            <select
              id="txn-type"
              value={transactionType}
              disabled={Boolean(editingTransaction)}
              onChange={(e) => setTransactionType(e.target.value as TransactionType)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none disabled:opacity-60"
            >
              {TXN_TYPE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="txn-account" className="block text-xs font-medium text-text-primary">
              {transactionType === 'internal_transfer' ? 'Source account' : 'Account'}
            </label>
            <select
              id="txn-account"
              value={accountId}
              disabled={Boolean(editingTransaction)}
              onChange={(e) => setAccountId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none disabled:opacity-60"
            >
              {accounts.length === 0 ? (
                <option value="">No accounts yet</option>
              ) : (
                accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name}
                  </option>
                ))
              )}
            </select>
          </div>
        </div>

        {transactionType === 'internal_transfer' && !editingTransaction ? (
          <div>
            <label htmlFor="txn-dest-account" className="block text-xs font-medium text-text-primary">
              Destination account
            </label>
            <select
              id="txn-dest-account"
              value={destinationAccountId}
              onChange={(e) => setDestinationAccountId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="">Select destination account</option>
              {accounts
                .filter((acc) => acc.id !== accountId)
                .map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name}
                  </option>
                ))}
            </select>
          </div>
        ) : (
          <div>
            <label htmlFor="txn-category" className="block text-xs font-medium text-text-primary">
              Category
            </label>
            <select
              id="txn-category"
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="">Auto / Unassigned</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>
        )}

        {transactionType === 'debt_repayment' && (
          <div className="grid grid-cols-2 gap-3 rounded-md border border-border bg-bg p-3">
            <div>
              <label htmlFor="txn-principal" className="block text-xs font-medium text-text-primary">
                Principal component (INR)
              </label>
              <input
                id="txn-principal"
                type="number"
                min="0"
                step="0.01"
                value={principalRupees}
                onChange={(e) => setPrincipalRupees(e.target.value)}
                className="mt-1 block w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm tabular-nums text-text-primary"
              />
            </div>
            <div>
              <label htmlFor="txn-interest" className="block text-xs font-medium text-text-primary">
                Interest component (INR)
              </label>
              <input
                id="txn-interest"
                type="number"
                min="0"
                step="0.01"
                value={interestRupees}
                onChange={(e) => setInterestRupees(e.target.value)}
                className="mt-1 block w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-sm tabular-nums text-text-primary"
              />
            </div>
          </div>
        )}

        <div>
          <label htmlFor="txn-notes" className="block text-xs font-medium text-text-primary">
            Notes (optional)
          </label>
          <textarea
            id="txn-notes"
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
          />
        </div>

        <div className="flex justify-end gap-2 border-t border-border pt-4">
          <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button type="submit" disabled={submitting || accounts.length === 0}>
            {submitting
              ? 'Saving...'
              : editingTransaction
                ? 'Save changes'
                : transactionType === 'internal_transfer'
                  ? 'Record transfer'
                  : 'Save transaction'}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}
