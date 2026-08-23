import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '../api/client'
import type { Match, Transaction } from '../api/types'
import { Button, Empty, Modal, Notice } from './ui'
import { formatTimestamp } from '../format'

/**
 * Opened from a row nothing matched. Either pick its counterpart from the
 * other side by hand, or accept that it has none. Both decisions are final.
 */
export function ResolveDialog({
  match,
  onClose,
  onResolved,
}: {
  match: Match
  onClose: () => void
  onResolved: () => void
}) {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)

  const row = (match.ledger ?? match.statement)!
  const onLedgerSide = match.ledger !== null
  const otherSide = onLedgerSide ? 'STATEMENT' : 'LEDGER'

  const candidates = useQuery({
    queryKey: ['candidates', match.run_id, otherSide, search],
    queryFn: () =>
      api.listCandidates(otherSide, search || undefined, match.run_id),
  })

  const finish = () => {
    queryClient.invalidateQueries()
    onResolved()
  }

  const pair = useMutation({
    mutationFn: (candidate: Transaction) =>
      onLedgerSide
        ? api.manualMatch(row.id, candidate.id, note)
        : api.manualMatch(candidate.id, row.id, note),
    onSuccess: finish,
    onError: (failure: Error) => setError(failure.message),
  })

  const noPair = useMutation({
    mutationFn: () => api.acceptNoPair(row.id, note),
    onSuccess: finish,
    onError: (failure: Error) => setError(failure.message),
  })

  const busy = pair.isPending || noPair.isPending

  return (
    <Modal title={`Resolve ${row.reference}`} onClose={onClose} wide>
      <div className="space-y-4">
        <div className="rounded-md bg-slate-50 p-3 text-sm">
          <span className="font-medium">
            {onLedgerSide ? 'Ledger' : 'Statement'} {row.reference}
          </span>
          <span className="ml-2 font-mono text-xs text-slate-600">
            {formatTimestamp(row.occurred_at)} · {row.instrument} · {row.side} ·{' '}
            {row.quantity} @ {row.price} = {row.amount}
          </span>
        </div>

        {error && <Notice tone="error">{error}</Notice>}

        <label className="block text-sm">
          <span className="mb-1 block font-medium text-slate-700">
            Note (why you decided this)
          </span>
          <input
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder="e.g. same trade, booked under a different reference"
            className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
          />
        </label>

        <div className="rounded-md border border-slate-200">
          <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-3 py-2">
            <h3 className="text-sm font-semibold text-slate-800">
              Unmatched {otherSide.toLowerCase()} rows
            </h3>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search reference or instrument"
              className="w-64 rounded-md border border-slate-300 px-2 py-1 text-sm"
            />
          </div>
          <div className="max-h-64 overflow-y-auto">
            {candidates.data?.length === 0 && (
              <Empty>Nothing unmatched on that side.</Empty>
            )}
            <table className="w-full text-sm">
              <tbody className="divide-y divide-slate-100">
                {(candidates.data ?? []).map((candidate) => (
                  <tr key={candidate.id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-medium">{candidate.reference}</td>
                    <td className="px-3 py-2 font-mono text-xs text-slate-600">
                      {formatTimestamp(candidate.occurred_at)}
                    </td>
                    <td className="px-3 py-2 text-slate-600">{candidate.instrument}</td>
                    <td className="px-3 py-2 text-slate-600">{candidate.side}</td>
                    <td className="px-3 py-2 text-right font-mono text-xs">
                      {candidate.amount}
                    </td>
                    <td className="px-3 py-2 text-right">
                      <Button
                        variant="secondary"
                        disabled={busy}
                        onClick={() => pair.mutate(candidate)}
                      >
                        Pair
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-slate-200 pt-3">
          <p className="text-xs text-slate-500">
            Whatever you choose is permanent — later runs leave these rows alone.
          </p>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => noPair.mutate()}
          >
            It has no pair
          </Button>
        </div>
      </div>
    </Modal>
  )
}
