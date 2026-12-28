import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { formatPaise, formatPeriod } from "../lib/format";
import { demoReset, demoRun, demoState } from "../lib/demoApi";
import type { DemoException, DemoState } from "../lib/demoApi";

/* The /demo workspace (plan 05 §12.1, P6b-03): tour, KPIs, bucket tabs,
   exception cards, honest AI-diagnosis slot, reset. All data comes from
   GET /api/v1/demo/state; nothing on this page is hardcoded. */

const TOUR: readonly { title: string; does: string }[] = [
  {
    title: "This is a synthetic workspace",
    does: "Every GSTIN, supplier and amount here is invented. The engine ran on it exactly as it would on your books.",
  },
  {
    title: "Pick a bucket",
    does: "Lines land in exactly one bucket — matched, matched with difference, open, missing, ambiguous or reverse charge. Nothing is silently dropped.",
  },
  {
    title: "Open an exception",
    does: "Each card carries a deterministic root-cause label with the evidence rows that prove it.",
  },
  {
    title: "See the evidence",
    does: "The detail view shows your books' line against the 2B line, head by head, in paise.",
  },
  {
    title: "AI diagnosis & actions",
    does: "When the agent layer ships, one button runs a live diagnosis within a daily allowance. Today the deterministic labels do the work.",
  },
];

const BUCKET_TONE: Record<string, { dot: string; chip: string }> = {
  matched: { dot: "bg-ok", chip: "text-ok border-ok" },
  matched_with_diff: { dot: "bg-warn", chip: "text-warn border-warn" },
  open: { dot: "bg-bad", chip: "text-bad border-bad" },
  missing: { dot: "bg-missing", chip: "text-missing border-missing" },
  ambiguous: { dot: "bg-ambiguous", chip: "text-ambiguous border-ambiguous" },
  rcm: { dot: "bg-ambiguous", chip: "text-ambiguous border-ambiguous" },
};

const FALLBACK_TONE = { dot: "bg-ambiguous", chip: "text-ambiguous border-ambiguous" };

const LABEL_TITLES: Record<string, string> = {
  supplier_not_filed: "Supplier has not filed",
  timing_late_filing: "Timing — late filing",
  value_or_rate_difference: "Value or rate difference",
  one_sided_credit_note: "One-sided credit note",
  duplicate_entry: "Duplicate entry",
  rcm_entry: "Reverse-charge entry",
  blocked_credit_s17_5: "Blocked credit, s. 17(5)",
  amendment_not_paired: "Amendment not paired",
  invoice_number_format_variant: "Invoice-number format variant",
  invoice_number_shortened: "Invoice number shortened",
  supplier_gstin_mismatch: "Supplier GSTIN mismatch",
  insufficient_evidence: "Insufficient evidence",
};

const ACTION_TITLES: Record<string, string> = {
  claim: "Claim",
  defer: "Defer and chase",
  chase_supplier: "Chase supplier",
  reject_in_ims: "Reject in IMS",
  reverse_claim: "Reverse claim",
  do_not_claim: "Do not claim",
  manual_review: "Manual review",
};

function money(paise: number): string {
  return formatPaise(paise);
}

function periodArg(period: string): string {
  return period.replace("-", "");
}

function Kpi({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-card border border-rule bg-surface p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-ink-3">{label}</p>
      <p className={`mt-1 font-mono text-xl font-semibold ${tone ?? "text-ink"}`}>{value}</p>
    </div>
  );
}

function ExceptionCard({ ex }: { ex: DemoException }) {
  const tone = BUCKET_TONE[ex.bucket] ?? FALLBACK_TONE;
  const p = ex.primary;
  return (
    <Link
      to={`/demo/exceptions/${ex.id}`}
      className="block rounded-card border border-rule bg-surface p-4 transition-colors hover:border-accent"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className={`inline-flex items-center gap-1.5 rounded-control border px-2 py-0.5 text-xs font-medium ${tone.chip}`}>
          <span className={`h-1.5 w-1.5 rounded-full ${tone.dot}`} aria-hidden />
          {ex.bucket.replace(/_/g, " ")}
        </span>
        {ex.tier !== null && (
          <span className="rounded-control border border-rule px-2 py-0.5 font-mono text-xs text-ink-2">
            {ex.tier}
          </span>
        )}
        {ex.label !== null && (
          <span className="rounded-control bg-paper px-2 py-0.5 text-xs font-medium text-ink-2">
            {LABEL_TITLES[ex.label] ?? ex.label}
          </span>
        )}
      </div>
      <p className="mt-3 font-medium text-ink">
        {p.party_name ?? p.gstin}
      </p>
      <p className="mt-0.5 font-mono text-sm text-ink-2">
        {p.invoice_no} · {p.invoice_date} · {money(p.total_paise)}
      </p>
      {ex.label_note !== null && (
        <p className="mt-2 text-sm text-ink-2">{ex.label_note}</p>
      )}
      <p className="mt-3 text-sm font-medium text-accent">
        {ACTION_TITLES[ex.recommended_action] ?? ex.recommended_action}
        <span aria-hidden> →</span>
      </p>
    </Link>
  );
}

