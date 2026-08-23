import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'

import { api } from '../api/client'
import type { UploadResult } from '../api/types'
import { Button, Card, Empty, Notice } from '../components/ui'
import { formatTimestamp } from '../format'

export function Dashboard() {
  return (
    <div className="space-y-6">
      <UploadPanel />
      <RunsPanel />
      <FilesPanel />
    </div>
  )
}

function UploadPanel() {
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [sourceCode, setSourceCode] = useState('LEDGER')
  const [result, setResult] = useState<UploadResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  const sources = useQuery({ queryKey: ['sources'], queryFn: api.listSources })

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadFile(sourceCode, file),
    onSuccess: (uploaded) => {
      setResult(uploaded)
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['files'] })
    },
    onError: (uploadError: Error) => {
      setResult(null)
      setError(uploadError.message)
    },
    onSettled: () => {
      if (inputRef.current) inputRef.current.value = ''
    },
  })

  return (
    <Card
      title="Load a file"
      description="A file that has been sent before is recognised and ignored. A file that corrects earlier values updates them and keeps the old ones."
    >
      <div className="flex flex-wrap items-end gap-3 p-4">
        <label className="text-sm">
          <span className="mb-1 block font-medium text-slate-700">Source</span>
          <select
            value={sourceCode}
            onChange={(event) => setSourceCode(event.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm"
          >
            {(sources.data ?? []).map((source) => (
              <option key={source.code} value={source.code}>
                {source.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium text-slate-700">CSV file</span>
          <input
            ref={inputRef}
            type="file"
            accept=".csv,text/csv"
            disabled={upload.isPending}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) upload.mutate(file)
            }}
            className="text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-900 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-white hover:file:bg-slate-700"
          />
        </label>
      </div>

      {(result || error) && (
        <div className="px-4 pb-4">
          {error && <Notice tone="error">{error}</Notice>}
          {result && (
            <Notice tone="info">
              <span className="font-medium">
                {result.duplicate ? 'Already seen. ' : `${result.file.filename}: `}
              </span>
              {result.message}
              {result.changed_references.length > 0 && (
                <> Corrected: {result.changed_references.join(', ')}.</>
              )}
            </Notice>
          )}
        </div>
      )}
    </Card>
  )
}

function RunsPanel() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const runs = useQuery({ queryKey: ['runs'], queryFn: api.listRuns })

  const startRun = useMutation({
    mutationFn: api.startRun,
    onSuccess: (run) => {
      queryClient.invalidateQueries({ queryKey: ['runs'] })
      navigate(`/runs/${run.id}`)
    },
  })

  return (
    <Card
      title="Runs"
      description="A run compares everything currently open on both sides."
      actions={
        <Button onClick={() => startRun.mutate()} disabled={startRun.isPending}>
          {startRun.isPending ? 'Running...' : 'Start a run'}
        </Button>
      }
    >
      {runs.data && runs.data.length === 0 && (
        <Empty>No runs yet. Load both files, then start one.</Empty>
      )}
      {runs.data && runs.data.length > 0 && (
        <table className="w-full text-sm">
          <thead className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2 font-medium">Run</th>
              <th className="px-4 py-2 font-medium">Started</th>
              <th className="px-4 py-2 text-right font-medium">Agrees</th>
              <th className="px-4 py-2 text-right font-medium">Differs</th>
              <th className="px-4 py-2 text-right font-medium">Ledger only</th>
              <th className="px-4 py-2 text-right font-medium">Statement only</th>
              <th className="px-4 py-2 text-right font-medium">Skipped</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.data.map((run) => (
              <tr key={run.id} className="hover:bg-slate-50">
                <td className="px-4 py-2 font-medium">#{run.id}</td>
                <td className="px-4 py-2 text-slate-600">
                  {formatTimestamp(run.started_at)}
                </td>
                <td className="px-4 py-2 text-right tabular-nums">
                  {run.matched_count}
                </td>
                <td className="px-4 py-2 text-right font-medium tabular-nums text-rose-700">
                  {run.diff_count}
                </td>
                <td className="px-4 py-2 text-right tabular-nums">
                  {run.ledger_only_count}
                </td>
                <td className="px-4 py-2 text-right tabular-nums">
                  {run.statement_only_count}
                </td>
                <td
                  className="px-4 py-2 text-right tabular-nums text-slate-500"
                  title={`${run.cancelled_excluded} cancelled, ${run.resolved_excluded} already resolved`}
                >
                  {run.cancelled_excluded + run.resolved_excluded}
                </td>
                <td className="px-4 py-2 text-right">
                  <Link
                    to={`/runs/${run.id}`}
                    className="text-sm font-medium text-slate-900 underline underline-offset-2"
                  >
                    Open
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  )
}

function FilesPanel() {
  const files = useQuery({ queryKey: ['files'], queryFn: api.listFiles })

  if (!files.data || files.data.length === 0) return null

  return (
    <Card title="Files loaded">
      <table className="w-full text-sm">
        <thead className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-4 py-2 font-medium">File</th>
            <th className="px-4 py-2 font-medium">Source</th>
            <th className="px-4 py-2 font-medium">Loaded</th>
            <th className="px-4 py-2 text-right font-medium">Rows</th>
            <th className="px-4 py-2 text-right font-medium">New</th>
            <th className="px-4 py-2 text-right font-medium">Corrected</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {files.data.map((file) => (
            <tr key={file.id}>
              <td className="px-4 py-2 font-mono text-xs">{file.filename}</td>
              <td className="px-4 py-2 text-slate-600">{file.source_code}</td>
              <td className="px-4 py-2 text-slate-600">
                {formatTimestamp(file.uploaded_at)}
              </td>
              <td className="px-4 py-2 text-right tabular-nums">{file.row_count}</td>
              <td className="px-4 py-2 text-right tabular-nums">{file.rows_created}</td>
              <td className="px-4 py-2 text-right tabular-nums">{file.rows_updated}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  )
}
