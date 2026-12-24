import { useEffect, useState } from 'react';
import { Paperclip } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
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
  const { accounts, addTransaction, updateTransaction } = useFinancialStore();
  const { pushToast } = useToast();

  const [description, setDescription] = useState('');
  const [date, setDate] = useState('2026-12-24');
  const [amountRupees, setAmountRupees] = useState('');
  const [accountId, setAccountId] = useState(accounts[0]?.id ?? 'acc_hdfc_sal');
  const [transactionType, setTransactionType] = useState<TransactionType>('essential_expense');
  const [category, setCategory] = useState('Groceries & Household');
  const [notes, setNotes] = useState('');
  const [principalRupees, setPrincipalRupees] = useState('');
  const [interestRupees, setInterestRupees] = useState('');
  const [attachedDocId, setAttachedDocId] = useState<string | undefined>(undefined);
  const [attachedDocTitle, setAttachedDocTitle] = useState<string | undefined>(undefined);
  const [attachOpen, setAttachOpen] = useState(false);

  useEffect(() => {
    if (open) {
      if (editingTransaction) {
        setDescription(editingTransaction.description);
        setDate(editingTransaction.date);
        setAmountRupees(String(Math.abs(editingTransaction.amountMinor) / 100));
        setAccountId(editingTransaction.accountId);
        setTransactionType(editingTransaction.transactionType);
        setCategory(editingTransaction.category);
        setNotes(editingTransaction.notes ?? '');
        setAttachedDocId(editingTransaction.supportingDocumentId);
        setAttachedDocTitle(undefined);
      } else {
        setDescription('');
        setDate('2026-12-24');
        setAmountRupees('');
        setAccountId(accounts[0]?.id ?? 'acc_hdfc_sal');
        setTransactionType('essential_expense');
        setCategory('Groceries & Household');
        setNotes('');
        setPrincipalRupees('');
        setInterestRupees('');
        setAttachedDocId(undefined);
        setAttachedDocTitle(undefined);
      }
    }
  }, [open, editingTransaction, accounts]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const numeric = Number(amountRupees);
    if (!description.trim() || Number.isNaN(numeric) || numeric <= 0) return;

    const absMinor = Math.round(numeric * 100);
    const signedMinor =
      transactionType === 'income' || transactionType === 'internal_transfer'
        ? absMinor
        : -absMinor;
    const acc = accounts.find((a) => a.id === accountId) ?? accounts[0]!;

    if (editingTransaction) {
      updateTransaction(editingTransaction.id, {
        description: description.trim(),
        date,
        amountMinor: signedMinor,
        accountId: acc.id,
        accountName: acc.name,
        transactionType,
        category: category.trim() || 'Uncategorised',
        notes: notes.trim() || undefined,
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Transaction updated',
        description: `${description.trim()} saved.`,
        tone: 'positive',
      });
    } else {
      addTransaction({
        description: description.trim(),
        originalDescription: `MANUAL/${description.trim().slice(0, 18).toUpperCase()}`,
        date,
        amountMinor: signedMinor,
        currency: 'INR',
        accountId: acc.id,
        accountName: acc.name,
        transactionType,
        category: category.trim() || 'Uncategorised',
        reviewStatus: 'verified',
        sourceName: 'Manual Entry',
        notes: notes.trim() || undefined,
        principalMinor: principalRupees ? Math.round(Number(principalRupees) * 100) : undefined,
        interestMinor: interestRupees ? Math.round(Number(interestRupees) * 100) : undefined,
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Transaction recorded',
        description: `${description.trim()} added to central ledger.`,
        tone: 'positive',
      });
    }
    onOpenChange(false);
  };

  return (
    <>
      <Drawer
        open={open}
        onOpenChange={onOpenChange}
        title={editingTransaction ? 'Edit Manual Transaction' : 'Record Transaction'}
        description="Manually entered transactions are marked user-declared and reconcile across all pages."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="txn-desc" className="block text-xs font-medium text-text-primary">
              Description
            </label>
            <input
              id="txn-desc"
              required
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Client dinner, Cash groceries, EMI payment"
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text-primary focus:border-accent focus:outline-none"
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
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label htmlFor="txn-amount" className="block text-xs font-medium text-text-primary">
                Amount (INR)
              </label>
              <input
                id="txn-amount"
                type="number"
                min="1"
                step="0.01"
                required
                value={amountRupees}
                onChange={(e) => setAmountRupees(e.target.value)}
                placeholder="0.00"
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums text-text-primary focus:border-accent focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="txn-account" className="block text-xs font-medium text-text-primary">
              Financial account
            </label>
            <select
              id="txn-account"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              {accounts.filter((a) => !a.archived).map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="txn-type" className="block text-xs font-medium text-text-primary">
                Transaction type
              </label>
              <select
                id="txn-type"
                value={transactionType}
                onChange={(e) => setTransactionType(e.target.value as TransactionType)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
              >
                {TXN_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="txn-cat" className="block text-xs font-medium text-text-primary">
                Category
              </label>
              <input
                id="txn-cat"
                required
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text-primary focus:border-accent focus:outline-none"
              />
            </div>
          </div>

          {transactionType === 'debt_repayment' && (
            <div className="grid grid-cols-2 gap-3 rounded-md border border-border bg-bg p-3">
              <div>
                <label htmlFor="txn-prin" className="block text-xs font-medium text-text-primary">
                  Principal (INR)
                </label>
                <input
                  id="txn-prin"
                  type="number"
                  min="0"
                  value={principalRupees}
                  onChange={(e) => setPrincipalRupees(e.target.value)}
                  className="mt-1 h-8 w-full rounded-md border border-border bg-surface px-2.5 text-xs tabular-nums"
                />
              </div>
              <div>
                <label htmlFor="txn-int" className="block text-xs font-medium text-text-primary">
                  Interest (INR)
                </label>
                <input
                  id="txn-int"
                  type="number"
                  min="0"
                  value={interestRupees}
                  onChange={(e) => setInterestRupees(e.target.value)}
                  className="mt-1 h-8 w-full rounded-md border border-border bg-surface px-2.5 text-xs tabular-nums"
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
              className="mt-1 w-full rounded-md border border-border bg-surface p-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
            />
          </div>

          <div className="flex items-center justify-between rounded-md border border-border bg-bg px-3 py-2 text-xs">
            <span className="truncate text-text-secondary">
              {attachedDocTitle ? `Attached: ${attachedDocTitle}` : 'No supporting document attached'}
            </span>
            <Button type="button" variant="secondary" size="sm" onClick={() => setAttachOpen(true)}>
              <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
              Attach receipt
            </Button>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              {editingTransaction ? 'Save changes' : 'Save transaction'}
            </Button>
          </div>
        </form>
      </Drawer>

      <FinancialDocumentUploadDrawer
        open={attachOpen}
        onOpenChange={setAttachOpen}
        entryPoint="attachment"
        defaultCategory="receipt_invoice"
        attachmentTarget={{
          recordId: editingTransaction?.id ?? 'pending_txn',
          recordType: 'transaction',
          recordLabel: description || 'Manual Transaction',
        }}
        onAttached={(id, title) => {
          setAttachedDocId(id);
          setAttachedDocTitle(title);
        }}
      />
    </>
  );
}
