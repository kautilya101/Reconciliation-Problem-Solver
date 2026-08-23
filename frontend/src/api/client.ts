import type {
  History,
  Match,
  MatchStatus,
  Resolution,
  Run,
  Source,
  Transaction,
  UploadResult,
  UploadedFile,
} from './types'

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    throw new ApiError(await readError(response))
  }
  return response.json() as Promise<T>
}

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (typeof body.detail === 'string') return body.detail
    return JSON.stringify(body.detail)
  } catch {
    return `Request failed (${response.status})`
  }
}

function json(body: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

export const api = {
  listSources: () => request<Source[]>('/api/sources'),

  listFiles: () => request<UploadedFile[]>('/api/files'),

  uploadFile: (sourceCode: string, file: File) => {
    const form = new FormData()
    form.append('source_code', sourceCode)
    form.append('file', file)
    return request<UploadResult>('/api/files', { method: 'POST', body: form })
  },

  listRuns: () => request<Run[]>('/api/runs'),

  startRun: () => request<Run>('/api/runs', { method: 'POST' }),

  getRun: (runId: number) => request<Run>(`/api/runs/${runId}`),

  listMatches: (runId: number, status?: MatchStatus) => {
    const query = status ? `?status=${status}` : ''
    return request<Match[]>(`/api/runs/${runId}/matches${query}`)
  },

  getMatch: (matchId: number) => request<Match>(`/api/matches/${matchId}`),

  getHistory: (transactionId: number) =>
    request<History>(`/api/transactions/${transactionId}/history`),

  listCandidates: (sourceCode: string, search?: string, runId?: number) => {
    const params = new URLSearchParams({ source_code: sourceCode })
    if (search) params.set('search', search)
    if (runId !== undefined) params.set('run_id', String(runId))
    return request<Transaction[]>(`/api/transactions/candidates?${params}`)
  },

  listResolutions: () => request<Resolution[]>('/api/resolutions'),

  manualMatch: (
    ledgerTransactionId: number,
    statementTransactionId: number,
    note?: string,
  ) =>
    request<Resolution>(
      '/api/resolutions/manual-match',
      json({
        ledger_transaction_id: ledgerTransactionId,
        statement_transaction_id: statementTransactionId,
        note: note || null,
      }),
    ),

  acceptNoPair: (transactionId: number, note?: string) =>
    request<Resolution>(
      '/api/resolutions/no-pair',
      json({ transaction_id: transactionId, note: note || null }),
    ),
}
