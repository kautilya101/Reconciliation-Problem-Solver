import type { ButtonHTMLAttributes, ReactNode } from 'react'
import type { MatchStatus } from '../api/types'
import { STATUS_LABELS } from '../format'

const STATUS_STYLES: Record<MatchStatus | 'RESOLVED', string> = {
  MATCHED: 'bg-emerald-100 text-emerald-800 ring-emerald-200',
  DIFF: 'bg-rose-100 text-rose-800 ring-rose-200',
  LEDGER_ONLY: 'bg-amber-100 text-amber-800 ring-amber-200',
  STATEMENT_ONLY: 'bg-sky-100 text-sky-800 ring-sky-200',
  RESOLVED: 'bg-slate-200 text-slate-700 ring-slate-300',
}

export function StatusBadge({ status }: { status: MatchStatus | 'RESOLVED' }) {
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_STYLES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost'
}

const BUTTON_STYLES = {
  primary: 'bg-slate-900 text-white hover:bg-slate-700',
  secondary:
    'bg-white text-slate-800 ring-1 ring-slate-300 ring-inset hover:bg-slate-50',
  ghost: 'text-slate-600 hover:bg-slate-100',
}

export function Button({ variant = 'primary', className = '', ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      className={`inline-flex items-center justify-center rounded-md px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON_STYLES[variant]} ${className}`}
    />
  )
}

export function Card({
  title,
  description,
  actions,
  children,
}: {
  title?: string
  description?: string
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white shadow-sm">
      {(title || actions) && (
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-4 py-3">
          <div>
            {title && <h2 className="font-semibold text-slate-900">{title}</h2>}
            {description && (
              <p className="mt-0.5 text-sm text-slate-500">{description}</p>
            )}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="px-4 py-8 text-center text-sm text-slate-500">{children}</p>
}

export function Notice({
  tone,
  children,
}: {
  tone: 'info' | 'error'
  children: ReactNode
}) {
  const styles =
    tone === 'error'
      ? 'bg-rose-50 text-rose-800 ring-rose-200'
      : 'bg-slate-50 text-slate-700 ring-slate-200'
  return (
    <p className={`rounded-md px-3 py-2 text-sm ring-1 ring-inset ${styles}`}>
      {children}
    </p>
  )
}

export function Modal({
  title,
  onClose,
  children,
  wide,
}: {
  title: string
  onClose: () => void
  children: ReactNode
  wide?: boolean
}) {
  return (
    <div className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4 sm:p-8">
      <div
        className={`w-full rounded-lg bg-white shadow-xl ${wide ? 'max-w-4xl' : 'max-w-2xl'}`}
      >
        <header className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h2 className="font-semibold text-slate-900">{title}</h2>
          <Button variant="ghost" onClick={onClose} aria-label="Close">
            Close
          </Button>
        </header>
        <div className="p-4">{children}</div>
      </div>
    </div>
  )
}
