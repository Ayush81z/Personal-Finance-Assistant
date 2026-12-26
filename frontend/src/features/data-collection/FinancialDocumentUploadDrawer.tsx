import { useEffect, useState } from 'react';
import { CheckCircle2, FileText, Info, Trash2, Upload } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { documentsApi } from '@/api/documents.api';
import { formatApiErrorMessage } from '@/api/errors';
import type { DocumentUploadResponse } from '@/api/types';
import { Drawer } from '@/components/shared/Dialog';
import { useToast } from '@/components/shared/Toast';
import { Button } from '@/components/ui/Button';
import { useFinancialStore } from '@/context/FinancialStoreContext';
import { ProcessingLifecycleTimeline } from '@/features/ingestion/ProcessingLifecycleTimeline';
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
  overview: 'Suggested: Bank statements, payslips, investment & loan statements',
  transactions: 'Suggested: Bank statements & credit card statements',
  'income-expenses': 'Suggested: Payslips, Form 16/16A & tax documents',
  'financial-twin': 'Suggested: Investment statements, loan statements & bank statements',
  attachment: 'Attach supporting evidence directly to this financial record',
};

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;
const MAX_FILES_PER_UPLOAD = 5;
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
  const navigate = useNavigate();
  const { accounts, financialYear, loadDocumentsData, loadSourcesData } = useFinancialStore();
  const { pushToast } = useToast();

  const [category, setCategory] = useState<DocumentCategory>(
    defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint],
  );
  const [accountId, setAccountId] = useState<string>('');
  const [financialPeriod, setFinancialPeriod] = useState<string>(financialYear || '');
  const [files, setFiles] = useState<File[]>([]);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [results, setResults] = useState<DocumentUploadResponse[]>([]);

  useEffect(() => {
    if (open) {
      setCategory(defaultCategory ?? ENTRY_DEFAULT_CATEGORY[entryPoint]);
      setAccountId('');
      setFinancialPeriod(financialYear || '');
      setFiles([]);
      setValidationError(null);
      setUploading(false);
      setUploadProgress(0);
      setResults([]);
    }
  }, [open, defaultCategory, entryPoint, financialYear]);

  const handleFilesSelect = (fileList: FileList | null) => {
    setValidationError(null);
    if (!fileList || fileList.length === 0) return;

    const incoming = Array.from(fileList);
    if (incoming.length + files.length > MAX_FILES_PER_UPLOAD) {
      setValidationError(`Maximum ${MAX_FILES_PER_UPLOAD} files per upload.`);
      return;
    }

    const accepted: File[] = [];
    for (const file of incoming) {
      const lower = file.name.toLowerCase();
      if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
        setValidationError(`Unsupported format for '${file.name}'. Allowed: PDF, CSV, XLSX, PNG, JPG.`);
        return;
      }
      if (file.size === 0) {
        setValidationError(`'${file.name}' is empty.`);
        return;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        setValidationError(`'${file.name}' exceeds the 20 MB maximum size.`);
        return;
      }
      accepted.push(file);
    }
    setFiles((prev) => [...prev, ...accepted]);
  };

  const handleUpload = async () => {
    if (files.length === 0) {
      setValidationError('Select at least one file to upload.');
      return;
    }
    setValidationError(null);
    setUploading(true);
    setUploadProgress(0);

    const uploadedResponses: DocumentUploadResponse[] = [];
    try {
      for (let i = 0; i < files.length; i += 1) {
        const file = files[i];
        if (!file) continue;
        const res = await documentsApi.uploadWithProgress(
          {
            file,
            documentCategory: toBackendCategory(category),
            financialPeriod: financialPeriod.trim() || undefined,
            accountId: accountId || undefined,
          },
          (pct) => {
            const overall = Math.round(((i + pct / 100) / files.length) * 100);
            setUploadProgress(overall);
          },
        );
        uploadedResponses.push(res);
        onUploaded?.({
          id: res.document_id,
          title: res.original_filename,
          importBatchId: res.import_batch_id,
        });
      }

      setResults(uploadedResponses);
      setFiles([]);
      await Promise.all([loadDocumentsData(), loadSourcesData()]);

      const dupCount = uploadedResponses.filter((r) => r.is_duplicate).length;
      pushToast({
        title:
          dupCount > 0 && dupCount === uploadedResponses.length
            ? 'Existing document referenced'
            : 'Document uploaded',
        description:
          dupCount > 0
            ? `${uploadedResponses.length} file(s) processed (${dupCount} duplicate detected).`
            : `${uploadedResponses.length} file(s) queued for extraction and ETL.`,
        tone: dupCount > 0 ? 'info' : 'positive',
      });
    } catch (err) {
      const msg = formatApiErrorMessage(err, 'Failed to upload document.');
      setValidationError(msg);
      pushToast({ title: 'Upload failed', description: msg, tone: 'negative' });
    } finally {
      setUploading(false);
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
            <label htmlFor="upload-account-id" className="block text-xs font-medium text-text-primary">
              Associated account (optional)
            </label>
            <select
              id="upload-account-id"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
              className="mt-1 block w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text-primary focus:border-accent focus:outline-none"
            >
              <option value="">Select later during review</option>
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
            Select files (PDF, CSV, XLSX, PNG, JPG · max 20 MB each · up to 5 files)
          </label>
          <label
            htmlFor="upload-file-input"
            className="mt-1 flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border bg-bg p-5 text-center hover:border-accent"
          >
            <Upload className="h-5 w-5 text-text-secondary" aria-hidden="true" />
            <span className="mt-2 text-xs font-medium text-text-primary">
              Choose financial documents to upload
            </span>
            <span className="mt-0.5 text-[11px] text-text-secondary">
              Stored securely in Fiscally backend and processed via Airflow & PySpark
            </span>
            <input
              id="upload-file-input"
              type="file"
              multiple
              accept=".pdf,.csv,.xlsx,.png,.jpg,.jpeg"
              onChange={(e) => handleFilesSelect(e.target.files)}
              className="sr-only"
            />
          </label>
        </div>

        {validationError && (
          <p role="alert" className="text-xs text-negative">
            {validationError}
          </p>
        )}

        {files.length > 0 && (
          <ul className="space-y-1.5">
            {files.map((file, idx) => (
              <li
                key={`${file.name}-${idx}`}
                className="flex items-center justify-between rounded-md border border-border bg-surface px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2 truncate">
                  <FileText className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  <span className="truncate font-medium text-text-primary">{file.name}</span>
                  <span className="text-text-secondary">
                    {file.size >= 1024 * 1024
                      ? `${(file.size / (1024 * 1024)).toFixed(1)} MB`
                      : `${Math.max(1, Math.round(file.size / 1024))} KB`}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                  className="rounded p-1 text-text-secondary hover:text-negative"
                  aria-label={`Remove ${file.name}`}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            ))}
          </ul>
        )}

        {uploading && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs text-text-secondary">
              <span>Uploading to server…</span>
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

        {results.length > 0 && (
          <div className="space-y-3">
            {results.map((res) => (
              <div key={res.document_id} className="space-y-2">
                <div className="flex items-start gap-2 rounded-md border border-border bg-surface px-3 py-2 text-xs">
                  {res.is_duplicate ? (
                    <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-positive" aria-hidden="true" />
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-text-primary truncate">{res.original_filename}</p>
                    <p className="text-[11px] text-text-secondary">
                      {res.is_duplicate
                        ? 'Exact duplicate already uploaded — referencing existing batch.'
                        : `Ingested (${res.processing_status})`}
                    </p>
                  </div>
                </div>
                {res.import_batch_id && (
                  <ProcessingLifecycleTimeline
                    importBatchId={res.import_batch_id}
                    initialStatus={res.processing_status}
                    onOpenReview={(batchId) => {
                      onOpenChange(false);
                      navigate(`/imports/${batchId}/review`);
                    }}
                  />
                )}
              </div>
            ))}
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-border pt-4">
          <Button type="button" variant="secondary" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button
            type="button"
            disabled={uploading || files.length === 0}
            onClick={() => void handleUpload()}
          >
            {uploading ? `Uploading (${uploadProgress}%)…` : 'Upload & Start Ingestion'}
          </Button>
        </div>
      </div>
    </Drawer>
  );
}
