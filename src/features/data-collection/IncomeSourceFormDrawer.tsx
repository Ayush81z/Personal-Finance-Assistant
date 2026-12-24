import { useEffect, useState } from 'react';
import { Paperclip } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import type { IncomeSource } from '@/types/financial';

interface IncomeSourceFormDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingSource?: IncomeSource | null;
}

export function IncomeSourceFormDrawer({
  open,
  onOpenChange,
  editingSource,
}: IncomeSourceFormDrawerProps) {
  const { accounts, addIncomeSource, updateIncomeSource } = useFinancialStore();
  const { pushToast } = useToast();

  const [name, setName] = useState('');
  const [type, setType] = useState<IncomeSource['type']>('employment');
  const [frequency, setFrequency] = useState<IncomeSource['paymentFrequency']>('Monthly');
  const [grossRupees, setGrossRupees] = useState('');
  const [netRupees, setNetRupees] = useState('');
  const [tdsRupees, setTdsRupees] = useState('0');
  const [accountId, setAccountId] = useState(accounts[0]?.id ?? 'acc_hdfc_sal');
  const [attachedDocId, setAttachedDocId] = useState<string | undefined>(undefined);
  const [attachedDocTitle, setAttachedDocTitle] = useState<string | undefined>(undefined);
  const [attachOpen, setAttachOpen] = useState(false);

  useEffect(() => {
    if (open) {
      if (editingSource) {
        setName(editingSource.name);
        setType(editingSource.type);
        setFrequency(editingSource.paymentFrequency);
        setGrossRupees(String(editingSource.grossAmountMinor / 100));
        setNetRupees(String(editingSource.netExpectedMinor / 100));
        setTdsRupees(String(editingSource.tdsMinor / 100));
        setAccountId(editingSource.receivingAccountId ?? accounts[0]?.id ?? 'acc_hdfc_sal');
        setAttachedDocId(editingSource.supportingDocumentId);
        setAttachedDocTitle(undefined);
      } else {
        setName('');
        setType('employment');
        setFrequency('Monthly');
        setGrossRupees('');
        setNetRupees('');
        setTdsRupees('0');
        setAccountId(accounts[0]?.id ?? 'acc_hdfc_sal');
        setAttachedDocId(undefined);
        setAttachedDocTitle(undefined);
      }
    }
  }, [open, editingSource, accounts]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const grossMinor = Math.round(Number(grossRupees || 0) * 100);
    const netMinor = Math.round(Number(netRupees || 0) * 100);
    const tdsMinor = Math.round(Number(tdsRupees || 0) * 100);
    if (!name.trim() || netMinor <= 0) return;

    const acc = accounts.find((a) => a.id === accountId);

    if (editingSource) {
      updateIncomeSource(editingSource.id, {
        name: name.trim(),
        type,
        paymentFrequency: frequency,
        grossAmountMinor: grossMinor || netMinor,
        netExpectedMinor: netMinor,
        tdsMinor,
        monthlyAverageMinor: netMinor,
        receivingAccountId: acc?.id,
        receivingAccountName: acc?.name,
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Income source updated',
        description: `${name.trim()} updated without duplicating received transactions.`,
        tone: 'positive',
      });
    } else {
      addIncomeSource({
        name: name.trim(),
        type,
        paymentFrequency: frequency,
        grossAmountMinor: grossMinor || netMinor,
        netExpectedMinor: netMinor,
        tdsMinor,
        ytdAmountMinor: 0,
        monthlyAverageMinor: netMinor,
        receivingAccountId: acc?.id,
        receivingAccountName: acc?.name,
        currency: 'INR',
        supportingDocumentId: attachedDocId,
      });
      pushToast({
        title: 'Income source declared',
        description: `${name.trim()} added as expected income (historical receipts unchanged).`,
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
        title={editingSource ? 'Edit Income Source' : 'Add Income Source'}
        description="Declaring expected income updates your profile without creating duplicate received income."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="inc-name" className="block text-xs font-medium text-text-primary">
              Income source name
            </label>
            <input
              id="inc-name"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. FinTech Systems Salary, Rental Income"
              className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="inc-type" className="block text-xs font-medium text-text-primary">
                Income type
              </label>
              <select
                id="inc-type"
                value={type}
                onChange={(e) => setType(e.target.value as IncomeSource['type'])}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="employment">Salary / Employment</option>
                <option value="freelance">Freelance</option>
                <option value="business">Business</option>
                <option value="rental">Rental</option>
                <option value="investment">Investment / Interest</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <label htmlFor="inc-freq" className="block text-xs font-medium text-text-primary">
                Payment frequency
              </label>
              <select
                id="inc-freq"
                value={frequency}
                onChange={(e) => setFrequency(e.target.value as IncomeSource['paymentFrequency'])}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
              >
                <option value="Monthly">Monthly</option>
                <option value="Quarterly">Quarterly</option>
                <option value="Irregular">Irregular</option>
                <option value="Annual">Annual</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-2.5">
            <div>
              <label htmlFor="inc-gross" className="block text-xs font-medium text-text-primary">
                Gross (INR)
              </label>
              <input
                id="inc-gross"
                type="number"
                min="0"
                value={grossRupees}
                onChange={(e) => setGrossRupees(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="inc-net" className="block text-xs font-medium text-text-primary">
                Net expected (INR)
              </label>
              <input
                id="inc-net"
                type="number"
                min="1"
                required
                value={netRupees}
                onChange={(e) => setNetRupees(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="inc-tds" className="block text-xs font-medium text-text-primary">
                TDS (INR)
              </label>
              <input
                id="inc-tds"
                type="number"
                min="0"
                value={tdsRupees}
                onChange={(e) => setTdsRupees(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
              />
            </div>
          </div>

          <div>
            <label htmlFor="inc-acc" className="block text-xs font-medium text-text-primary">
              Receiving account
            </label>
            <select
              id="inc-acc"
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

          <div className="flex items-center justify-between rounded-md border border-border bg-bg px-3 py-2 text-xs">
            <span className="truncate text-text-secondary">
              {attachedDocTitle ? `Attached: ${attachedDocTitle}` : 'No supporting payslip/contract'}
            </span>
            <Button type="button" variant="secondary" size="sm" onClick={() => setAttachOpen(true)}>
              <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
              Attach proof
            </Button>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              {editingSource ? 'Save changes' : 'Declare income source'}
            </Button>
          </div>
        </form>
      </Drawer>

      <FinancialDocumentUploadDrawer
        open={attachOpen}
        onOpenChange={setAttachOpen}
        entryPoint="attachment"
        defaultCategory="payslip"
        attachmentTarget={{
          recordId: editingSource?.id ?? 'pending_income',
          recordType: 'income_source',
          recordLabel: name || 'Declared Income Source',
        }}
        onAttached={(id, title) => {
          setAttachedDocId(id);
          setAttachedDocTitle(title);
        }}
      />
    </>
  );
}
