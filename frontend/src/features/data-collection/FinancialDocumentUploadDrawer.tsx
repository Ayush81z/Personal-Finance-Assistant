import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, FileText, Info, Trash2, Upload } from 'lucide-react';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import type { SimpleImportPreviewResponse } from '@/api/types';
import { Drawer } from '@/components/shared/Dialog';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { formatCurrency } from '@/lib/currency';
import type { DocumentCategory, LinkedRecordType, UploadEntryPoint } from '@/types/financial';

export interface DocumentCategoryOption {
  value: DocumentCategory;
  backendValue: string;
  label: string;
}

export const DOCUMENT_CATEGORY_OPTIONS: DocumentCategoryOption[] = [
  { value: 'bank_statement', backendValue: 'bank_statement', label: 'Bank statement' },
  {
    value: 'credit_card_statement',
    backendValue: 'credit_card_statement',
    label: 'Credit card statement',
  },
  { value: 'payslip', backendValue: 'payslip', label: 'Payslip' },
  { value: 'form_16', backendValue: 'tax_document', label: 'Form 16 / Tax document' },
  {
    value: 'investment_statement',
    backendValue: 'investment_statement',
    label: 'Investment statement',
  },
  { value: 'loan_statement', backendValue: 'loan_statement', label: 'Loan statement' },
  {
    value: 'other',
    backendValue: 'other_financial_document',
    label: 'Other financial document',
  },
];

const ENTRY_DEFAULT_CATEGORY: Record<UploadEntryPoint, DocumentCategory> = {
  overview: 'bank_statement',
  transactions: 'bank_statement',
  'income-expenses': 'payslip',
  'financial-twin': 'investment_statement',
  attachment: 'other',
};

const ENTRY_SUGGESTED_HINTS: Record<UploadEntryPoint, string> = {
  overview: 'Upload a statement to extract, preview, and import transactions.',
  transactions: 'Upload a bank or credit card statement to import transactions.',
  'income-expenses': 'Upload payslips, Form 16/16A, or income documents.',
  'financial-twin': 'Upload investment, loan, or bank balance statements.',
  attachment: 'Attach supporting evidence directly to this financial record.',
};

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ['.pdf', '.csv', '.xlsx', '.png', '.jpg', '.jpeg'];

function toBackendCategory(cat: DocumentCategory): string {
  const match = DOCUMENT_CATEGORY_OPTIONS.find((opt) => opt.value === cat);
  return match?.backendValue ?? 'other_financial_document';
}

export interface FinancialDocumentUploadDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  entryPoint?: UploadEntryPoint;
  defaultCategory?: DocumentCategory;
  linkedRecord?: {
    id: string;
    type: LinkedRecordType;
    label: string;
  };
  onUploaded?: (doc: { id: string; title: string; importBatchId?: string | null }) => void;
}

