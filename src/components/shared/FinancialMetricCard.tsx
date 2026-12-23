import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';
import { FinancialStatusIndicator } from '@/components/shared/FinancialStatusIndicator';
import { FinancialValue } from '@/components/shared/FinancialValue';
import { formatPercent } from '@/lib/currency';
import { cn } from '@/lib/utils';
import type { CurrencyCode, RecordProvenance } from '@/types/financial';

interface FinancialMetricCardProps {
  label: string;
  amountMinor: number;
  currency?: CurrencyCode;
  deltaPercent?: number;
  deltaLabel?: string;
  invertDeltaTone?: boolean;
  provenance: RecordProvenance;
  footnote?: string;
  className?: string;
}

export function FinancialMetricCard({
  label,
  amountMinor,
  currency = 'INR',
  deltaPercent,
  deltaLabel,
  invertDeltaTone = false,
  provenance,
  footnote,
  className,
}: FinancialMetricCardProps) {
  const hasDelta = typeof deltaPercent === 'number';
  const isPositive = hasDelta && deltaPercent > 0;
  const isNegative = hasDelta && deltaPercent < 0;

  const goodChange = invertDeltaTone ? isNegative : isPositive;
  const badChange = invertDeltaTone ? isPositive : isNegative;

  const DeltaIcon = isPositive ? ArrowUpRight : isNegative ? ArrowDownRight : Minus;

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface p-4 shadow-xs transition-colors',
        className,
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-text-secondary">{label}</span>
        <FinancialStatusIndicator
          label={provenance === 'observed' ? 'Observed' : 'Simulated'}
          tone={provenance === 'observed' ? 'neutral' : 'warning'}
        />
      </div>

      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <FinancialValue
          amountMinor={amountMinor}
          currency={currency}
          provenance={provenance}
          className="text-2xl font-semibold text-text-primary"
        />
      </div>

      {(hasDelta || footnote) && (
        <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
          {hasDelta && (
            <span
              className={cn(
                'inline-flex items-center gap-0.5 font-medium tabular-nums',
                goodChange && 'text-positive',
                badChange && 'text-negative',
                !goodChange && !badChange && 'text-text-secondary',
              )}
            >
              <DeltaIcon className="h-3.5 w-3.5" aria-hidden="true" />
              {formatPercent(deltaPercent, true)}
            </span>
          )}
          {deltaLabel && <span className="text-text-secondary">{deltaLabel}</span>}
          {!hasDelta && footnote && <span className="text-text-secondary">{footnote}</span>}
        </div>
      )}
    </div>
  );
}
