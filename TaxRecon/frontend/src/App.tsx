import { Link, Outlet } from "react-router-dom";
import ThemeToggle from "./components/ThemeToggle";

const REPO_TREE =
  "https://github.com/JatinKumarSharma/Agentic_AI_Projects/tree/main/TaxRecon";
const REPO_BLOB =
  "https://github.com/JatinKumarSharma/Agentic_AI_Projects/blob/main/TaxRecon";

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-rule bg-surface">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Link to="/" className="text-lg font-semibold tracking-tight">
            TaxRecon
          </Link>
          <nav aria-label="Site" className="flex items-center gap-3 text-sm sm:gap-5">
            <a
              href="/#how-it-works"
              className="hidden text-ink-2 hover:text-ink md:inline"
            >
              How it works
            </a>
            <a
              href="/#measured-results"
              className="hidden text-ink-2 hover:text-ink md:inline"
            >
              Measured results
            </a>
            <a href={REPO_TREE} className="text-ink-2 hover:text-ink">
              GitHub
            </a>
            <ThemeToggle />
            <Link
              to="/demo"
              className="rounded-control bg-accent px-3 py-1.5 text-sm font-medium text-accent-on hover:bg-accent-down"
            >
              Open the live demo
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4">
        <Outlet />
      </main>
      <footer className="border-t border-rule py-6 text-xs text-ink-3">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-2 px-4">
          <p>TaxRecon · deterministic GST reconciliation · pre-alpha</p>
          <p className="flex gap-4">
            <a className="hover:text-ink" href={`${REPO_TREE}/docs`}>
              Docs
            </a>
            <a className="hover:text-ink" href={`${REPO_BLOB}/LICENSE`}>
              Apache-2.0 licence
            </a>
            <a className="hover:text-ink" href={`${REPO_BLOB}/SECURITY.md`}>
              Security
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
}
