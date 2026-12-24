import { useEffect, useState } from 'react';
import { AlertCircle, FileText, Upload } from 'lucide-react';
import { Drawer } from '@/components/shared/Dialog';
import { Button } from '@/components/ui/Button';
import type {
  DocumentCategory,
  LinkedRecordType,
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
  onUploaded?: (doc: { id: string; title: string }) => void;
}

export function FinancialDocumentUploadDrawer({
  open,
  onOpenChange,
  entryPoint = 'overview',
  defaultCategory,
  linkedRecord,
}: FinancialDocumentUploadDrawerProps) {
  const [category, setCategory] = useState<DocumentCategory>(
    defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint],
  );
  const [selectedFileName, setSelectedFileName] = useState<string | null>(null);
  const [selectedFileSizeLabel, setSelectedFileSizeLabel] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setCategory(defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint]);
      setSelectedFileName(null);
      setSelectedFileSizeLabel(null);
      setValidationError(null);
    }
  }, [open, defaultCategory, entryPoint]);

  const handleFileSelect = (file: File | undefined) => {
    setValidationError(null);
    if (!file) return;

    const lower = file.name.toLowerCase();
    const validExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setValidationError('Unsupported file format. Allowed: CSV, PDF, PNG, JPG.');
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setValidationError('File exceeds the 10 MB maximum size.');
      return;
    }
    setSelectedFileName(file.name);
    setSelectedFileSizeLabel(
      file.size >= 1024 * 1024
        ? `${(file.size / (1024 * 1024)).toFixed(1)} MB`
        : `${Math.max(1, Math.round(file.size / 1024))} KB`,
    );
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title="Upload Financial Document"
      description={ENTRY_SUGGESTED_HINTS[entryPoint]}
    >
      <div className="space-y-4">
        <div className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning-subtle/50 p-3 text-xs text-warning">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Document ingestion not yet available (Stage 3)</p>
            <p className="mt-0.5 text-text-secondary">
              You can select a document type and validate a local file here, but binary upload,
              OCR extraction, and automated import batches are deferred to Stage 3. Use manual
              record forms to persist financial data to PostgreSQL.
            </p>
          </div>
        </div>

        {linkedRecord && (
          <div className="rounded-md border border-border bg-bg px-3 py-2 text-xs text-text-secondary">
            Target record: <span className="font-medium text-text-primary">{linkedRecord.label}</span>
          </div>
        )}

        <div>
          <label htmlFor="upload-doc-category" className="block text-xs font-medium text-text-primary">
            Document type
          </label>
          <select
            id="upload-doc-category"
            value={category}
            onChange={(e) => setCategory(e.target.value as DocumentCategory)}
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
          <label htmlFor="upload-file-input" className="block text-xs font-medium text-text-primary">
            Select file (CSV, PDF, PNG, JPG · max 10 MB)
          </label>
          <label
            htmlFor="upload-file-input"
            className="mt-1 flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border bg-bg p-6 text-center hover:border-accent"
          >
            <Upload className="h-5 w-5 text-text-secondary" aria-hidden="true" />
            <span className="mt-2 text-xs font-medium text-text-primary">
              Choose a local file to validate
            </span>
            <span className="mt-0.5 text-[11px] text-text-secondary">
              File contents are not uploaded or stored in browser storage
            </span>
            <input
              id="upload-file-input"
              type="file"
              accept=".csv,.pdf,.png,.jpg,.jpeg"
              onChange={(e) => handleFileSelect(e.target.files?.[0])}
              className="sr-only"
            />
          </label>
        </div>

        {validationError && (
          <p role="alert" className="text-xs text-negative">
            {validationError}
          </p>
        )}

        {selectedFileName && (
          <div className="flex items-center justify-between rounded-md border border-border bg-surface px-3 py-2 text-xs">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-accent" aria-hidden="true" />
              <span className="font-medium text-text-primary">{selectedFileName}</span>
            </div>
            <span className="text-text-secondary">{selectedFileSizeLabel}</span>
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-border pt-4">
          <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button
            type="button"
            disabled
            title="Document ingestion will be enabled in Stage 3."
          >
            Upload & Import (Stage 3)
          </Button>
        </div>
      </div>
    </Drawer>
  );
}
