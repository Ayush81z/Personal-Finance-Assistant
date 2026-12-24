import { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, FileText, Upload } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { partitionDuplicateTransactions } from '@/services/financialStoreLogic';
import type {
  DocumentCategory,
  LinkedRecordType,
  Transaction,
  UploadEntryPoint,
} from '@/types/financial';

export interface DocumentCategoryOption {
  value: DocumentCategory;
  label: string;
}

export const DOCUMENT_CATEGORY_OPTIONS: DocumentCategoryOption[] = [
  { value: 'bank_statement', label: 'Bank statement' },
  { value: 'credit_card_statement', label: 'Credit card statement' },
  { value: 'payslip', label: 'Payslip' },
  { value: 'form_16', label: 'Form 16 / Form 16A' },
  { value: 'investment_statement', label: 'Investment statement' },
  { value: 'loan_statement', label: 'Loan statement' },
  { value: 'insurance_document', label: 'Insurance document' },
  { value: 'receipt_invoice', label: 'Receipt / Invoice' },
  { value: 'asset_document', label: 'Asset ownership / valuation document' },
  { value: 'other', label: 'Other financial document' },
];

const ENTRY_DEFAULT_CATEGORY: Record<UploadEntryPoint, DocumentCategory> = {
  overview: 'bank_statement',
  transactions: 'bank_statement',
  'income-expenses': 'payslip',
  'financial-twin': 'investment_statement',
  attachment: 'asset_document',
};

const ENTRY_SUGGESTED_HINTS: Record<UploadEntryPoint, string> = {
  overview: 'Suggested: Bank statements, payslips, investment & loan statements',
  transactions: 'Suggested: Bank statements & credit card statements',
  'income-expenses': 'Suggested: Payslips, Form 16/16A, invoices & income proofs',
  'financial-twin': 'Suggested: Investment statements, loan statements, bank & asset documents',
  attachment: 'Attach supporting evidence directly to this financial record',
};

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ['.csv', '.pdf', '.png', '.jpg', '.jpeg'];

function parseClientCsv(text: string, accountId: string, accountName: string, fileName: string): Transaction[] {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (lines.length < 2) return [];

  const parsed: Transaction[] = [];
  for (let i = 1; i < Math.min(lines.length, 25); i++) {
    const parts = lines[i]!.split(',').map((p) => p.trim().replace(/^"|"$/g, ''));
    if (parts.length < 3) continue;
    const date = /^\d{4}-\d{2}-\d{2}$/.test(parts[0] ?? '') ? parts[0]! : '2026-12-23';
    const description = parts[1] || 'Imported CSV Entry';
    const rawAmount = Number(parts[2]?.replace(/[^\d.-]/g, '') ?? '0');
    if (Number.isNaN(rawAmount) || rawAmount === 0) continue;
    const amountMinor = Math.round(rawAmount * 100);
    const category = parts[3] || (amountMinor > 0 ? 'Other Income' : 'Uncategorised');

    parsed.push({
      id: `csv_${i}_${Date.now()}`,
      date,
      description,
      originalDescription: `CSV/${fileName}/${i}`,
      accountId,
      accountName,
      category,
      transactionType: amountMinor > 0 ? 'income' : 'discretionary_expense',
      amountMinor,
      currency: 'INR',
      reviewStatus: 'needs_review',
      mlSuggestedCategory: category,
      mlConfidence: 0.75,
      sourceName: fileName,
      sourceKind: 'imported',
      provenance: 'imported',
    });
  }
  return parsed;
}

function buildSyntheticPreviewTransactions(
  category: DocumentCategory,
  accountId: string,
  accountName: string,
  fileName: string,
): Transaction[] {
  if (category === 'bank_statement' || category === 'credit_card_statement') {
    return [
      {
        id: `syn_1_${Date.now()}`,
        date: '2026-12-22',
        description: 'Salary Credit — FinTech Systems Pvt Ltd',
        originalDescription: 'NEFT/CR/FINTECHSYS/DEC26SAL',
        accountId,
        accountName,
        category: 'Employment Income',
        transactionType: 'income',
        amountMinor: 16500000,
        currency: 'INR',
        reviewStatus: 'verified',
        mlSuggestedCategory: 'Employment Income',
        mlConfidence: 0.99,
        sourceName: fileName,
        sourceKind: 'imported',
        provenance: 'imported',
      },
      {
        id: `syn_2_${Date.now()}`,
        date: '2026-12-23',
        description: 'Client Milestone — Horizon Tech',
        originalDescription: `IMPS/HORIZON/${fileName.slice(0, 10).toUpperCase()}`,
        accountId,
        accountName,
        category: 'Freelance Income',
        transactionType: 'income',
        amountMinor: 3500000,
        currency: 'INR',
        reviewStatus: 'needs_review',
        mlSuggestedCategory: 'Freelance Income',
        mlConfidence: 0.88,
        sourceName: fileName,
        sourceKind: 'imported',
        provenance: 'imported',
      },
    ];
  }
  return [];
}

