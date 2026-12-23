import { formatCurrency } from '@/lib/currency';
import { cn } from '@/lib/utils';
import type { CurrencyCode, RecordProvenance } from '@/types/financial';

interface FinancialValueProps {
  amountMinor: number;
  currency?: CurrencyCode;
  showSign?: boolean;
  compact?: boolean;
  provenance?: RecordProvenance;
  className?: string;
}

export function FinancialValue({
  amountMinor,
  currency = 'INR',
  showSign = false,
  compact = false,
  provenance,
  className,
}: FinancialValueProps) {
  const formatted = formatCurrency(amountMinor, currency, { showSign, compact });
  return (
    <span
      className={cn('tabular-nums font-medium tracking-tight text-text-primary', className)}
      title={provenance === 'simulated' ? 'Simulated illustrative estimate' : undefined}
    >
      {formatted}
    </span>
  );
}
