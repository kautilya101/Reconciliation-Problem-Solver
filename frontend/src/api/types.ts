export type MatchStatus =
  | 'MATCHED'
  | 'DIFF'
  | 'LEDGER_ONLY'
  | 'STATEMENT_ONLY'

export interface Source {
  code: string
  name: string
}

export interface Transaction {
  id: number
  source_code: string
  reference: string
  occurred_at: string
  instrument: string
  side: string
  /** Amounts arrive as strings so no digits are lost to a float. */
  quantity: string
  price: string
  amount: string
  status: string
  version: number
  updated_at: string
}

export interface FieldDiff {
  field: string
  ledger_value: string
  statement_value: string
  delta: string | null
  within_tolerance: boolean
}

export interface Match {
  id: number
  run_id: number
  status: MatchStatus
  note: string | null
  ledger: Transaction | null
  statement: Transaction | null
  differences: FieldDiff[]
}

export interface Run {
  id: number
  started_at: string
  finished_at: string | null
  matched_count: number
  diff_count: number
  ledger_only_count: number
  statement_only_count: number
  cancelled_excluded: number
  resolved_excluded: number
}

export interface UploadedFile {
  id: number
  source_code: string
  filename: string
  uploaded_at: string
  row_count: number
  rows_created: number
  rows_updated: number
  rows_unchanged: number
}

export interface UploadResult {
  duplicate: boolean
  message: string
  created: number
  updated: number
  unchanged: number
  changed_references: string[]
  file: UploadedFile
}

export interface TransactionVersion {
  version: number
  occurred_at: string
  instrument: string
  side: string
  quantity: string
  price: string
  amount: string
  status: string
  recorded_at: string
  changed_fields: string[]
  file_id: number | null
}

export interface History {
  transaction: Transaction
  versions: TransactionVersion[]
}

export interface Resolution {
  id: number
  kind: 'MANUAL_MATCH' | 'NO_PAIR'
  note: string | null
  resolved_by: string
  created_at: string
  ledger: Transaction | null
  statement: Transaction | null
}