export default function Demo() {
  const [state, setState] = useState<DemoState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"reset" | "run" | null>(null);
  const [bucket, setBucket] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [tourStep, setTourStep] = useState(0);
  const [tourOpen, setTourOpen] = useState(true);

  const load = useCallback((period?: string) => {
    demoState(period)
      .then((s) => {
        setState(s);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const exceptions = useMemo(() => {
    if (!state) return [];
    const q = search.trim().toLowerCase();
    return state.exceptions.filter((ex) => {
      if (bucket !== "all" && ex.bucket !== bucket) return false;
      if (q === "") return true;
      const hay = `${ex.primary.invoice_no} ${ex.primary.party_name ?? ""} ${ex.primary.gstin} ${ex.label ?? ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [state, bucket, search]);

  function doAction(action: "reset" | "run") {
    setBusy(action);
    (action === "reset" ? demoReset() : demoRun())
      .then((s) => {
        setState(s);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setBusy(null));
  }

  if (error !== null) {
    return (
      <section className="max-w-[62ch] py-12 lg:py-16">
        <h1 className="text-3xl font-bold tracking-tight">Demo workspace</h1>
        <p className="mt-4 text-ink-2">
          The demo backend is not reachable right now: {error}
        </p>
        <button
          type="button"
          onClick={() => load()}
          className="mt-6 rounded-control bg-accent px-4 py-2 text-sm font-medium text-accent-on hover:bg-accent-down"
        >
          Try again
        </button>
      </section>
    );
  }

  if (state === null) {
    return (
      <section className="py-12 lg:py-16">
        <p className="text-ink-2">Loading the demo workspace…</p>
      </section>
    );
  }

  const k = state.kpis;
  const step = TOUR[tourStep];

  return (
    <>
      {/* Demo badge */}
      <div className="flex flex-wrap items-center justify-between gap-3 py-3">
        <span className="inline-flex items-center gap-2 rounded-control border border-warn px-3 py-1 text-xs font-medium text-warn">
          <span className="h-1.5 w-1.5 rounded-full bg-warn" aria-hidden />
          Demo data — synthetic, nothing real
        </span>
        <div className="flex items-center gap-1.5" role="group" aria-label="Period">
          {state.periods.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => load(p)}
              aria-pressed={state.period === p}
              className={`rounded-control border px-3 py-1 font-mono text-sm ${
                state.period === p
                  ? "border-accent bg-accent text-accent-on"
                  : "border-rule text-ink-2 hover:border-accent"
              }`}
            >
              {formatPeriod(periodArg(p))}
            </button>
          ))}
        </div>
      </div>

      {/* Guided tour */}
      {tourOpen && step && (
        <div className="rounded-card border border-rule bg-surface p-4 sm:p-5" aria-label="Guided tour">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
                Step {tourStep + 1} of {TOUR.length}
              </p>
              <h2 className="mt-1 font-semibold text-ink">{step.title}</h2>
              <p className="mt-1 max-w-[70ch] text-sm text-ink-2">{step.does}</p>
            </div>
            <button
              type="button"
              onClick={() => setTourOpen(false)}
              className="rounded-control border border-rule px-2 py-1 text-xs text-ink-2 hover:border-accent"
            >
              Dismiss
            </button>
          </div>
          <div className="mt-3 flex items-center justify-between">
            <div className="flex gap-1.5" aria-hidden>
              {TOUR.map((_, i) => (
                <span
                  key={i}
                  className={`h-1.5 w-6 rounded-full ${i <= tourStep ? "bg-accent" : "bg-rule"}`}
                />
              ))}
            </div>
            <div className="flex gap-2">
              {tourStep > 0 && (
                <button
                  type="button"
                  onClick={() => setTourStep((s) => s - 1)}
                  className="rounded-control border border-rule px-3 py-1 text-sm text-ink-2 hover:border-accent"
                >
                  Back
                </button>
              )}
              {tourStep < TOUR.length - 1 ? (
                <button
                  type="button"
                  onClick={() => setTourStep((s) => s + 1)}
                  className="rounded-control bg-accent px-3 py-1 text-sm font-medium text-accent-on hover:bg-accent-down"
                >
                  Next
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setTourOpen(false)}
                  className="rounded-control bg-accent px-3 py-1 text-sm font-medium text-accent-on hover:bg-accent-down"
                >
                  Done
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* KPIs */}
      <section aria-labelledby="kpi-heading" className="py-6">
        <h2 id="kpi-heading" className="sr-only">Period overview</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <Kpi label="Books lines" value={k.register_lines.toLocaleString("en-IN")} />
          <Kpi label="2B lines" value={k.gstr2b_lines.toLocaleString("en-IN")} />
          <Kpi label="Matched" value={k.matched.toLocaleString("en-IN")} tone="text-ok" />
          <Kpi label="With diff" value={k.matched_with_diff.toLocaleString("en-IN")} tone="text-warn" />
          <Kpi label="Open" value={k.open.toLocaleString("en-IN")} tone="text-bad" />
          <Kpi label="Missing" value={k.missing.toLocaleString("en-IN")} tone="text-missing" />
          <Kpi label="Ambiguous" value={k.ambiguous.toLocaleString("en-IN")} tone="text-ambiguous" />
          <Kpi label="RCM" value={k.rcm.toLocaleString("en-IN")} />
          <div className="col-span-2 rounded-card border border-rule bg-surface p-4 sm:col-span-1 lg:col-span-2">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
              Eligible ITC (head-wise lower)
            </p>
            <p className="mt-1 font-mono text-xl font-semibold text-ink">
              {money(k.eligible_itc_paise)}
            </p>
          </div>
        </div>
        <p className="mt-3 text-xs text-ink-3">
          Counts are engine line outcomes across both sides: a matched invoice shows once in books and once on 2B.
          {state.run !== null && (
            <>
              {" "}Run {state.run.id} · engine {state.run.engine_version} · rules {state.run.rules_version}
            </>
          )}
        </p>
      </section>

      {/* Buckets, search, exception cards */}
      <section aria-labelledby="exceptions-heading" className="py-2">
        <h2 id="exceptions-heading" className="sr-only">Exceptions</h2>
        <div className="flex flex-wrap items-center gap-2">
          {state.buckets.map((b) => (
            <button
              key={b.key}
              type="button"
              onClick={() => setBucket(bucket === b.key ? "all" : b.key)}
              aria-pressed={bucket === b.key}
              className={`rounded-control border px-3 py-1.5 text-sm ${
                bucket === b.key
                  ? "border-accent bg-accent text-accent-on"
                  : "border-rule text-ink-2 hover:border-accent"
              }`}
            >
              {b.label}
              <span className="ml-1.5 font-mono text-xs">{b.count}</span>
            </button>
          ))}
          <label className="ml-auto">
            <span className="sr-only">Search exceptions</span>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search invoice, supplier, GSTIN…"
              className="w-56 rounded-control border border-rule bg-surface px-3 py-1.5 text-sm text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none"
            />
          </label>
        </div>

        {exceptions.length === 0 ? (
          <p className="mt-6 text-ink-2">
            No exceptions here — every line in this view is a clean match.
          </p>
        ) : (
          <ul className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {exceptions.map((ex) => (
              <li key={ex.id}>
                <ExceptionCard ex={ex} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* AI diagnosis + workspace actions */}
      <section aria-labelledby="diagnosis-heading" className="py-10">
        <h2 id="diagnosis-heading" className="text-lg font-semibold tracking-tight">
          AI diagnosis
        </h2>
        <p className="mt-2 max-w-[70ch] text-sm text-ink-2">{state.diagnosis.reason}</p>
        <button
          type="button"
          disabled
          aria-disabled
          title={state.diagnosis.reason}
          className="mt-4 cursor-not-allowed rounded-control bg-accent px-4 py-2 text-sm font-medium text-accent-on opacity-50"
        >
          Run AI diagnosis
        </button>
        <p className="mt-2 text-xs text-ink-3">
          Provider: {state.diagnosis.provider} (key on the hosted demo only) · allowance:{" "}
          {state.diagnosis.allowance}. Nothing is sent anywhere from this page.
        </p>

        <div className="mt-8 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => doAction("run")}
            disabled={busy !== null}
            className="rounded-control border border-accent px-4 py-2 text-sm font-medium text-accent hover:bg-accent hover:text-accent-on disabled:opacity-50"
          >
            {busy === "run" ? "Running…" : "Run matching again"}
          </button>
          <button
            type="button"
            onClick={() => doAction("reset")}
            disabled={busy !== null}
            className="rounded-control border border-rule px-4 py-2 text-sm font-medium text-ink-2 hover:border-accent hover:text-accent disabled:opacity-50"
          >
            {busy === "reset" ? "Resetting…" : "Reset demo"}
          </button>
          <Link
            to="/"
            className="rounded-control border border-transparent px-4 py-2 text-sm font-medium text-ink-3 hover:text-accent"
          >
            Back to home
          </Link>
        </div>
      </section>
    </>
  );
}
