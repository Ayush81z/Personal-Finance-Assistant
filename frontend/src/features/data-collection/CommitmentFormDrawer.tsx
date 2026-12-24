import { useEffect, useState } from 'react';
import { AlertCircle } from 'lucide-react';
import { formatApiErrorMessage } from '@/api/errors';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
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
  const [accountId, setAccountId] = useState(accounts[0]?.id ?? '');
  const [essential, setEssential] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setFormError(null);
      if (editingCommitment) {
        setTitle(editingCommitment.title);
        setCategory(editingCommitment.category);
        setCadence(editingCommitment.cadence);
        setAmountRupees(String(editingCommitment.amountMinor / 100));
        setNextDueDate(editingCommitment.nextDueDate);
        setAccountId(editingCommitment.accountId ?? accounts[0]?.id ?? '');
        setEssential(editingCommitment.essential);
      } else {
        setTitle('');
        setCategory('Rent');
        setCadence('Monthly');
        setAmountRupees('');
        setNextDueDate('2027-01-05');
        setAccountId(accounts[0]?.id ?? '');
        setEssential(true);
      }
    }
  }, [open, editingCommitment, accounts]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const amountMinor = Math.round(Number(amountRupees || 0) * 100);
    if (!title.trim() || amountMinor <= 0) {
      setFormError('Commitment title and positive amount are required.');
      return;
    }

    const acc = accounts.find((a) => a.id === accountId);
    setSubmitting(true);
    try {
      if (editingCommitment) {
        await updateCommitment(editingCommitment.id, {
          title: title.trim(),
          category,
          cadence,
          amountMinor,
          nextDueDate,
          accountId: acc?.id,
          accountName: acc?.name ?? 'Unassigned account',
          essential,
        });
        pushToast({
          title: 'Commitment updated',
          description: `${title.trim()} saved to PostgreSQL.`,
          tone: 'positive',
        });
      } else {
        await addCommitment({
          title: title.trim(),
          category,
          cadence,
          amountMinor,
          nextDueDate,
          currency: 'INR',
          accountId: acc?.id,
          accountName: acc?.name ?? 'Unassigned account',
          essential,
        });
        pushToast({
          title: 'Recurring commitment scheduled',
          description: `${title.trim()} added without altering historical expenditure.`,
          tone: 'positive',
        });
      }
      onOpenChange(false);
    } catch (err) {
      setFormError(formatApiErrorMessage(err, 'Unable to save commitment.'));
    } finally {
      setSubmitting(false);
    }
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

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" disabled={submitting}>
              {submitting ? 'Saving...' : editingCommitment ? 'Save changes' : 'Add commitment'}
            </Button>
          </div>
        </form>
      </Drawer>
    </>
  );
}
