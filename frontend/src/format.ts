import type { MatchStatus } from './api/types'

export const STATUS_LABELS: Record<MatchStatus | 'RESOLVED', string> = {
  MATCHED: 'Agrees',
  DIFF: 'Differs',
  LEDGER_ONLY: 'Ledger only',
  STATEMENT_ONLY: 'Statement only',
  RESOLVED: 'Resolved',
}

export const FIELD_LABELS: Record<string, string> = {
  occurred_at: 'Time',
  instrument: 'Instrument',
  side: 'Side',
  quantity: 'Quantity',
  price: 'Price',
  amount: 'Amount',
  status: 'Status',
}

export function fieldLabel(field: string): string {
  return FIELD_LABELS[field] ?? field
}

/** Files carry UTC; showing local time would only invite confusion. */
export function formatTimestamp(value: string): string {
  const date = new Date(value)
  return date.toISOString().replace('T', ' ').slice(0, 16) + ' UTC'
}

export function formatDateTimeShort(value: string): string {
  return new Date(value).toISOString().replace('T', ' ').slice(0, 16)
}
