import { useEffect, useState } from 'react';
import { Paperclip } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import type { RecurringCommitment } from '@/types/financial';

interface CommitmentFormDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingCommitment?: RecurringCommitment | null;
}

const COMMITMENT_CATEGORIES = [
  'Rent',
  'EMI',
  'Subscriptions',
  'Insurance',
  'Utilities',
  'Investment Contribution',
  'Other',
];

export function CommitmentFormDrawer({
  open,
  onOpenChange,
  editingCommitment,
}: CommitmentFormDrawerProps) {
  const { accounts, addCommitment, updateCommitment } = useFinancialStore();
  const { pushToast } = useToast();

  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('Rent');
  const [cadence, setCadence] = useState<RecurringCommitment['cadence']>('Monthly');
  const [amountRupees, setAmountRupees] = useState('');
  const [nextDueDate, setNextDueDate] = useState('2027-01-05');
  const [accountId, setAccountId] = useState(accounts[0]?.id ?? 'acc_hdfc_sal');
  const [essential, setEssential] = useState(true);
  const [attachedDocId, setAttachedDocId] = useState<string | undefined>(undefined);
  const [attachedDocTitle, setAttachedDocTitle] = useState<string | undefined>(undefined);
  const [attachOpen, setAttachOpen] = useState(false);

  useEffect(() => {
    if (open) {
      if (editingCommitment) {
        setTitle(editingCommitment.title);
        setCategory(editingCommitment.category);
        setCadence(editingCommitment.cadence);
        setAmountRupees(String(editingCommitment.amountMinor / 100));
        setNextDueDate(editingCommitment.nextDueDate);
        setAccountId(editingCommitment.accountId ?? accounts[0]?.id ?? 'acc_hdfc_sal');
        setEssential(editingCommitment.essential);
        setAttachedDocId(editingCommitment.supportingDocumentId);
        setAttachedDocTitle(undefined);
      } else {
        setTitle('');
        setCategory('Rent');
        setCadence('Monthly');
        setAmountRupees('');
        setNextDueDate('2027-01-05');
        setAccountId(accounts[0]?.id ?? 'acc_hdfc_sal');
        setEssential(true);
        setAttachedDocId(undefined);
        setAttachedDocTitle(undefined);
      }
    }
  }, [open, editingCommitment, accounts]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const amountMinor = Math.round(Number(amountRupees || 0) * 100);
    if (!title.trim() || amountMinor <= 0) return;

    const acc = accounts.find((a) => a.id === accountId) ?? accounts[0]!;

    if (editingCommitment) {
      updateCommitment(editingCommitment.id, {
        title: title.trim(),
        category,
        cadence,
        amountMinor,
        nextDueDate,
        accountId: acc.id,
        accountName: acc.name,
        essential,
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Commitment updated',
        description: `${title.trim()} saved.`,
        tone: 'positive',
      });
    } else {
      addCommitment({
        title: title.trim(),
        category,
        cadence,
        amountMinor,
        nextDueDate,
        currency: 'INR',
        accountId: acc.id,
        accountName: acc.name,
        essential,
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Recurring commitment scheduled',
        description: `${title.trim()} added without altering historical expenditure.`,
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
        title={editingCommitment ? 'Edit Recurring Commitment' : 'Add Recurring Commitment'}
        description="Scheduled commitments inform cash-flow planning and leave historical expenditure unchanged."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="com-title" className="block text-xs font-medium text-text-primary">
              Commitment title
            </label>
            <input
              id="com-title"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Home Loan EMI, Term Insurance, Fiber Plan"
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="com-cat" className="block text-xs font-medium text-text-primary">
                Category
              </label>
              <select
                id="com-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                {COMMITMENT_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="com-cadence" className="block text-xs font-medium text-text-primary">
                Frequency
              </label>
              <select
                id="com-cadence"
                value={cadence}
                onChange={(e) => setCadence(e.target.value as RecurringCommitment['cadence'])}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="Monthly">Monthly</option>
                <option value="Quarterly">Quarterly</option>
                <option value="Annual">Annual</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="com-amount" className="block text-xs font-medium text-text-primary">
                Amount (INR)
              </label>
              <input
                id="com-amount"
                type="number"
                min="1"
                required
                value={amountRupees}
                onChange={(e) => setAmountRupees(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="com-due" className="block text-xs font-medium text-text-primary">
                Next due date
              </label>
              <input
                id="com-due"
                type="date"
                required
                value={nextDueDate}
                onChange={(e) => setNextDueDate(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              />
            </div>
          </div>

          <div>
            <label htmlFor="com-acc" className="block text-xs font-medium text-text-primary">
              Payment account
            </label>
            <select
              id="com-acc"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
            >
              {accounts.filter((a) => !a.archived).map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.name}
                </option>
              ))}
            </select>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-text-primary">
            <input
              type="checkbox"
              checked={essential}
              onChange={(e) => setEssential(e.target.checked)}
              className="h-4 w-4 accent-accent"
            />
            <span>Essential obligation (protected in liquidity constraints)</span>
          </label>

          <div className="flex items-center justify-between rounded-md border border-border bg-bg px-3 py-2 text-xs">
            <span className="truncate text-text-secondary">
              {attachedDocTitle ? `Attached: ${attachedDocTitle}` : 'No supporting document attached'}
            </span>
            <Button type="button" variant="secondary" size="sm" onClick={() => setAttachOpen(true)}>
              <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
              Attach schedule
            </Button>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              {editingCommitment ? 'Save changes' : 'Add commitment'}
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
          recordId: editingCommitment?.id ?? 'pending_commitment',
          recordType: 'commitment',
          recordLabel: title || 'Recurring Commitment',
        }}
        onAttached={(id, title) => {
          setAttachedDocId(id);
          setAttachedDocTitle(title);
        }}
      />
    </>
  );
}
