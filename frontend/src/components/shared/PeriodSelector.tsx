import { cn } from '@/lib/utils';

export interface PeriodOption<T extends string = string> {
  value: T;
  label: string;
}

interface PeriodSelectorProps<T extends string> {
  value: T;
  options: PeriodOption<T>[];
  onChange: (value: T) => void;
  ariaLabel?: string;
  className?: string;
}

export function PeriodSelector<T extends string>({
  value,
  options,
  onChange,
  ariaLabel = 'Select period',
  className,
}: PeriodSelectorProps<T>) {
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      className={cn(
        'inline-flex items-center rounded-md border border-border bg-surface p-0.5 shadow-xs',
        className,
      )}
    >
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(opt.value)}
            className={cn(
              'rounded-[5px] px-2.5 py-1 text-xs font-medium transition-colors',
              active
                ? 'bg-accent-subtle text-accent'
                : 'text-text-secondary hover:bg-surface-subtle hover:text-text-primary',
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
