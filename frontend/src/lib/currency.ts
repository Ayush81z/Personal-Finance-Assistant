import type { CurrencyCode } from '@/types/financial';

const CURRENCY_LOCALE: Record<CurrencyCode, string> = {
  INR: 'en-IN',
  USD: 'en-US',
  EUR: 'de-DE',
};

export interface FormatCurrencyOptions {
  showSign?: boolean;
  compact?: boolean;
  maximumFractionDigits?: number;
}

/**
 * Formats integer minor units (e.g. paise/cents) into a locale-appropriate currency string.
 */
export function formatCurrency(
  amountMinor: number,
  currency: CurrencyCode = 'INR',
  options: FormatCurrencyOptions = {},
): string {
  const { showSign = false, compact = false, maximumFractionDigits } = options;
  const majorValue = amountMinor / 100;
  const absMajor = Math.abs(majorValue);

  const formatter = new Intl.NumberFormat(CURRENCY_LOCALE[currency], {
    style: 'currency',
    currency,
    notation: compact ? 'compact' : 'standard',
    minimumFractionDigits: compact ? 0 : maximumFractionDigits ?? (amountMinor % 100 === 0 ? 0 : 2),
    maximumFractionDigits: compact ? 1 : maximumFractionDigits ?? (amountMinor % 100 === 0 ? 0 : 2),
  });

  const formatted = formatter.format(absMajor);
  if (amountMinor < 0) {
    return `-${formatted}`;
  }
  if (showSign && amountMinor > 0) {
    return `+${formatted}`;
  }
  return formatted;
}

export function formatPercent(value: number, showSign = false): string {
  const prefix = showSign && value > 0 ? '+' : '';
  return `${prefix}${value.toFixed(1)}%`;
}

export function formatShortDate(isoDate: string): string {
  const date = new Date(isoDate);
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date);
}
