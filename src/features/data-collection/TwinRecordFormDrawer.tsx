import { useEffect, useState } from 'react';
import { Paperclip } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { FinancialDocumentUploadDrawer } from '@/features/data-collection/FinancialDocumentUploadDrawer';
import type {
  AssetLiabilityItem,
  FinancialAccount,
  FinancialGoal,
} from '@/types/financial';

export type TwinRecordKind = 'account' | 'asset' | 'liability' | 'goal';

interface TwinRecordFormDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  recordKind: TwinRecordKind;
  editingAccount?: FinancialAccount | null;
  editingAssetLiability?: AssetLiabilityItem | null;
  editingGoal?: FinancialGoal | null;
}

export function TwinRecordFormDrawer({
  open,
  onOpenChange,
  recordKind,
  editingAccount,
  editingAssetLiability,
  editingGoal,
}: TwinRecordFormDrawerProps) {
  const {
    addAccount,
    updateAccount,
    addAssetOrLiability,
    updateAssetOrLiability,
    addGoal,
    updateGoal,
  } = useFinancialStore();
  const { pushToast } = useToast();

  // Shared / Account fields
  const [name, setName] = useState('');
  const [institution, setInstitution] = useState('');
  const [accountType, setAccountType] = useState<FinancialAccount['accountType']>('savings');
  const [amountRupees, setAmountRupees] = useState('');
  const [recordDate, setRecordDate] = useState('2026-12-24');

  // Asset fields
  const [assetCategory, setAssetCategory] = useState('Property');
  const [ownershipPercent, setOwnershipPercent] = useState('100');

  // Liability fields
  const [liabilityCategory, setLiabilityCategory] = useState('Home Loan');
  const [lender, setLender] = useState('');
  const [interestRate, setInterestRate] = useState('8.5');
  const [emiRupees, setEmiRupees] = useState('');

  // Goal fields
  const [targetRupees, setTargetRupees] = useState('');
  const [currentRupees, setCurrentRupees] = useState('');
  const [priority, setPriority] = useState<'High' | 'Medium'>('High');

  // Supporting document attachment
  const [attachedDocId, setAttachedDocId] = useState<string | undefined>(undefined);
  const [attachedDocTitle, setAttachedDocTitle] = useState<string | undefined>(undefined);
  const [attachOpen, setAttachOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    setAttachedDocId(undefined);
    setAttachedDocTitle(undefined);

    if (recordKind === 'account' && editingAccount) {
      setName(editingAccount.name);
      setInstitution(editingAccount.institution);
      setAccountType(editingAccount.accountType);
      setAmountRupees(String(Math.abs(editingAccount.balanceMinor) / 100));
      setRecordDate(editingAccount.balanceDate);
      setAttachedDocId(editingAccount.supportingDocumentId);
    } else if ((recordKind === 'asset' || recordKind === 'liability') && editingAssetLiability) {
      setName(editingAssetLiability.name);
      setAmountRupees(String(editingAssetLiability.amountMinor / 100));
      setRecordDate(editingAssetLiability.valuationDate);
      setAssetCategory(editingAssetLiability.category);
      setOwnershipPercent(String(editingAssetLiability.ownershipPercent ?? 100));
      setLiabilityCategory(editingAssetLiability.category);
      setLender(editingAssetLiability.lender ?? '');
      setInterestRate(String(editingAssetLiability.interestRatePercent ?? 8.5));
      setEmiRupees(
        editingAssetLiability.emiMinor ? String(editingAssetLiability.emiMinor / 100) : '',
      );
      setAttachedDocId(editingAssetLiability.supportingDocumentId);
    } else if (recordKind === 'goal' && editingGoal) {
      setName(editingGoal.title);
      setTargetRupees(String(editingGoal.targetAmountMinor / 100));
      setCurrentRupees(String(editingGoal.currentAmountMinor / 100));
      setRecordDate(editingGoal.targetDate);
      setPriority(editingGoal.priority);
      setAttachedDocId(editingGoal.supportingDocumentId);
    } else {
      setName('');
      setInstitution('');
      setAccountType('savings');
      setAmountRupees('');
      setRecordDate('2026-12-24');
      setAssetCategory('Property');
      setOwnershipPercent('100');
      setLiabilityCategory('Home Loan');
      setLender('');
      setInterestRate('8.5');
      setEmiRupees('');
      setTargetRupees('');
      setCurrentRupees('');
      setPriority('High');
    }
  }, [open, recordKind, editingAccount, editingAssetLiability, editingGoal]);

  const isEditing = Boolean(editingAccount || editingAssetLiability || editingGoal);

  const titleMap: Record<TwinRecordKind, string> = {
    account: isEditing ? 'Edit Financial Account' : 'Add Financial Account',
    asset: isEditing ? 'Edit Asset' : 'Declare Asset',
    liability: isEditing ? 'Edit Liability' : 'Declare Liability',
    goal: isEditing ? 'Edit Financial Goal' : 'Add Financial Goal',
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (recordKind === 'account') {
      const balMinor = Math.round(Number(amountRupees || 0) * 100);
      const signed = accountType === 'credit_card' ? -Math.abs(balMinor) : balMinor;
      if (editingAccount) {
        updateAccount(editingAccount.id, {
          name: name.trim(),
          institution: institution.trim(),
          accountType,
          balanceMinor: signed,
          balanceDate: recordDate,
          supportingDocumentId: attachedDocId,
        });
      } else {
        addAccount({
          name: name.trim(),
          institution: institution.trim(),
          accountType,
          maskedNumber: '•••• NEW',
          balanceMinor: signed,
          balanceDate: recordDate,
          currency: 'INR',
          supportingDocumentId: attachedDocId,
        });
      }
      pushToast({
        title: editingAccount ? 'Account updated' : 'Financial account added',
        description: `${name.trim()} reflected in Financial Digital Twin.`,
        tone: 'positive',
      });
    } else if (recordKind === 'asset') {
      const valMinor = Math.round(Number(amountRupees || 0) * 100);
      if (valMinor <= 0) return;
      if (editingAssetLiability) {
        updateAssetOrLiability(editingAssetLiability.id, {
          name: name.trim(),
          category: assetCategory,
          amountMinor: valMinor,
          valuationDate: recordDate,
          ownershipPercent: Number(ownershipPercent || 100),
          supportingDocumentId: attachedDocId,
        });
      } else {
        addAssetOrLiability({
          name: name.trim(),
          kind: 'asset',
          category: assetCategory,
          amountMinor: valMinor,
          currency: 'INR',
          liquidityLabel: assetCategory === 'Property' ? 'Illiquid asset' : 'Non-cash asset',
          valuationDate: recordDate,
          ownershipPercent: Number(ownershipPercent || 100),
          sourceName: 'User Declaration',
          supportingDocumentId: attachedDocId,
        });
      }
      pushToast({
        title: editingAssetLiability ? 'Asset updated' : 'Asset declared',
        description: `${name.trim()} updates Total Assets & Net Worth without changing Available Cash.`,
        tone: 'positive',
      });
    } else if (recordKind === 'liability') {
      const valMinor = Math.round(Number(amountRupees || 0) * 100);
      if (valMinor <= 0) return;
      if (editingAssetLiability) {
        updateAssetOrLiability(editingAssetLiability.id, {
          name: name.trim() || `${liabilityCategory} — ${lender}`,
          category: liabilityCategory,
          amountMinor: valMinor,
          valuationDate: recordDate,
          lender: lender.trim(),
          interestRatePercent: Number(interestRate || 0),
          emiMinor: emiRupees ? Math.round(Number(emiRupees) * 100) : undefined,
          supportingDocumentId: attachedDocId,
        });
      } else {
        addAssetOrLiability({
          name: name.trim() || `${liabilityCategory} — ${lender}`,
          kind: 'liability',
          category: liabilityCategory,
          amountMinor: valMinor,
          currency: 'INR',
          liquidityLabel: emiRupees ? `EMI ₹${Number(emiRupees).toLocaleString('en-IN')}/mo` : 'Term liability',
          valuationDate: recordDate,
          lender: lender.trim(),
          interestRatePercent: Number(interestRate || 0),
          emiMinor: emiRupees ? Math.round(Number(emiRupees) * 100) : undefined,
          sourceName: 'User Declaration',
          supportingDocumentId: attachedDocId,
        });
      }
      pushToast({
        title: editingAssetLiability ? 'Liability updated' : 'Liability declared',
        description: `Recorded liabilities and Net Worth updated.`,
        tone: 'positive',
      });
    } else if (recordKind === 'goal') {
      const targetMinor = Math.round(Number(targetRupees || 0) * 100);
      const currentMinor = Math.round(Number(currentRupees || 0) * 100);
      if (targetMinor <= 0) return;
      if (editingGoal) {
        updateGoal(editingGoal.id, {
          title: name.trim(),
          targetAmountMinor: targetMinor,
          currentAmountMinor: currentMinor,
          targetDate: recordDate,
          priority,
          supportingDocumentId: attachedDocId,
        });
      } else {
        addGoal({
          title: name.trim(),
          targetAmountMinor: targetMinor,
          currentAmountMinor: currentMinor,
          targetDate: recordDate,
          currency: 'INR',
          priority,
          supportingDocumentId: attachedDocId,
        });
      }
      pushToast({
        title: editingGoal ? 'Goal updated' : 'Financial goal added',
        description: `${name.trim()} saved.`,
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
        title={titleMap[recordKind]}
        description="Attach supporting evidence directly here without leaving Financial Digital Twin."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {recordKind === 'account' && (
            <>
              <div>
                <label htmlFor="acc-name" className="block text-xs font-medium text-text-primary">
                  Account name
                </label>
                <input
                  id="acc-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Axis Savings Account"
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="acc-inst" className="block text-xs font-medium text-text-primary">
                    Institution
                  </label>
                  <input
                    id="acc-inst"
                    required
                    value={institution}
                    onChange={(e) => setInstitution(e.target.value)}
                    placeholder="e.g. Axis Bank"
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="acc-type" className="block text-xs font-medium text-text-primary">
                    Account type
                  </label>
                  <select
                    id="acc-type"
                    value={accountType}
                    onChange={(e) =>
                      setAccountType(e.target.value as FinancialAccount['accountType'])
                    }
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  >
                    <option value="checking">Checking / Salary</option>
                    <option value="savings">Savings</option>
                    <option value="tax_reserve">Tax Reserve</option>
                    <option value="investment">Investment</option>
                    <option value="credit_card">Credit Card</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="acc-bal" className="block text-xs font-medium text-text-primary">
                    Balance (INR)
                  </label>
                  <input
                    id="acc-bal"
                    type="number"
                    required
                    value={amountRupees}
                    onChange={(e) => setAmountRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="acc-date" className="block text-xs font-medium text-text-primary">
                    Balance date
                  </label>
                  <input
                    id="acc-date"
                    type="date"
                    required
                    value={recordDate}
                    onChange={(e) => setRecordDate(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  />
                </div>
              </div>
            </>
          )}

          {recordKind === 'asset' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="ast-cat" className="block text-xs font-medium text-text-primary">
                    Asset category
                  </label>
                  <select
                    id="ast-cat"
                    value={assetCategory}
                    onChange={(e) => setAssetCategory(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  >
                    <option value="Property">Property / Real Estate</option>
                    <option value="Gold">Gold & Bullion</option>
                    <option value="Vehicle">Vehicle</option>
                    <option value="Equity / Mutual Funds">Equity / Mutual Funds</option>
                    <option value="Other Asset">Other Asset</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="ast-own" className="block text-xs font-medium text-text-primary">
                    Ownership (%)
                  </label>
                  <input
                    id="ast-own"
                    type="number"
                    min="1"
                    max="100"
                    value={ownershipPercent}
                    onChange={(e) => setOwnershipPercent(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="ast-name" className="block text-xs font-medium text-text-primary">
                  Asset name
                </label>
                <input
                  id="ast-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Whitefield 2BHK Apartment"
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="ast-val" className="block text-xs font-medium text-text-primary">
                    Estimated value (INR)
                  </label>
                  <input
                    id="ast-val"
                    type="number"
                    min="1"
                    required
                    value={amountRupees}
                    onChange={(e) => setAmountRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="ast-date" className="block text-xs font-medium text-text-primary">
                    Valuation date
                  </label>
                  <input
                    id="ast-date"
                    type="date"
                    required
                    value={recordDate}
                    onChange={(e) => setRecordDate(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  />
                </div>
              </div>
            </>
          )}

          {recordKind === 'liability' && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="lia-cat" className="block text-xs font-medium text-text-primary">
                    Liability category
                  </label>
                  <select
                    id="lia-cat"
                    value={liabilityCategory}
                    onChange={(e) => setLiabilityCategory(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  >
                    <option value="Home Loan">Home Loan</option>
                    <option value="Personal Loan">Personal Loan</option>
                    <option value="Education Loan">Education Loan</option>
                    <option value="Vehicle Loan">Vehicle Loan</option>
                    <option value="Other Borrowing">Other Borrowing</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="lia-lender" className="block text-xs font-medium text-text-primary">
                    Lender
                  </label>
                  <input
                    id="lia-lender"
                    required
                    value={lender}
                    onChange={(e) => setLender(e.target.value)}
                    placeholder="e.g. SBI, HDFC"
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="lia-name" className="block text-xs font-medium text-text-primary">
                  Loan / liability label
                </label>
                <input
                  id="lia-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. SBI Home Loan — Whitefield"
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-3 gap-2.5">
                <div>
                  <label htmlFor="lia-bal" className="block text-xs font-medium text-text-primary">
                    Outstanding (INR)
                  </label>
                  <input
                    id="lia-bal"
                    type="number"
                    min="1"
                    required
                    value={amountRupees}
                    onChange={(e) => setAmountRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="lia-rate" className="block text-xs font-medium text-text-primary">
                    Rate (% p.a.)
                  </label>
                  <input
                    id="lia-rate"
                    type="number"
                    step="0.1"
                    value={interestRate}
                    onChange={(e) => setInterestRate(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="lia-emi" className="block text-xs font-medium text-text-primary">
                    EMI (INR/mo)
                  </label>
                  <input
                    id="lia-emi"
                    type="number"
                    min="0"
                    value={emiRupees}
                    onChange={(e) => setEmiRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm tabular-nums"
                  />
                </div>
              </div>
            </>
          )}

          {recordKind === 'goal' && (
            <>
              <div>
                <label htmlFor="goal-name" className="block text-xs font-medium text-text-primary">
                  Goal name
                </label>
                <input
                  id="goal-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Home Downpayment Reserve"
                  className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="goal-target" className="block text-xs font-medium text-text-primary">
                    Target amount (INR)
                  </label>
                  <input
                    id="goal-target"
                    type="number"
                    min="1"
                    required
                    value={targetRupees}
                    onChange={(e) => setTargetRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label htmlFor="goal-curr" className="block text-xs font-medium text-text-primary">
                    Current allocation (INR)
                  </label>
                  <input
                    id="goal-curr"
                    type="number"
                    min="0"
                    required
                    value={currentRupees}
                    onChange={(e) => setCurrentRupees(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-3 text-sm tabular-nums"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="goal-date" className="block text-xs font-medium text-text-primary">
                    Target date
                  </label>
                  <input
                    id="goal-date"
                    type="date"
                    required
                    value={recordDate}
                    onChange={(e) => setRecordDate(e.target.value)}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="goal-pri" className="block text-xs font-medium text-text-primary">
                    Priority
                  </label>
                  <select
                    id="goal-pri"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as 'High' | 'Medium')}
                    className="mt-1 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm"
                  >
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                  </select>
                </div>
              </div>
            </>
          )}

          <div className="flex items-center justify-between rounded-md border border-border bg-bg px-3 py-2 text-xs">
            <span className="truncate text-text-secondary">
              {attachedDocTitle
                ? `Attached: ${attachedDocTitle}`
                : attachedDocId
                  ? 'Supporting document linked'
                  : 'Optional supporting evidence'}
            </span>
            <Button type="button" variant="secondary" size="sm" onClick={() => setAttachOpen(true)}>
              <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
              Attach document
            </Button>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" size="sm" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm">
              {isEditing ? 'Save changes' : 'Save record'}
            </Button>
          </div>
        </form>
      </Drawer>

      <FinancialDocumentUploadDrawer
        open={attachOpen}
        onOpenChange={setAttachOpen}
        entryPoint="attachment"
        defaultCategory={
          recordKind === 'asset'
            ? 'asset_document'
            : recordKind === 'liability'
              ? 'loan_statement'
              : 'bank_statement'
        }
        attachmentTarget={{
          recordId:
            editingAccount?.id ??
            editingAssetLiability?.id ??
            editingGoal?.id ??
            `pending_${recordKind}`,
          recordType: recordKind,
          recordLabel: name || titleMap[recordKind],
        }}
        onAttached={(id, title) => {
          setAttachedDocId(id);
          setAttachedDocTitle(title);
        }}
      />
    </>
  );
}
