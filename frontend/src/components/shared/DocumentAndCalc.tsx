import { useId } from 'react';
import { FileText, Upload } from 'lucide-react';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { cn } from '@/lib/utils';
import type { CurrencyCode } from '@/types/financial';

interface FileUploadProps {
  accept?: string;
  label: string;
  helperText?: string;
  onFileSelect: (file: File | null) => void;
  className?: string;
}

export function FileUpload({
  accept = '.csv,.pdf',
  label,
  helperText = 'Local preview only — files are not uploaded to external services in Stage 1.',
  onFileSelect,
  className,
}: FileUploadProps) {
  const id = useId();
  return (
    <div className={cn('space-y-1.5', className)}>
      <label
        htmlFor={id}
        className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-bg/60 px-4 py-6 text-center transition-colors hover:border-accent hover:bg-accent-subtle/30"
      >
        <Upload className="mb-2 h-5 w-5 text-accent" aria-hidden="true" />
        <span className="text-sm font-medium text-text-primary">{label}</span>
        <span className="mt-1 text-xs text-text-secondary">{helperText}</span>
        <input
          id={id}
          type="file"
          accept={accept}
          onChange={(e) => onFileSelect(e.target.files?.[0] ?? null)}
          className="visually-hidden"
        />
      </label>
    </div>
  );
}

interface DocumentPreviewProps {
  title: string;
  categoryLabel: string;
  uploadedAt: string;
  fileSizeLabel: string;
  sourceName: string;
  className?: string;
}

export function DocumentPreview({
  title,
  categoryLabel,
  uploadedAt,
  fileSizeLabel,
  sourceName,
  className,
}: DocumentPreviewProps) {
  return (
    <div className={cn('rounded-lg border border-border bg-bg p-4', className)}>
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-accent">
          <FileText className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-text-primary">{title}</p>
          <p className="mt-0.5 text-xs text-text-secondary">
            {categoryLabel} · {sourceName} · {fileSizeLabel}
          </p>
          <p className="mt-1 text-xs text-text-secondary">Recorded: {uploadedAt}</p>
        </div>
      </div>
    </div>
  );
}

export interface CalculationLineItem {
  label: string;
  amountMinor: number;
  note?: string;
  emphasis?: 'default' | 'deduction' | 'total';
}

interface CalculationBreakdownProps {
  title: string;
  currency?: CurrencyCode;
  items: CalculationLineItem[];
  footnote?: string;
  className?: string;
}

export function CalculationBreakdown({
  title,
  currency = 'INR',
  items,
  footnote,
  className,
}: CalculationBreakdownProps) {
  return (
    <div className={cn('rounded-lg border border-border bg-surface p-4 shadow-xs', className)}>
      <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
      <dl className="mt-3 divide-y divide-border text-sm">
        {items.map((item) => (
          <div
            key={item.label}
            className={cn(
              'flex items-baseline justify-between gap-4 py-2',
              item.emphasis === 'total' && 'font-semibold',
            )}
          >
            <div>
              <dt className="text-text-primary">{item.label}</dt>
              {item.note && <dd className="text-xs text-text-secondary">{item.note}</dd>}
            </div>
            <dd>
              <FinancialValue
                amountMinor={item.amountMinor}
                currency={currency}
                showSign={item.emphasis === 'deduction'}
                className={cn(
                  item.emphasis === 'deduction' && 'text-positive',
                  item.emphasis === 'total' && 'font-semibold',
                )}
              />
            </dd>
          </div>
        ))}
      </dl>
      {footnote && <p className="mt-2.5 text-xs text-text-secondary">{footnote}</p>}
    </div>
  );
}
