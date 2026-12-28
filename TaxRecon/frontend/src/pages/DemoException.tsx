import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { formatPaise } from "../lib/format";
import { demoException } from "../lib/demoApi";
import type { DemoLine, DemoException as ExceptionDetail } from "../lib/demoApi";

/* /demo/exceptions/:id — evidence view for one exception (plan 05 §12.1).
   Shows the books' line against the 2B line head by head, the deterministic
   label and the recommended action. No AI diagnosis until that layer exists. */

const ACTION_TITLES: Record<string, string> = {
  claim: "Claim",
  defer: "Defer and chase",
  chase_supplier: "Chase supplier",
  reject_in_ims: "Reject in IMS",
  reverse_claim: "Reverse claim",
  do_not_claim: "Do not claim",
  manual_review: "Manual review",
};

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

function SideTable({ row, title }: { row: DemoLine; title: string }) {
  return (
    <div className="rounded-card border border-rule bg-surface p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-ink-3">{title}</p>
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-ink-3">Supplier</dt>
        <dd className="text-ink">{row.party_name ?? "—"}</dd>
        <dt className="text-ink-3">GSTIN</dt>
        <dd className="font-mono text-ink">{row.gstin}</dd>
        <dt className="text-ink-3">Invoice</dt>
        <dd className="font-mono text-ink">{row.invoice_no}</dd>
        <dt className="text-ink-3">Date</dt>
        <dd className="font-mono text-ink">{row.invoice_date}</dd>
        <dt className="text-ink-3">Doc type</dt>
        <dd className="text-ink">{row.doc_type}</dd>
        <dt className="text-ink-3">Taxable</dt>
        <dd className="font-mono text-ink">{formatPaise(row.taxable_paise)}</dd>
        <dt className="text-ink-3">IGST</dt>
        <dd className="font-mono text-ink">{formatPaise(row.igst_paise)}</dd>
        <dt className="text-ink-3">CGST</dt>
        <dd className="font-mono text-ink">{formatPaise(row.cgst_paise)}</dd>
        <dt className="text-ink-3">SGST</dt>
        <dd className="font-mono text-ink">{formatPaise(row.sgst_paise)}</dd>
        <dt className="text-ink-3">Cess</dt>
        <dd className="font-mono text-ink">{formatPaise(row.cess_paise)}</dd>
        <dt className="text-ink-3">Total</dt>
        <dd className="font-mono font-semibold text-ink">{formatPaise(row.total_paise)}</dd>
      </dl>
    </div>
  );
}