export function FinancialDocumentUploadDrawer({
  open,
  onOpenChange,
  entryPoint = 'overview',
  defaultCategory,
  linkedRecord,
  onUploaded,
}: FinancialDocumentUploadDrawerProps) {
  const {
    accounts,
    financialYear,
    loadOverviewData,
    loadTwinData,
    loadTransactionsData,
    loadDocumentsData,
    loadSourcesData,
  } = useFinancialStore();
  const { pushToast } = useToast();

  const [category, setCategory] = useState<DocumentCategory>(
    defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint],
  );
  const [accountId, setAccountId] = useState<string>('');
  const [financialPeriod, setFinancialPeriod] = useState<string>(financialYear || '');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [preview, setPreview] = useState<SimpleImportPreviewResponse | null>(null);
  const [isDuplicateDoc, setIsDuplicateDoc] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [importedDone, setImportedDone] = useState(false);

  const requiresAccount =
    category === 'bank_statement' || category === 'credit_card_statement';

  useEffect(() => {
    if (open) {
      setCategory(defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint]);
      setAccountId('');
      setFinancialPeriod(financialYear || '');
      setSelectedFile(null);
      setValidationError(null);
      setUploading(false);
      setUploadProgress(0);
      setPreview(null);
      setIsDuplicateDoc(false);
      setConfirming(false);
      setImportedDone(false);
    }
  }, [open, defaultCategory, entryPoint, financialYear]);

  const handleFileSelect = (file: File | undefined) => {
    setValidationError(null);
    setPreview(null);
    setImportedDone(false);
    if (!file) return;

    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      setValidationError('Unsupported file format. Allowed: PDF, CSV, XLSX, PNG, JPG.');
      return;
    }
    if (file.size === 0) {
      setValidationError('Selected file is empty.');
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setValidationError('File exceeds the 20 MB maximum size.');
      return;
    }
    setSelectedFile(file);
  };

  const handleUploadAndPreview = async () => {
    if (!selectedFile) {
      setValidationError('Select a file to upload.');
      return;
    }
    if (requiresAccount && !accountId) {
      setValidationError('Please select a financial account for this statement.');
      return;
    }
    setValidationError(null);
    setUploading(true);
    setUploadProgress(0);

    try {
      const uploaded = await documentsApi.uploadWithProgress(
        {
          file: selectedFile,
          documentCategory: toBackendCategory(category),
          financialPeriod: financialPeriod.trim() || undefined,
          accountId: accountId || undefined,
        },
        (pct) => setUploadProgress(pct),
      );
      setIsDuplicateDoc(uploaded.is_duplicate);
      onUploaded?.({
        id: uploaded.document_id,
        title: uploaded.original_filename,
        importBatchId: uploaded.import_batch_id,
      });

      const prev = await documentsApi.previewImport(
        uploaded.document_id,
        accountId || undefined,
      );
      setPreview(prev);
      await Promise.all([loadDocumentsData(), loadSourcesData()]);
    } catch (err) {
      const msg = formatApiErrorMessage(err, 'Unable to upload and extract document.');
      setValidationError(msg);
      pushToast({ title: 'Upload failed', description: msg, tone: 'negative' });
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!preview) return;
    setConfirming(true);
    setValidationError(null);
    try {
      const res = await documentsApi.confirmImport(
        preview.document_id,
        accountId || preview.account_id || undefined,
      );
      setImportedDone(true);
      pushToast({
        title: 'Import completed',
        description: `${res.imported_count} transaction(s) imported (${res.skipped_duplicates} duplicate, ${res.skipped_invalid} invalid skipped).`,
        tone: 'positive',
      });
      await Promise.all([
        loadOverviewData('monthly', true),
        loadTwinData(true),
        loadTransactionsData(),
        loadDocumentsData(),
        loadSourcesData(),
      ]);
    } catch (err) {
      const msg = formatApiErrorMessage(err, 'Unable to confirm import.');
      setValidationError(msg);
      pushToast({ title: 'Import failed', description: msg, tone: 'negative' });
    } finally {
      setConfirming(false);
    }
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title="Upload Financial Document"
      description={ENTRY_SUGGESTED_HINTS[entryPoint]}
    >
      <div className="space-y-4">
        {linkedRecord && (
          <div className="rounded-md border border-border bg-bg px-3 py-2 text-xs text-text-secondary">
            Target record: <span className="font-medium text-text-primary">{linkedRecord.label}</span>
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="upload-doc-category" className="block text-xs font-medium text-text-primary">
              Document type
            </label>
            <select
              id="upload-doc-category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value as DocumentCategory);
                setPreview(null);
              }}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              {DOCUMENT_CATEGORY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="upload-account-id" className="block text-xs font-medium text-text-primary">
              Financial account {requiresAccount ? '(required)' : '(optional)'}
            </label>
            <select
              id="upload-account-id"
              value={accountId}
              onChange={(e) => {
                setAccountId(e.target.value);
                setPreview(null);
              }}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="">Select account…</option>
              {accounts
                .filter((a) => !a.archived)
                .map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name} ({acc.institution})
                  </option>
                ))}
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="upload-period" className="block text-xs font-medium text-text-primary">
            Financial period (optional)
          </label>
          <input
            id="upload-period"
            type="text"
            value={financialPeriod}
            onChange={(e) => setFinancialPeriod(e.target.value)}
            placeholder="e.g. FY 2026-27 or Apr 2026"
            className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="upload-file-input" className="block text-xs font-medium text-text-primary">
            Select file (PDF, CSV, XLSX, PNG, JPG · max 20 MB)
          </label>
          <label
            htmlFor="upload-file-input"
            className="mt-1 flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border bg-bg p-5 text-center hover:border-accent"
          >
            <Upload className="h-5 w-5 text-text-secondary" aria-hidden="true" />
            <span className="mt-2 text-xs font-medium text-text-primary">
              {selectedFile ? selectedFile.name : 'Choose a financial document'}
            </span>
            <span className="mt-0.5 text-[11px] text-text-secondary">
              Upload → Extract → Validate → Preview → Confirm Import
            </span>
            <input
              id="upload-file-input"
              type="file"
              accept=".pdf,.csv,.xlsx,.png,.jpg,.jpeg"
              onChange={(e) => handleFileSelect(e.target.files?.[0])}
              className="sr-only"
            />
          </label>
        </div>

        {selectedFile && !preview && (
          <div className="flex items-center justify-between rounded-md border border-border bg-surface px-3 py-2 text-xs">
            <div className="flex items-center gap-2 truncate">
              <FileText className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
              <span className="truncate font-medium text-text-primary">{selectedFile.name}</span>
            </div>
            <button
              type="button"
              onClick={() => setSelectedFile(null)}
              className="rounded p-1 text-text-secondary hover:text-negative"
              aria-label="Remove selected file"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {uploading && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs text-text-secondary">
              <span>Uploading & extracting records…</span>
              <span className="tabular-nums">{uploadProgress}%</span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-border">
              <div
                className="h-full bg-accent transition-all"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {validationError && (
          <div role="alert" className="flex items-start gap-2 rounded-md border border-negative/30 bg-negative-subtle/40 p-2.5 text-xs text-negative">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{validationError}</span>
          </div>
        )}

        {preview && (
          <div className="space-y-3 rounded-lg border border-border bg-bg p-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <div>
                <p className="font-semibold text-text-primary">
                  Extraction Preview ({preview.extraction_method})
                </p>
                <p className="text-[11px] text-text-secondary">
                  Valid: <strong className="text-positive">{preview.valid_count}</strong> · Duplicate:{' '}
                  <strong className="text-warning">{preview.duplicate_count}</strong> · Invalid:{' '}
                  <strong className="text-negative">{preview.invalid_count}</strong>
                </p>
              </div>
              {isDuplicateDoc && (
                <span className="inline-flex items-center gap-1 rounded bg-accent-subtle px-2 py-0.5 text-[11px] font-medium text-accent">
                  <Info className="h-3 w-3" /> Existing file referenced
                </span>
              )}
            </div>

            <div className="max-h-56 overflow-auto rounded border border-border bg-surface">
              <table className="w-full border-collapse text-left text-xs">
                <thead className="border-b border-border bg-bg text-[11px] text-text-secondary">
                  <tr>
                    <th className="px-2.5 py-1.5">Row</th>
                    <th className="px-2.5 py-1.5">Details</th>
                    <th className="px-2.5 py-1.5">Amount</th>
                    <th className="px-2.5 py-1.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {preview.records.map((row) => {
                    const amt = row.amount ? Number(row.amount) : null;
                    const tone =
                      row.status === 'valid'
                        ? 'positive'
                        : row.status === 'duplicate'
                          ? 'warning'
                          : 'negative';
                    return (
                      <tr key={row.sequence_number}>
                        <td className="px-2.5 py-1.5 font-mono text-[11px]">#{row.sequence_number}</td>
                        <td className="px-2.5 py-1.5">
                          <p className="font-medium text-text-primary">{row.description}</p>
                          <p className="text-[11px] text-text-secondary">
                            {row.transaction_date ?? 'No date'}
                            {row.skip_reason ? ` · ${row.skip_reason}` : ''}
                          </p>
                        </td>
                        <td className="px-2.5 py-1.5 tabular-nums">
                          {amt !== null && !Number.isNaN(amt)
                            ? `${row.direction === 'credit' ? '+' : '-'}${formatCurrency(Math.round(amt * 100), 'INR')}`
                            : '—'}
                        </td>
                        <td className="px-2.5 py-1.5">
                          <FinancialStatusIndicator label={row.status} tone={tone} />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {importedDone && (
              <div className="flex items-center gap-2 rounded-md border border-positive/30 bg-positive/10 px-3 py-2 text-xs text-positive">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>Valid transactions imported into your ledger.</span>
              </div>
            )}
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-border pt-4">
          <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          {!preview ? (
            <Button
              type="button"
              disabled={uploading || !selectedFile}
              onClick={() => void handleUploadAndPreview()}
            >
              {uploading ? `Uploading (${uploadProgress}%)…` : 'Upload & Preview'}
            </Button>
          ) : !importedDone ? (
            <Button
              type="button"
              disabled={!preview.can_import || confirming}
              onClick={() => void handleConfirmImport()}
            >
              {confirming ? 'Importing…' : `Confirm Import (${preview.valid_count})`}
            </Button>
          ) : null}
        </div>
      </div>
    </Drawer>
  );
}
