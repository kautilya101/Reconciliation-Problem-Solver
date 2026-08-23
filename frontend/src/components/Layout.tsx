import { Link, Outlet } from 'react-router-dom'

export function Layout() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-baseline gap-3 px-4 py-4">
          <Link to="/" className="text-lg font-semibold text-slate-900">
            Reconciliation
          </Link>
          <span className="text-sm text-slate-500">ledger vs. statement</span>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