export interface AttachmentTarget {
  recordId: string;
  recordType: LinkedRecordType;
  recordLabel: string;
}

interface FinancialDocumentUploadDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  entryPoint: UploadEntryPoint;
  defaultCategory?: DocumentCategory;
  attachmentTarget?: AttachmentTarget;
  onAttached?: (documentId: string, documentTitle: string) => void;
}

export function FinancialDocumentUploadDrawer({
  open,
  onOpenChange,
  entryPoint,
  defaultCategory,
  attachmentTarget,
  onAttached,
}: FinancialDocumentUploadDrawerProps) {
  const { accounts, incomeSources, transactions, registerDocumentUpload } = useFinancialStore();
  const { pushToast } = useToast();

  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [category, setCategory] = useState<DocumentCategory>(
    defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint],
  );
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [selectedAccountId, setSelectedAccountId] = useState(accounts[0]?.id ?? 'acc_hdfc_sal');
  const [linkedIncomeId, setLinkedIncomeId] = useState(incomeSources[0]?.id ?? '');
  const [csvPreviewRows, setCsvPreviewRows] = useState<Transaction[] | null>(null);
  const [previewDataUrl, setPreviewDataUrl] = useState<string | undefined>(undefined);
  const [previewText, setPreviewText] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (open) {
      setStep(1);
      setCategory(defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint]);
      setFile(null);
      setFileError(null);
      setCsvPreviewRows(null);
      setPreviewDataUrl(undefined);
      setPreviewText(undefined);
    }
  }, [open, defaultCategory, entryPoint]);

  const selectedAccount = accounts.find((a) => a.id === selectedAccountId) ?? accounts[0];

  const handleFileChosen = async (chosen: File | null) => {
    setFileError(null);
    if (!chosen) return;
    const lower = chosen.name.toLowerCase();
    const validExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setFileError(`Unsupported format. Allowed: ${ALLOWED_EXTENSIONS.join(', ')}`);
      return;
    }
    if (chosen.size > MAX_FILE_SIZE_BYTES) {
      setFileError('File exceeds 10 MB limit.');
      return;
    }

    setFile(chosen);
    setPreviewDataUrl(URL.createObjectURL(chosen));
    if (lower.endsWith('.csv')) {
      const text = await chosen.text();
      setPreviewText(text.slice(0, 8000));
      const parsed = parseClientCsv(
        text,
        selectedAccount?.id ?? 'acc_hdfc_sal',
        selectedAccount?.name ?? 'HDFC Salary Account',
        chosen.name,
      );
      setCsvPreviewRows(parsed);
    } else {
      setPreviewText(undefined);
      setCsvPreviewRows(null);
    }
    setStep(3);
  };

  const previewCandidates = useMemo(() => {
    if (!file || attachmentTarget) return [];
    if (csvPreviewRows !== null) return csvPreviewRows;
    return buildSyntheticPreviewTransactions(
      category,
      selectedAccount?.id ?? 'acc_hdfc_sal',
      selectedAccount?.name ?? 'HDFC Salary Account',
      file.name,
    );
  }, [file, attachmentTarget, csvPreviewRows, category, selectedAccount]);

  const { unique: uniqueRows, duplicates: duplicateRows } = useMemo(
    () => partitionDuplicateTransactions(previewCandidates, transactions),
    [previewCandidates, transactions],
  );

  const handleConfirm = () => {
    if (!file) return;
    const sizeKb = Math.max(1, Math.round(file.size / 1024));
    const linkedIncome =
      category === 'payslip' && linkedIncomeId
        ? incomeSources.find((i) => i.id === linkedIncomeId)
        : undefined;

    const effectiveTarget = attachmentTarget
      ? attachmentTarget
      : linkedIncome
        ? {
            recordId: linkedIncome.id,
            recordType: 'income_source' as LinkedRecordType,
            recordLabel: linkedIncome.name,
          }
        : undefined;

    const result = registerDocumentUpload({
      title: file.name,
      category,
      fileSizeLabel: `${sizeKb} KB`,
      mimeType: file.type || undefined,
      sourceName: selectedAccount?.institution ?? 'User Upload',
      previewDataUrl,
      previewText,
      linkedRecordId: effectiveTarget?.recordId,
      linkedRecordType: effectiveTarget?.recordType,
      linkedRecordLabel: effectiveTarget?.recordLabel,
      importedTransactions: effectiveTarget ? undefined : previewCandidates,
    });

    onAttached?.(result.document.id, result.document.title);
    pushToast({
      title: effectiveTarget ? 'Document attached' : 'Document uploaded & processed',
      description: effectiveTarget
        ? `${file.name} linked to ${effectiveTarget.recordLabel} without duplicating records.`
        : result.importedCount > 0
          ? `${result.importedCount} new record(s) imported (${result.duplicatesSkipped} duplicate skipped).`
          : `${file.name} added to central Documents registry.`,
      tone: 'positive',
    });
    onOpenChange(false);
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title={attachmentTarget ? 'Attach Supporting Document' : 'Upload Financial Document'}
      description={ENTRY_SUGGESTED_HINTS[entryPoint]}
    >
      <div className="space-y-5">
        {/* Stepper Indicator */}
        <ol className="grid grid-cols-4 gap-1.5 text-[11px] font-medium">
          {[
            { num: 1, label: '1. Type' },
            { num: 2, label: '2. Upload' },
            { num: 3, label: '3. Preview' },
            { num: 4, label: '4. Confirm' },
          ].map((s) => (
            <li
              key={s.num}
              className={`rounded border px-2 py-1 text-center ${
                step === s.num
                  ? 'border-accent bg-accent-subtle text-accent'
                  : step > s.num
                    ? 'border-positive/30 bg-positive-subtle text-positive'
                    : 'border-border bg-bg text-text-secondary'
              }`}
            >
              {s.label}
            </li>
          ))}
        </ol>

        {/* Step 1: Document Type */}
        {step === 1 && (
          <div className="space-y-4">
            <div>
              <label htmlFor="doc-cat-select" className="block text-xs font-medium text-text-primary">
                Document type
              </label>
              <select
                id="doc-cat-select"
                value={category}
                onChange={(e) => setCategory(e.target.value as DocumentCategory)}
                className="mt-1.5 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
              >
                {DOCUMENT_CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {(category === 'bank_statement' || category === 'credit_card_statement') && !attachmentTarget && (
              <div>
                <label htmlFor="doc-acc-select" className="block text-xs font-medium text-text-primary">
                  Target financial account
                </label>
                <select
                  id="doc-acc-select"
                  value={selectedAccountId}
                  onChange={(e) => setSelectedAccountId(e.target.value)}
                  className="mt-1.5 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
                >
                  {accounts.filter((a) => !a.archived).map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.name} ({acc.maskedNumber})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {category === 'payslip' && !attachmentTarget && incomeSources.length > 0 && (
              <div>
                <label htmlFor="doc-inc-select" className="block text-xs font-medium text-text-primary">
                  Associate with income source (prevents duplicate salary receipts)
                </label>
                <select
                  id="doc-inc-select"
                  value={linkedIncomeId}
                  onChange={(e) => setLinkedIncomeId(e.target.value)}
                  className="mt-1.5 h-9 w-full rounded-md border border-border bg-surface px-2.5 text-sm text-text-primary focus:border-accent focus:outline-none"
                >
                  {incomeSources.map((src) => (
                    <option key={src.id} value={src.id}>
                      {src.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex justify-end pt-2">
              <Button variant="primary" size="sm" onClick={() => setStep(2)}>
                Continue to upload
              </Button>
            </div>
          </div>
        )}

        {/* Step 2: Drag & Drop Upload */}
        {step === 2 && (
          <div className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                void handleFileChosen(e.dataTransfer.files?.[0] ?? null);
              }}
              className={`rounded-lg border border-dashed p-6 text-center transition-colors ${
                isDragging ? 'border-accent bg-accent-subtle/40' : 'border-border-strong bg-bg/60'
              }`}
            >
              <Upload className="mx-auto mb-2 h-5 w-5 text-accent" aria-hidden="true" />
              <p className="text-sm font-medium text-text-primary">
                Drag and drop a file here, or browse
              </p>
              <p className="mt-1 text-xs text-text-secondary">
                CSV (live client-side preview), PDF, PNG, or JPG · Max 10 MB
              </p>
              <label className="mt-3 inline-flex cursor-pointer items-center justify-center rounded-md border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text-primary shadow-xs hover:bg-surface-subtle">
                Choose file
                <input
                  type="file"
                  accept=".csv,.pdf,.png,.jpg,.jpeg"
                  onChange={(e) => void handleFileChosen(e.target.files?.[0] ?? null)}
                  className="visually-hidden"
                />
              </label>
            </div>

            {fileError && (
              <p role="alert" className="text-xs font-medium text-negative">
                {fileError}
              </p>
            )}

            <div className="flex justify-between pt-2">
              <Button variant="secondary" size="sm" onClick={() => setStep(1)}>
                Back
              </Button>
            </div>
          </div>
        )}

        {/* Step 3: Preview */}
        {step === 3 && file && (
          <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-lg border border-border bg-bg p-3.5">
              <FileText className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-text-primary">{file.name}</p>
                <p className="text-xs text-text-secondary">
                  {DOCUMENT_CATEGORY_OPTIONS.find((o) => o.value === category)?.label} ·{' '}
                  {Math.max(1, Math.round(file.size / 1024))} KB
                </p>
              </div>
              <FinancialStatusIndicator
                label={csvPreviewRows !== null ? 'CSV Parsed' : 'Synthetic Preview'}
                tone={csvPreviewRows !== null ? 'positive' : 'warning'}
              />
            </div>

            {csvPreviewRows === null && !attachmentTarget && (
              <p className="rounded-md border border-warning/25 bg-warning-subtle/40 px-3 py-2 text-xs text-text-primary">
                PDF/image extraction, OCR, and PySpark pipelines are not active in Stage 1. Showing an illustrative synthetic extraction preview.
              </p>
            )}

            {attachmentTarget ? (
              <div className="rounded-md border border-accent/25 bg-accent-subtle/40 p-3 text-xs text-text-primary">
                This file will be linked directly to <strong>{attachmentTarget.recordLabel}</strong> as supporting evidence without creating duplicate financial records.
              </div>
            ) : previewCandidates.length > 0 ? (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-text-primary">
                    Extracted Records ({uniqueRows.length} new, {duplicateRows.length} duplicate skipped)
                  </span>
                </div>
                <ul className="max-h-48 divide-y divide-border overflow-y-auto rounded-md border border-border bg-surface text-xs">
                  {uniqueRows.map((row) => (
                    <li key={row.id} className="flex items-center justify-between gap-2 px-3 py-2">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-text-primary">{row.description}</p>
                        <p className="text-[11px] text-text-secondary">{row.date} · New</p>
                      </div>
                      <FinancialValue amountMinor={row.amountMinor} className="shrink-0" />
                    </li>
                  ))}
                  {duplicateRows.map((row) => (
                    <li
                      key={row.id}
                      className="flex items-center justify-between gap-2 bg-bg/60 px-3 py-2 opacity-75"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-text-primary">{row.description}</p>
                        <p className="text-[11px] text-warning">
                          {row.date} · Duplicate detected (skipped)
                        </p>
                      </div>
                      <FinancialValue amountMinor={row.amountMinor} className="shrink-0" />
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="rounded-md border border-border bg-bg p-3 text-xs text-text-secondary">
                Document metadata validated. Ready to store in the central Documents registry.
              </p>
            )}

            <div className="flex justify-between pt-2">
              <Button variant="secondary" size="sm" onClick={() => setStep(2)}>
                Choose another file
              </Button>
              <Button variant="primary" size="sm" onClick={() => setStep(4)}>
                Review & confirm
              </Button>
            </div>
          </div>
        )}

        {/* Step 4: Confirm */}
        {step === 4 && file && (
          <div className="space-y-4">
            <div className="rounded-lg border border-border bg-bg p-4 text-xs">
              <div className="flex items-center gap-2 font-semibold text-text-primary">
                <CheckCircle2 className="h-4 w-4 text-positive" aria-hidden="true" />
                <span>Ready to commit to central financial store</span>
              </div>
              <dl className="mt-3 space-y-1.5 text-text-secondary">
                <div className="flex justify-between">
                  <dt>File</dt>
                  <dd className="font-medium text-text-primary">{file.name}</dd>
                </div>
                <div className="flex justify-between">
                  <dt>Category</dt>
                  <dd className="text-text-primary">
                    {DOCUMENT_CATEGORY_OPTIONS.find((o) => o.value === category)?.label}
                  </dd>
                </div>
                {!attachmentTarget && previewCandidates.length > 0 && (
                  <div className="flex justify-between">
                    <dt>Records to import</dt>
                    <dd className="font-medium text-positive">
                      {uniqueRows.length} new ({duplicateRows.length} duplicates skipped)
                    </dd>
                  </div>
                )}
              </dl>
            </div>

            <div className="flex justify-between pt-2">
              <Button variant="secondary" size="sm" onClick={() => setStep(3)}>
                Back
              </Button>
              <Button variant="primary" size="sm" onClick={handleConfirm}>
                Confirm & store
              </Button>
            </div>
          </div>
        )}
      </div>
    </Drawer>
  );
}
