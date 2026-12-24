import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';

interface ChartContainerProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function ChartContainer({
  title,
  subtitle,
  actions,
  footer,
  children,
  className,
}: ChartContainerProps) {
  return (
    <section className={cn('rounded-lg border border-border bg-surface p-5 shadow-xs', className)}>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-text-primary">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-text-secondary">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className="w-full">{children}</div>
      {footer && <div className="mt-3 border-t border-border pt-3 text-xs text-text-secondary">{footer}</div>}
    </section>
  );
}
