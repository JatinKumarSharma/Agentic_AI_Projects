/* Typed client for the demo workspace API (plan 05 §12.1).
   Relative paths so the Vite dev proxy and the same-origin production
   deployment both reach the backend. */

export interface DemoLine {
  id: string;
  side: "register" | "gstr2b";
  gstin: string;
  party_name: string | null;
  invoice_no: string;
  invoice_date: string;
  taxable_paise: number;
  igst_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  cess_paise: number;
  total_paise: number;
  doc_type: string;
  is_rcm: boolean;
  is_duplicate: boolean;
  gstin_valid: boolean;
}

export interface DemoException {
  id: string;
  bucket: string;
  tier: string | null;
  score: number | null;
  label: string | null;
  label_note: string | null;
  recommended_action: string;
  blocked_category: string | null;
  primary: DemoLine;
  counterpart: DemoLine | null;
  tax_diff: Record<string, number>;
  eligible_paise: number | null;
  confidence: number;
  label_source: string;
  diagnosis: unknown;
  evidence?: DemoEvidenceRow[];
}

export interface DemoEvidenceRow {
  side: string;
  source_row_no: number | null;
  gstin: string;
  party_name: string | null;
  invoice_no: string;
  invoice_date: string;
  taxable_paise: number;
  igst_paise: number;
  cgst_paise: number;
  sgst_paise: number;
  cess_paise: number;
  total_paise: number;
  doc_type: string;
  is_rcm: boolean;
  is_duplicate: boolean;
}

export interface DemoState {
  demo: true;
  synthetic: true;
  org: { id: string; name: string; kind: string };
  periods: string[];
  period: string;
  kpis: {
    register_lines: number;
    gstr2b_lines: number;
    matched: number;
    matched_with_diff: number;
    open: number;
    missing: number;
    ambiguous: number;
    rcm: number;
    eligible_itc_paise: number;
  };
  buckets: { key: string; label: string; count: number }[];
  exceptions: DemoException[];
  diagnosis: {
    provider: string;
    available: boolean;
    allowance: string;
    reason: string;
  };
  run: {
    id: string;
    period: string;
    engine_version: string;
    rules_version: string;
    finished_at: string | null;
  } | null;
}

async function call(path: string, method: "GET" | "POST"): Promise<DemoState> {
  const res = await fetch(`/api/v1${path}`, { method });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { error?: { message?: string } };
      if (body.error?.message) detail = body.error.message;
    } catch {
      // keep the status-line detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as DemoState;
}

export const demoState = (period?: string) =>
  call(period ? `/demo/state?period=${encodeURIComponent(period)}` : "/demo/state", "GET");
export const demoReset = () => call("/demo/reset", "POST");
export const demoRun = () => call("/demo/run", "POST");

export async function demoException(id: string): Promise<DemoException> {
  const res = await fetch(`/api/v1/demo/exceptions/${encodeURIComponent(id)}`);
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { error?: { message?: string } };
      if (body.error?.message) detail = body.error.message;
    } catch {
      // keep the status-line detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as DemoException;
}
