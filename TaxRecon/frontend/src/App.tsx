import { Outlet } from "react-router-dom";

export default function App() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <a href="/" className="text-lg font-semibold tracking-tight">
            TaxRecon
          </a>
          <nav className="text-sm text-slate-600">
            <span>GST ITC reconciliation</span>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 py-6 text-center text-xs text-slate-500">
        TaxRecon · deterministic GST reconciliation · pre-alpha
      </footer>
    </div>
  );
}
