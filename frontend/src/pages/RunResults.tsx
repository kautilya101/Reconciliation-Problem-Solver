import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'

import { api } from '../api/client'
import type { Match, MatchStatus, Resolution } from '../api/types'
import { MatchDetail } from '../components/MatchDetail'
import { ResolveDialog } from '../components/ResolveDialog'
import { Button, Card, Empty, Notice, StatusBadge } from '../components/ui'
import { fieldLabel, formatTimestamp } from '../format'

type Tab = MatchStatus | 'ALL' | 'RESOLVED'

const TABS: { key: Tab; label: string }[] = [
  { key: 'DIFF', label: 'Differs' },
  { key: 'LEDGER_ONLY', label: 'Ledger only' },
  { key: 'STATEMENT_ONLY', label: 'Statement only' },
  { key: 'MATCHED', label: 'Agrees' },
  { key: 'ALL', label: 'Everything' },
  { key: 'RESOLVED', label: 'Resolved by hand' },
]

export function RunResults() {
  const runId = Number(useParams().runId)
  const [tab, setTab] = useState<Tab>('DIFF')
  const [detail, setDetail] = useState<Match | null>(null)
  const [resolving, setResolving] = useState<Match | null>(null)

  const run = useQuery({ queryKey: ['run', runId], queryFn: () => api.getRun(runId) })
  const matches = useQuery({
    queryKey: ['matches', runId, tab],
    queryFn: () =>
      api.listMatches(runId, tab === 'ALL' || tab === 'RESOLVED' ? undefined : tab),
    enabled: tab !== 'RESOLVED',
  })
  const resolutions = useQuery({
    queryKey: ['resolutions'],
    queryFn: api.listResolutions,
    enabled: tab === 'RESOLVED',
  })

  const counts: Partial<Record<Tab, number>> = run.data
    ? {
        MATCHED: run.data.matched_count,
        DIFF: run.data.diff_count,
        LEDGER_ONLY: run.data.ledger_only_count,
        STATEMENT_ONLY: run.data.statement_only_count,
        ALL:
          run.data.matched_count +
          run.data.diff_count +
          run.data.ledger_only_count +
          run.data.statement_only_count,
      }
    : {}

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Run #{runId}</h1>
          {run.data && (
            <p className="text-sm text-slate-500">
              {formatTimestamp(run.data.started_at)} · {run.data.cancelled_excluded}{' '}
              cancelled row(s) skipped · {run.data.resolved_excluded} already resolved
            </p>
          )}
        </div>
        <Link to="/" className="text-sm font-medium text-slate-700 underline">
          Back to runs
        </Link>
      </div>

      <nav className="flex flex-wrap gap-1">
        {TABS.map(({ key, label }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium ${
              tab === key
                ? 'bg-slate-900 text-white'
                : 'bg-white text-slate-700 ring-1 ring-slate-200 ring-inset hover:bg-slate-50'
            }`}
          >
            {label}
            {counts[key] !== undefined && (
              <span className="ml-1.5 tabular-nums opacity-70">{counts[key]}</span>
            )}
          </button>
        ))}
      </nav>

      {matches.error && <Notice tone="error">{matches.error.message}</Notice>}

      <Card>
        {tab === 'RESOLVED' ? (
          <ResolutionsTable resolutions={resolutions.data ?? []} />
        ) : (
          <MatchesTable
            matches={matches.data ?? []}
            loading={matches.isPending}
            onInspect={setDetail}
            onResolve={setResolving}
          />
        )}
      </Card>

      {detail && <MatchDetail match={detail} onClose={() => setDetail(null)} />}
      {resolving && (
        <ResolveDialog
          match={resolving}
          onClose={() => setResolving(null)}
          onResolved={() => setResolving(null)}
        />
      )}
    </div>
  )
}

function MatchesTable({
  matches,
  loading,
  onInspect,
  onResolve,
}: {
  matches: Match[]
  loading: boolean
  onInspect: (match: Match) => void
  onResolve: (match: Match) => void
}) {
  if (loading) return <Empty>Loading...</Empty>
  if (matches.length === 0) return <Empty>Nothing in this group.</Empty>

  return (
    <table className="w-full text-sm">
      <thead className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
        <tr>
          <th className="px-4 py-2 font-medium">Status</th>
          <th className="px-4 py-2 font-medium">Reference</th>
          <th className="px-4 py-2 font-medium">Time</th>
          <th className="px-4 py-2 font-medium">Instrument</th>
          <th className="px-4 py-2 font-medium">Side</th>
          <th className="px-4 py-2 text-right font-medium">Ledger amount</th>
          <th className="px-4 py-2 text-right font-medium">Statement amount</th>
          <th className="px-4 py-2 font-medium">What differs</th>
          <th className="px-4 py-2" />
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {matches.map((match) => {
          const row = match.ledger ?? match.statement!
          const breaks = match.differences.filter((d) => !d.within_tolerance)
          const unmatched =
            match.status === 'LEDGER_ONLY' || match.status === 'STATEMENT_ONLY'
          return (
            <tr key={match.id} className="hover:bg-slate-50">
              <td className="px-4 py-2">
                <StatusBadge status={match.status} />
              </td>
              <td className="px-4 py-2 font-medium">{row.reference}</td>
              <td className="px-4 py-2 font-mono text-xs text-slate-600">
                {formatTimestamp(row.occurred_at)}
              </td>
              <td className="px-4 py-2 text-slate-600">{row.instrument}</td>
              <td className="px-4 py-2 text-slate-600">{row.side}</td>
              <td className="px-4 py-2 text-right font-mono text-xs">
                {match.ledger?.amount ?? '—'}
              </td>
              <td className="px-4 py-2 text-right font-mono text-xs">
                {match.statement?.amount ?? '—'}
              </td>
              <td className="px-4 py-2 text-xs">
                {breaks.length > 0 && (
                  <span className="text-rose-700">
                    {breaks.map((d) => fieldLabel(d.field)).join(', ')}
                  </span>
                )}
                {breaks.length === 0 && match.note && (
                  <span className="text-slate-500">{match.note}</span>
                )}
                {breaks.length === 0 && !match.note && match.differences.length > 0 && (
                  <span className="text-slate-400">drift within tolerance</span>
                )}
              </td>
              <td className="px-4 py-2">
                <div className="flex justify-end gap-2">
                  <Button variant="secondary" onClick={() => onInspect(match)}>
                    Inspect
                  </Button>
                  {unmatched && (
                    <Button onClick={() => onResolve(match)}>Resolve</Button>
                  )}
                </div>
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function ResolutionsTable({ resolutions }: { resolutions: Resolution[] }) {
  if (resolutions.length === 0) {
    return <Empty>Nobody has resolved anything by hand yet.</Empty>
  }

  return (
    <table className="w-full text-sm">
      <thead className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
        <tr>
          <th className="px-4 py-2 font-medium">Decision</th>
          <th className="px-4 py-2 font-medium">Ledger</th>
          <th className="px-4 py-2 font-medium">Statement</th>
          <th className="px-4 py-2 font-medium">Note</th>
          <th className="px-4 py-2 font-medium">When</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {resolutions.map((resolution) => (
          <tr key={resolution.id}>
            <td className="px-4 py-2">
              <StatusBadge status="RESOLVED" />
              <span className="ml-2 text-xs text-slate-600">
                {resolution.kind === 'MANUAL_MATCH' ? 'paired by hand' : 'has no pair'}
              </span>
            </td>
            <td className="px-4 py-2 font-medium">
              {resolution.ledger?.reference ?? '—'}
            </td>
            <td className="px-4 py-2 font-medium">
              {resolution.statement?.reference ?? '—'}
            </td>
            <td className="px-4 py-2 text-slate-600">{resolution.note ?? '—'}</td>
            <td className="px-4 py-2 font-mono text-xs text-slate-500">
              {formatTimestamp(resolution.created_at)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
