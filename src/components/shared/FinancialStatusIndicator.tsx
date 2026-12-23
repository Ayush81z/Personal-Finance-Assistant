import { AlertCircle, CheckCircle2, Clock, Info, MinusCircle } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { FinancialStatusTone, RecordProvenance } from '@/types/financial';

interface FinancialStatusIndicatorProps {
  label: string;
  tone?: FinancialStatusTone;
  provenance?: RecordProvenance;
  className?: string;
}

const TONE_STYLES: Record<FinancialStatusTone, string> = {
  positive: 'bg-positive-subtle text-positive border-positive/20',
  warning: 'bg-warning-subtle text-warning border-warning/20',
  negative: 'bg-negative-subtle text-negative border-negative/20',
  accent: 'bg-accent-subtle text-accent border-accent/20',
  neutral: 'bg-surface-subtle text-text-secondary border-border',
};

const TONE_ICON: Record<FinancialStatusTone, typeof CheckCircle2> = {
  positive: CheckCircle2,
  warning: Clock,
  negative: AlertCircle,
  accent: Info,
  neutral: MinusCircle,
};

export function FinancialStatusIndicator({
  label,
  tone = 'neutral',
  provenance,
  className,
}: FinancialStatusIndicatorProps) {
  const Icon = TONE_ICON[tone];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium',
        TONE_STYLES[tone],
        className,
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{label}</span>
      {provenance === 'simulated' && (
        <span className="text-[10px] uppercase tracking-wide opacity-80">· Sim</span>
      )}
    </span>
  );
}
