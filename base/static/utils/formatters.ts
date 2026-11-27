/**
 * base/static/utils/formatters.ts
 * Utilitaires TypeScript de formatage pour MELODI ERP
 */

export interface CurrencyFormatOptions {
  currency?: string;
  locale?: string;
  decimals?: number;
}

export function formatCurrency(
  value: number | string | null | undefined,
  options: CurrencyFormatOptions = {}
): string {
  const num = typeof value === 'string' ? parseFloat(value) : (value ?? 0);
  const currency = options.currency ?? 'EUR';
  const locale = options.locale ?? 'fr-FR';
  const decimals = options.decimals ?? 2;

  if (isNaN(num)) return '-';

  try {
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency,
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(num);
  } catch {
    return `${num.toFixed(decimals)} ${currency}`;
  }
}

export function truncateText(text: string | null | undefined, maxLength: number = 50): string {
  if (!text) return '';
  return text.length > maxLength ? `${text.slice(0, maxLength)}...` : text;
}