function ComparisonTable({
  books,
  portal,
}: {
  books: DemoLine | null;
  portal: DemoLine | null;
}) {
  return (
    <div className="overflow-x-auto rounded-card border border-rule bg-surface">
      <table className="w-full min-w-[28rem] text-left text-sm">
        <thead className="border-b border-rule text-xs uppercase tracking-wide text-ink-3">
          <tr>
            <th className="px-4 py-2 font-medium">Field</th>
            <th className="px-4 py-2 font-medium">Books (register)</th>
            <th className="px-4 py-2 font-medium">GSTR-2B</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {(
            [
              ["Invoice", (r: DemoLine) => r.invoice_no, true],
              ["Date", (r: DemoLine) => r.invoice_date, true],
              ["GSTIN", (r: DemoLine) => r.gstin, true],
              ["Taxable", (r: DemoLine) => formatPaise(r.taxable_paise), true],
              ["IGST", (r: DemoLine) => formatPaise(r.igst_paise), true],
              ["CGST", (r: DemoLine) => formatPaise(r.cgst_paise), true],
              ["SGST", (r: DemoLine) => formatPaise(r.sgst_paise), true],
              ["Cess", (r: DemoLine) => formatPaise(r.cess_paise), true],
              ["Total", (r: DemoLine) => formatPaise(r.total_paise), true],
            ] as [string, (r: DemoLine) => string, boolean][]
          ).map(([field, get, mono]) => (
            <tr key={field}>
              <td className="px-4 py-2 text-ink-3">{field}</td>
              <td className={`px-4 py-2 text-ink ${mono ? "font-mono" : ""}`}>
                {books ? get(books) : "—"}
              </td>
              <td className={`px-4 py-2 text-ink ${mono ? "font-mono" : ""}`}>
                {portal ? get(portal) : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function DemoException() {
  const { id = "" } = useParams<{ id: string }>();
  const [detail, setDetail] = useState<ExceptionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    demoException(id)
      .then((d) => {
        setDetail(d);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  if (error !== null) {
    return (
      <section className="max-w-[62ch] py-12">
        <h1 className="text-2xl font-semibold tracking-tight">Exception not found</h1>
        <p className="mt-3 text-ink-2">{error}</p>
        <Link to="/demo" className="mt-6 inline-block text-sm font-medium text-accent underline underline-offset-2">
          Back to the demo workspace
        </Link>
      </section>
    );
  }

  if (detail === null) {
    return (
      <section className="py-12">
        <p className="text-ink-2">Loading exception…</p>
      </section>
    );
  }

  const rows = detail.evidence ?? [detail.primary];
  const books = detail.primary.side === "register" ? detail.primary : detail.counterpart;
  const portal = detail.primary.side === "gstr2b" ? detail.primary : detail.counterpart;
  const diffEntries = Object.entries(detail.tax_diff ?? {}).filter(([, v]) => v !== 0);

  return (
    <>
      <div className="py-4">
        <Link
          to="/demo"
          className="text-sm font-medium text-accent underline underline-offset-2 hover:text-accent-down"
        >
          ← Back to the demo workspace
        </Link>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-2 rounded-control border border-warn px-3 py-1 text-xs font-medium text-warn">
          Demo data — synthetic
        </span>
        <span className="rounded-control border border-rule px-2 py-0.5 text-xs text-ink-2">
          {detail.bucket.replace(/_/g, " ")}
        </span>
        {detail.tier !== null && (
          <span className="rounded-control border border-rule px-2 py-0.5 font-mono text-xs text-ink-2">
            {detail.tier}
          </span>
        )}
      </div>

      <h1 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">
        {detail.primary.party_name ?? detail.primary.gstin}
      </h1>
      <p className="mt-1 font-mono text-ink-2">
        {detail.primary.invoice_no} · {detail.primary.invoice_date}
      </p>

      <section className="mt-6 rounded-card border border-rule bg-surface p-4 sm:p-5">
        <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
          Deterministic label
        </p>
        <p className="mt-1 text-lg font-semibold text-ink">
          {detail.label !== null ? (LABEL_TITLES[detail.label] ?? detail.label) : "No label"}
        </p>
        {detail.label_note !== null && (
          <p className="mt-2 max-w-[70ch] text-sm text-ink-2">{detail.label_note}</p>
        )}
        <p className="mt-3 text-sm">
          <span className="text-ink-3">Recommended action: </span>
          <span className="font-semibold text-accent">
            {ACTION_TITLES[detail.recommended_action] ?? detail.recommended_action}
          </span>
        </p>
        {detail.blocked_category !== null && (
          <p className="mt-1 text-sm text-ink-2">
            Blocked credit category: <span className="font-mono">{detail.blocked_category}</span>
          </p>
        )}
        <p className="mt-2 text-xs text-ink-3">
          Label source: {detail.label_source} · confidence {Math.round(detail.confidence * 100)}%
        </p>
      </section>

      <section className="mt-6" aria-labelledby="evidence-heading">
        <h2 id="evidence-heading" className="text-lg font-semibold tracking-tight">
          Evidence
        </h2>
        <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
          The two source rows as parsed, in paise. Nothing is rounded or recomputed here.
        </p>
        <div className="mt-4 hidden sm:block">
          <ComparisonTable books={books} portal={portal} />
        </div>
        {diffEntries.length > 0 && (
          <div className="mt-4 rounded-card border border-rule bg-surface p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
              Tax-head difference (2B − books)
            </p>
            <ul className="mt-2 space-y-1 font-mono text-sm">
              {diffEntries.map(([head, value]) => (
                <li key={head} className="flex justify-between gap-4 sm:max-w-xs">
                  <span className="uppercase text-ink-3">{head}</span>
                  <span className={value < 0 ? "text-bad" : "text-warn"}>
                    {value > 0 ? "+" : ""}
                    {formatPaise(value)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {rows.length > 0 && (
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            {books && <SideTable row={books} title="Books line" />}
            {portal && <SideTable row={portal} title="GSTR-2B line" />}
          </div>
        )}
      </section>

      <section className="mt-8 rounded-card border border-rule bg-surface p-4 sm:p-5">
        <h2 className="text-lg font-semibold tracking-tight">AI diagnosis</h2>
        <p className="mt-2 max-w-[70ch] text-sm text-ink-2">
          The agent layer is not built yet, so no model diagnosis is shown for this exception.
          The deterministic label above comes from the matched rows and the rules, not from a model.
        </p>
        <button
          type="button"
          disabled
          aria-disabled
          className="mt-4 cursor-not-allowed rounded-control bg-accent px-4 py-2 text-sm font-medium text-accent-on opacity-50"
        >
          Run AI diagnosis
        </button>
      </section>
    </>
  );
}
