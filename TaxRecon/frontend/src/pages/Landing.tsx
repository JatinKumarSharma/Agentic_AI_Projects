import { useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { evalReport } from "../data/evalReport";

const REPO_TREE =
  "https://github.com/JatinKumarSharma/Agentic_AI_Projects/tree/main/TaxRecon";
const REPO_BLOB =
  "https://github.com/JatinKumarSharma/Agentic_AI_Projects/blob/main/TaxRecon";

const pct = (v: number) =>
  `${(v * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}%`;
const count = (v: number) => v.toLocaleString("en-IN");

type Tone = "ok" | "warn" | "muted";

const TONE_DOT: Record<Tone, string> = {
  ok: "bg-ok",
  warn: "bg-warn",
  muted: "bg-ambiguous",
};

interface Stage {
  id: string;
  name: string;
  does: string;
  hard: string;
  status: string;
  tone: Tone;
}

const STAGES: readonly Stage[] = [
  {
    id: "ingest",
    name: "Ingest",
    does: "Reads your purchase register (Tally, Zoho or Busy exports), the GSTR-2B JSON or Excel download, and the IMS status export. Each file is kept byte-for-byte under its sha256 hash, so any run can be replayed.",
    hard: "Real exports are messy: title and total rows, several GSTINs in one file, rows sitting on the month boundary.",
    status: "Built in P1-02 and P1-04: snapshot store, register CSV/XLSX and GSTR-2B JSON parsers.",
    tone: "ok",
  },
  {
    id: "normalise",
    name: "Normalise and validate",
    does: "Validates every GSTIN's check digit, builds an invoice-number key that survives punctuation and shortening, keeps credit notes as negatives, sets reverse-charge lines aside and pairs amendments with their originals.",
    hard: "Doing all of it without losing the original row: the evidence has to survive every transformation.",
    status: "Built in P1-05: bad GSTINs are flagged, never dropped.",
    tone: "ok",
  },
  {
    id: "match",
    name: "Match",
    does: "Exact keys first, then relax: formatting variants, supplier and amount with a shortened number, a date window, ₹1 rounding, tax-head comparison. Unmatched items carry into next month's 2B.",
    hard: "Telling a real mismatch from a false break and from a late filer's timing difference.",
    status: "Part built: T0–T2 are in the engine today; the full T0–T3 tiers, margin rule and carry-forward are P1-06 and P1-10.",
    tone: "warn",
  },
  {
    id: "diagnose",
    name: "Diagnose",
    does: "Labels every exception with its root cause — supplier not filed, wrong GSTIN, wrong value or rate, next month, credit note, duplicate, ineligible — with the exact rows and arithmetic that prove it.",
    hard: "It needs memory across months and judgement; this is where a CA's hours actually go.",
    status: "Planned in P2–P3.",
    tone: "muted",
  },
  {
    id: "decide",
    name: "Decide and escalate",
    does: "Recommends claim now, defer and chase, or reject in IMS, with the Section 16(4) deadline and Section 50(3) interest exposure attached. A human approves every filing action.",
    hard: "Irreversible, money-moving and deadline-bound, so the rules have to be conservative.",
    status: "Planned in P4.",
    tone: "muted",
  },
  {
    id: "act",
    name: "Act and communicate",
    does: "Drafts supplier follow-ups, the IMS accept/reject list, the GSTR-3B Table 4 claim summary and a notice-response pack. Drafts only: nothing is sent or filed.",
    hard: "Low risk and high visible value, but only useful once diagnosis is right.",
    status: "Planned in P5.",
    tone: "muted",
  },
  {
    id: "review",
    name: "Review and audit trail",
    does: "Records who approved what, against which 2B snapshot and reasoning trace, and closes exceptions automatically when the supplier files next month.",
    hard: "Non-negotiable for the CA who signs the return.",
    status: "Planned in P6.",
    tone: "muted",
  },
];

const WALKTHROUGH: readonly { title: string; does: string }[] = [
  {
    title: "Open a period",
    does: "The demo workspace opens on a synthetic month: total ITC at stake, matched value, and exceptions grouped by bucket.",
  },
  {
    title: "See the buckets",
    does: "Every line sits in exactly one bucket — matched, mismatch, probable timing, parked for diagnosis. Nothing is silently dropped.",
  },
  {
    title: "Open an exception",
    does: "Each card shows the register row beside the 2B row, the invoice key that did not match, and every relaxation the engine already tried.",
  },
  {
    title: "Run AI diagnosis",
    does: "The agent proposes a root cause with the evidence to back it. Output that fails schema and evidence validation is retried once, then parked — never guessed.",
  },
  {
    title: "Decide",
    does: "Claim now, defer and chase, or reject in IMS — each draft carries its Section 16(4) deadline and Section 50(3) interest exposure. Nothing files itself.",
  },
];

const zeroIsGood = (n: number) => (n === 0 ? "text-ok" : "text-bad");

const STATEMENT_ROWS = [
  { label: "Cases in the gold set", value: count(evalReport.cases) },
  { label: "Expected pairs", value: count(evalReport.expectedPairs) },
  {
    label: "Matched",
    value: count(evalReport.matched),
    valueClass: "text-ok",
  },
  {
    label: "Wrongly paired",
    value: count(evalReport.wrongPair),
    valueClass: zeroIsGood(evalReport.wrongPair),
  },
  {
    label: "Match precision",
    value: pct(evalReport.precision),
    note: `gate ≥ ${pct(evalReport.precisionGate)}`,
  },
  {
    label: "Match recall",
    value: pct(evalReport.recall),
    note: `gate ≥ ${pct(evalReport.recallGate)}`,
  },
  {
    label: "False matches",
    value: count(evalReport.falseMatch),
    valueClass: zeroIsGood(evalReport.falseMatch),
    note:
      evalReport.maxFalseMatch === 0
        ? "gate = 0"
        : `gate ≤ ${count(evalReport.maxFalseMatch)}`,
  },
] as const;

export default function Landing() {
  const [active, setActive] = useState(0);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const stage = STAGES[active] ?? STAGES[0]!;

  function onTabKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const last = STAGES.length - 1;
    let next: number | null = null;
    if (event.key === "ArrowRight") next = active === last ? 0 : active + 1;
    else if (event.key === "ArrowLeft") next = active === 0 ? last : active - 1;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = last;
    if (next === null) return;
    event.preventDefault();
    setActive(next);
    tabRefs.current[next]?.focus();
  }

  return (
    <>
      <section className="grid gap-10 py-12 lg:grid-cols-12 lg:gap-8 lg:py-20">
        <div className="lg:col-span-7">
          <h1 className="max-w-[18ch] text-4xl font-bold leading-[1.08] tracking-tight sm:text-5xl">
            GST ITC reconciliation that shows its work
          </h1>
          <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-ink-2">
            Your purchase register says you paid GST. GSTR-2B — which exists
            only once each supplier files — says something else. Credit needs
            both, it dies on 30 November after the year, a mismatch notice
            gives you seven days to answer, and wrongly claimed credit costs
            18% a year. TaxRecon matches register against 2B the way a careful
            CA would: it parks what it cannot prove instead of guessing, and
            cites the evidence behind every line.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link
              to="/demo"
              className="rounded-control bg-accent px-4 py-2.5 text-sm font-medium text-accent-on hover:bg-accent-down"
            >
              Open the live demo
            </Link>
            <a
              href="#run-it-yourself"
              className="rounded-control border border-rule bg-surface px-4 py-2.5 text-sm font-medium text-ink hover:border-ink-3"
            >
              Run it yourself
            </a>
          </div>
        </div>

        <figure className="w-full max-w-md justify-self-start lg:col-span-5 lg:justify-self-end">
          <div className="rounded-card border border-rule bg-surface">
            <div className="border-b border-rule px-5 py-4">
              <p className="font-mono text-xs text-ink-3">
                {evalReport.reportPath}
              </p>
              <p className="mt-1 text-base font-semibold">
                Reconciliation statement
              </p>
              <p className="mt-0.5 text-sm text-ink-2">
                Match engine · gold set {evalReport.gold} · synthetic
              </p>
            </div>
            <dl className="px-5 py-1 font-mono text-sm tabular-nums">
              {STATEMENT_ROWS.map((row) => (
                <div
                  key={row.label}
                  className="flex items-baseline justify-between gap-4 border-b border-rule py-2.5 last:border-b-0"
                >
                  <dt className="text-ink-2">{row.label}</dt>
                  <dd className="flex items-baseline gap-2 text-right">
                    {"note" in row && (
                      <span className="text-xs text-ink-3">{row.note}</span>
                    )}
                    <span className={"valueClass" in row ? row.valueClass : "text-ink"}>
                      {row.value}
                    </span>
                  </dd>
                </div>
              ))}
            </dl>
            <div className="flex items-center gap-2 border-t border-rule px-5 py-3 text-sm">
              <span
                aria-hidden="true"
                className={`inline-block h-1.5 w-1.5 rounded-full ${
                  evalReport.pass ? "bg-ok" : "bg-bad"
                }`}
              />
              <span className="font-medium">
                CI gate: {evalReport.pass ? "pass" : "fail"}
              </span>
            </div>
          </div>
          <figcaption className="mt-2 text-xs text-ink-3">
            Every figure on this page is read from the committed report, which
            the eval runner reproduces from the gold set:{" "}
            <a
              className="underline underline-offset-2 hover:text-ink"
              href={`${REPO_BLOB}/evals/reports/engine-spike.json`}
            >
              engine-spike.json
            </a>
            .
          </figcaption>
        </figure>
      </section>

      <section
        id="how-it-works"
        aria-labelledby="how-it-works-heading"
        className="border-t border-rule py-12 lg:py-16"
      >
        <h2
          id="how-it-works-heading"
          className="text-2xl font-semibold tracking-tight sm:text-3xl"
        >
          How it works
        </h2>
        <p className="mt-3 max-w-[62ch] text-ink-2">
          Seven stages run by an orchestrator. The deterministic core does the
          arithmetic; the AI layer labels and drafts — and never files a
          return.
        </p>
        <div
          role="tablist"
          aria-label="The seven stages"
          className="mt-8 flex gap-2 overflow-x-auto pb-2"
          onKeyDown={onTabKeyDown}
        >
          {STAGES.map((s, i) => {
            const selected = i === active;
            return (
              <button
                key={s.id}
                ref={(el) => {
                  tabRefs.current[i] = el;
                }}
                type="button"
                role="tab"
                id={`stage-tab-${s.id}`}
                aria-selected={selected}
                aria-controls="stage-panel"
                tabIndex={selected ? 0 : -1}
                onClick={() => setActive(i)}
                className={`flex shrink-0 items-center gap-2 whitespace-nowrap rounded-full border px-3.5 py-2 text-sm ${
                  selected
                    ? "border-accent bg-accent font-medium text-accent-on"
                    : "border-rule bg-surface text-ink-2 hover:border-ink-3 hover:text-ink"
                }`}
              >
                <span
                  className={`font-mono text-xs ${
                    selected ? "text-accent-on" : "text-ink-3"
                  }`}
                >
                  {i + 1}
                </span>
                {s.name}
              </button>
            );
          })}
        </div>
        <div
          id="stage-panel"
          role="tabpanel"
          aria-labelledby={`stage-tab-${stage.id}`}
          className="mt-6 max-w-[68ch]"
        >
          <p className="text-ink">{stage.does}</p>
          <p className="mt-3 text-ink-2">
            <span className="font-medium text-ink">The hard part:</span>{" "}
            {stage.hard}
          </p>
          <p className="mt-4 flex items-start gap-2 text-sm text-ink-2">
            <span
              aria-hidden="true"
              className={`mt-1.5 inline-block h-1.5 w-1.5 shrink-0 rounded-full ${TONE_DOT[stage.tone]}`}
            />
            <span>
              <span className="font-medium text-ink">Status:</span>{" "}
              {stage.status}
            </span>
          </p>
        </div>
      </section>

      <section
        id="measured-results"
        aria-labelledby="measured-results-heading"
        className="border-t border-rule py-12 lg:py-16"
      >
        <h2
          id="measured-results-heading"
          className="text-2xl font-semibold tracking-tight sm:text-3xl"
        >
          Measured results
        </h2>
        <p className="mt-3 max-w-[62ch] text-ink-2">
          No vendor estimates. The match engine is scored against a frozen
          gold set on every release, and the gate fails the build when a
          threshold is missed.
        </p>
        <div className="mt-8 max-w-3xl overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="pb-3 text-left text-xs text-ink-3">
              Match-engine evaluation on {evalReport.gold}: {count(evalReport.cases)}{" "}
              hand-labelled synthetic cases, reproduced by{" "}
              <code className="font-mono">
                python -m evals.run_engine_eval --gate
              </code>
              .
            </caption>
            <thead>
              <tr className="border-b border-ink">
                <th scope="col" className="py-2 pr-4 font-medium">
                  Measure
                </th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">
                  Result
                </th>
                <th scope="col" className="py-2 font-medium">
                  Gate
                </th>
              </tr>
            </thead>
            <tbody className="font-mono tabular-nums">
              <tr className="border-b border-rule">
                <th scope="row" className="py-3 pr-4 font-sans font-normal text-ink-2">
                  Match precision
                </th>
                <td className="py-3 pr-4 text-right">{pct(evalReport.precision)}</td>
                <td className="py-3 font-sans text-ink-2">
                  at least {pct(evalReport.precisionGate)}
                </td>
              </tr>
              <tr className="border-b border-rule">
                <th scope="row" className="py-3 pr-4 font-sans font-normal text-ink-2">
                  Match recall
                </th>
                <td className="py-3 pr-4 text-right">{pct(evalReport.recall)}</td>
                <td className="py-3 font-sans text-ink-2">
                  at least {pct(evalReport.recallGate)}
                </td>
              </tr>
              <tr className="border-b border-rule">
                <th scope="row" className="py-3 pr-4 font-sans font-normal text-ink-2">
                  False matches
                </th>
                <td className="py-3 pr-4 text-right">{count(evalReport.falseMatch)}</td>
                <td className="py-3 font-sans text-ink-2">
                  {evalReport.maxFalseMatch === 0
                    ? "none allowed"
                    : `at most ${count(evalReport.maxFalseMatch)}`}
                </td>
              </tr>
              <tr className="border-b border-rule">
                <th scope="row" className="py-3 pr-4 font-sans font-normal text-ink-2">
                  Expected pairs matched
                </th>
                <td className="py-3 pr-4 text-right">
                  {count(evalReport.matched)} of {count(evalReport.expectedPairs)}
                </td>
                <td className="py-3 font-sans text-ink-2">—</td>
              </tr>
              <tr>
                <th scope="row" className="py-3 pr-4 font-sans font-normal text-ink-2">
                  Eval gate
                </th>
                <td
                  className={`py-3 pr-4 text-right font-medium ${
                    evalReport.pass ? "text-ok" : "text-bad"
                  }`}
                >
                  {evalReport.pass ? "pass" : "fail"}
                </td>
                <td className="py-3 font-sans text-ink-2">
                  all three thresholds met
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-6 max-w-[62ch] text-sm text-ink-2">
          Diagnosis accuracy, latency and cost per diagnosis are specified
          gates in the plan; they appear here only once the AI layer runs
          against them. Read the reasoning in{" "}
          <a
            className="font-medium text-accent underline underline-offset-2 hover:text-accent-down"
            href={`${REPO_TREE}/docs/01-problem-landscape-and-differentiation.md`}
          >
            the market survey
          </a>{" "}
          and{" "}
          <a
            className="font-medium text-accent underline underline-offset-2 hover:text-accent-down"
            href={`${REPO_TREE}/docs/05-implementation-plan.md`}
          >
            the implementation plan
          </a>
          .
        </p>
      </section>

      <section
        id="walkthrough"
        aria-labelledby="walkthrough-heading"
        className="border-t border-rule py-12 lg:py-16"
      >
        <h2
          id="walkthrough-heading"
          className="text-2xl font-semibold tracking-tight sm:text-3xl"
        >
          A 60-second walkthrough
        </h2>
        <p className="mt-3 max-w-[62ch] text-ink-2">
          Five steps the live demo takes you through, start to finish, on
          synthetic data.
        </p>
        <ol className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {WALKTHROUGH.map((step, i) => (
            <li
              key={step.title}
              className="rounded-card border border-rule bg-surface p-4"
            >
              <p className="font-mono text-xs text-ink-3">
                Step {i + 1} of {WALKTHROUGH.length}
              </p>
              <h3 className="mt-1.5 font-semibold">{step.title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-ink-2">
                {step.does}
              </p>
            </li>
          ))}
        </ol>
        <Link
          to="/demo"
          className="mt-8 inline-block rounded-control bg-accent px-4 py-2.5 text-sm font-medium text-white hover:bg-accent-down"
        >
          Open the live demo
        </Link>
      </section>

      <section
        id="run-it-yourself"
        aria-labelledby="run-it-yourself-heading"
        className="border-t border-rule py-12 lg:py-16"
      >
        <h2
          id="run-it-yourself-heading"
          className="text-2xl font-semibold tracking-tight sm:text-3xl"
        >
          Run it yourself
        </h2>
        <p className="mt-3 max-w-[62ch] text-ink-2">
          Three ways in. Nothing leaves your machine unless you choose the
          hosted demo, and every edition stays on free software and free tiers.
        </p>
        <ul className="mt-8 max-w-3xl">
          <li className="grid gap-2 border-t border-rule py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
            <div>
              <h3 className="font-semibold">Hosted demo</h3>
              <p className="mt-1 text-sm text-ink-3">Planned — P8</p>
            </div>
            <div>
              <p className="text-ink-2">
                Try the workflow in the browser on synthetic data. No install
                and no key.
              </p>
              <Link
                to="/demo"
                className="mt-3 inline-block rounded-control bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-down"
              >
                Open the live demo
              </Link>
            </div>
          </li>
          <li className="grid gap-2 border-t border-rule py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
            <div>
              <h3 className="font-semibold">Self-host, Docker</h3>
              <p className="mt-1 text-sm text-ink-3">Planned — P7 image</p>
            </div>
            <div>
              <p className="text-ink-2">
                One <code className="font-mono text-sm">docker compose up</code>{" "}
                from a release image. Files, database and snapshots stay on
                your infrastructure, with a local model or your own API key.
              </p>
              <a
                href={`${REPO_BLOB}/docs/04-deployment-and-editions.md`}
                className="mt-3 inline-block text-sm font-medium text-accent underline underline-offset-2 hover:text-accent-down"
              >
                Read the edition guide
              </a>
            </div>
          </li>
          <li className="grid gap-2 border-y border-rule py-5 sm:grid-cols-[12rem_1fr] sm:gap-6">
            <div>
              <h3 className="font-semibold">Self-host, native</h3>
              <p className="mt-1 text-sm text-ink-3">Planned — P7 bundle</p>
            </div>
            <div>
              <p className="text-ink-2">
                A zip with a start script for laptops without Docker, using
                Ollama, LM Studio or llama.cpp through an OpenAI-compatible
                endpoint.
              </p>
              <a
                href={REPO_TREE}
                className="mt-3 inline-block text-sm font-medium text-accent underline underline-offset-2 hover:text-accent-down"
              >
                Browse the source
              </a>
            </div>
          </li>
        </ul>
      </section>

      <section
        id="privacy"
        aria-labelledby="privacy-heading"
        className="border-t border-rule py-10"
      >
        <h2
          id="privacy-heading"
          className="text-lg font-semibold tracking-tight"
        >
          Where your data lives
        </h2>
        <p className="mt-3 max-w-[70ch] text-sm leading-relaxed text-ink-2">
          Files you upload stay in your organisation's workspace. On a
          self-hosted install they never leave your infrastructure. On the
          hosted demo, demo data is purged after 30 days of inactivity. When AI
          diagnosis runs, only the minimal context of that one exception goes
          to the configured model provider — with a local model, nothing leaves
          your machine. Backups of demo data are encrypted and held privately.
        </p>
      </section>
    </>
  );
}
