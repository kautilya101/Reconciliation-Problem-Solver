import { useQuery } from '@tanstack/react-query'

import { api } from '../api/client'
import type { FieldDiff, Match, Transaction } from '../api/types'
import { Modal, StatusBadge } from './ui'
import { fieldLabel, formatTimestamp } from '../format'

const ROWS: { field: keyof Transaction; label: string }[] = [
  { field: 'reference', label: 'Reference' },
  { field: 'occurred_at', label: 'Time' },
  { field: 'instrument', label: 'Instrument' },
  { field: 'side', label: 'Side' },
  { field: 'quantity', label: 'Quantity' },
  { field: 'price', label: 'Price' },
  { field: 'amount', label: 'Amount' },
  { field: 'status', label: 'Status' },
]

export function MatchDetail({
  match,
  onClose,
}: {
  match: Match
  onClose: () => void
}) {
  const byField = new Map(match.differences.map((d) => [d.field, d]))

  return (
    <Modal title={`Match #${match.id}`} onClose={onClose} wide>
      <div className="space-y-5">
        <div className="flex items-center gap-3">
          <StatusBadge status={match.status} />
          {match.note && <span className="text-sm text-slate-600">{match.note}</span>}
        </div>

        <table className="w-full text-sm">
          <thead className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="py-2 pr-4 font-medium">Field</th>
              <th className="py-2 pr-4 font-medium">Ledger</th>
              <th className="py-2 pr-4 font-medium">Statement</th>
              <th className="py-2 font-medium">Difference</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {ROWS.map(({ field, label }) => (
              <ComparisonRow
                key={field}
                label={label}
                difference={byField.get(field)}
                ledger={cell(match.ledger, field)}
                statement={cell(match.statement, field)}
              />
            ))}
          </tbody>
        </table>

        {match.differences.length === 0 && (
          <p className="text-sm text-slate-500">
            Every field is identical on both sides.
          </p>
        )}
        {match.differences.length > 0 &&
          match.differences.every((d) => d.within_tolerance) && (
            <p className="text-sm text-slate-500">
              The values below differ, but every gap is inside the tolerance for its
              field, so this pair counts as agreeing.
            </p>
          )}

        <div className="grid gap-4 sm:grid-cols-2">
          {match.ledger && <HistoryPanel label="Ledger" transaction={match.ledger} />}
          {match.statement && (
            <HistoryPanel label="Statement" transaction={match.statement} />
          )}
        </div>
      </div>
    </Modal>
  )
}

function cell(transaction: Transaction | null, field: keyof Transaction): string {
  if (!transaction) return '—'
  const value = transaction[field]
  if (field === 'occurred_at') return formatTimestamp(String(value))
  return String(value)
}

function ComparisonRow({
  label,
  ledger,
  statement,
  difference,
}: {
  label: string
  ledger: string
  statement: string
  difference?: FieldDiff
}) {
  const broken = difference && !difference.within_tolerance
  const tolerated = difference && difference.within_tolerance

  return (
    <tr className={broken ? 'bg-rose-50' : undefined}>
      <td className="py-2 pr-4 font-medium text-slate-700">{label}</td>
      <td className="py-2 pr-4 font-mono text-xs">{ledger}</td>
      <td className="py-2 pr-4 font-mono text-xs">{statement}</td>
      <td className="py-2 text-xs">
        {broken && (
          <span className="font-medium text-rose-700">
            {difference.delta ?? 'does not agree'}
          </span>
        )}
        {tolerated && (
          <span className="text-slate-500">
            {difference.delta} — within tolerance
          </span>
        )}
      </td>
    </tr>
  )
}

function HistoryPanel({
  label,
  transaction,
}: {
  label: string
  transaction: Transaction
}) {
  const history = useQuery({
    queryKey: ['history', transaction.id],
    queryFn: () => api.getHistory(transaction.id),
  })

  const versions = history.data?.versions ?? []

  return (
    <div className="rounded-md border border-slate-200 p-3">
      <h3 className="text-sm font-semibold text-slate-800">
        {label} history — {transaction.reference}
      </h3>
      {versions.length <= 1 ? (
        <p className="mt-1 text-xs text-slate-500">
          Only ever had one set of values.
        </p>
      ) : (
        <ol className="mt-2 space-y-2">
          {versions.map((version) => (
            <li key={version.version} className="text-xs">
              <div className="flex items-baseline gap-2">
                <span className="font-medium text-slate-700">v{version.version}</span>
                <span className="text-slate-500">
                  {formatTimestamp(version.recorded_at)}
                </span>
              </div>
              <div className="font-mono text-slate-600">
                {version.quantity} @ {version.price} = {version.amount}
              </div>
              {version.changed_fields.length > 0 && (
                <div className="text-slate-500">
                  changed: {version.changed_fields.map(fieldLabel).join(', ')}
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
