import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import Demo from "./Demo";
import DemoException from "./DemoException";
import type { DemoException as ExceptionDetail, DemoState } from "../lib/demoApi";

/* Test-only mock payloads (the real shapes come from /api/v1/demo/state).
   Labelled MOCK so nobody mistakes these for the backend's numbers. */

const MOCK_LINE = {
  id: "line-1",
  side: "register" as const,
  gstin: "27SYNPA1001K1Z0",
  party_name: "Aster Components (synthetic)",
  invoice_no: "GS/0701",
  invoice_date: "2026-09-12",
  taxable_paise: 100000,
  igst_paise: 0,
  cgst_paise: 9000,
  sgst_paise: 9000,
  cess_paise: 0,
  total_paise: 118000,
  doc_type: "invoice",
  is_rcm: false,
  is_duplicate: false,
  gstin_valid: true,
};

const MOCK_STATE: DemoState = {
  demo: true,
  synthetic: true,
  org: { id: "org-1", name: "Demo Org", kind: "demo" },
  periods: ["2026-09", "2026-10"],
  period: "2026-09",
  kpis: {
    register_lines: 22,
    gstr2b_lines: 18,
    matched: 22,
    matched_with_diff: 2,
    open: 7,
    missing: 5,
    ambiguous: 3,
    rcm: 1,
    eligible_itc_paise: 2127600,
  },
  buckets: [
    { key: "matched", label: "Matched", count: 22 },
    { key: "matched_with_diff", label: "Matched with difference", count: 2 },
    { key: "open", label: "Open (in books, not on 2B)", count: 7 },
    { key: "missing", label: "Missing (on 2B, not in books)", count: 5 },
    { key: "ambiguous", label: "Ambiguous", count: 3 },
    { key: "rcm", label: "Reverse charge (RCM)", count: 1 },
  ],
  exceptions: [
    {
      id: "ex-open",
      bucket: "open",
      tier: null,
      score: null,
      label: "supplier_not_filed",
      label_note: "MOCK note: supplier has not filed.",
      recommended_action: "chase_supplier",
      blocked_category: null,
      primary: { ...MOCK_LINE, invoice_no: "GS/0701" },
      counterpart: null,
      tax_diff: {},
      eligible_paise: null,
      confidence: 1,
      label_source: "deterministic",
      diagnosis: null,
    },
    {
      id: "ex-diff",
      bucket: "matched_with_diff",
      tier: "T0",
      score: 100,
      label: "value_or_rate_difference",
      label_note: "MOCK note: heads split.",
      recommended_action: "chase_supplier",
      blocked_category: null,
      primary: { ...MOCK_LINE, invoice_no: "OM/1601" },
      counterpart: { ...MOCK_LINE, id: "line-2", side: "gstr2b", invoice_no: "OM/1601" },
      tax_diff: { igst: 9000, cgst: -9000 },
      eligible_paise: null,
      confidence: 1,
      label_source: "deterministic",
      diagnosis: null,
    },
  ],
  diagnosis: {
    provider: "Groq",
    available: false,
    allowance: "1 request per visitor per day, up to 2 exceptions per request",
    reason: "MOCK reason: agent layer not built yet.",
  },
  run: {
    id: "run-1",
    period: "2026-09",
    engine_version: "0.1.0",
    rules_version: "match_thresholds-v1",
    finished_at: null,
  },
};

function mockFetch(responses: DemoState[] | ((url: string) => DemoState)) {
  let call = 0;
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    void init;
    const url = String(input);
    const payload = typeof responses === "function" ? responses(url) : responses[Math.min(call++, responses.length - 1)];
    return new Response(JSON.stringify(payload), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Demo workspace page", () => {
  it("renders KPIs, the synthetic badge, exception cards and the honest diagnosis slot", async () => {
    mockFetch([MOCK_STATE]);
    render(
      <MemoryRouter>
        <Demo />
      </MemoryRouter>
    );
    await screen.findAllByText("Aster Components (synthetic)");
    const text = document.body.textContent ?? "";
    expect(text).toContain("Demo data — synthetic, nothing real");
    expect(text).toContain("Books lines");
    expect(text).toContain("GS/0701");
    expect(text).toContain("OM/1601");
    expect(text).toContain("Chase supplier");
    expect(text).toContain("MOCK reason: agent layer not built yet.");
    expect(text).toContain("Groq");
    expect(text).toContain("2 exceptions");

    const diagnose = screen.getByRole("button", { name: "Run AI diagnosis" }) as HTMLButtonElement;
    expect(diagnose.disabled).toBe(true);
  });

  it("filters cards by bucket tab and by search", async () => {
    mockFetch([MOCK_STATE]);
    render(
      <MemoryRouter>
        <Demo />
      </MemoryRouter>
    );
    await screen.findAllByText("Aster Components (synthetic)");
    fireEvent.click(screen.getByRole("button", { name: /Open \(in books, not on 2B\)/ }));
    expect(screen.queryByText(/OM\/1601/)).toBeNull();
    expect(screen.getByText(/GS\/0701/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: /Open \(in books, not on 2B\)/ }));
    fireEvent.change(screen.getByPlaceholderText(/Search invoice/), { target: { value: "OM/1601" } });
    expect(screen.queryByText(/GS\/0701/)).toBeNull();
    expect(screen.getByText(/OM\/1601/)).toBeTruthy();
  });

  it("resets the demo through POST /api/v1/demo/reset", async () => {
    const fn = mockFetch((url) =>
      url.endsWith("/demo/reset") ? { ...MOCK_STATE, run: { ...MOCK_STATE.run!, id: "run-2" } } : MOCK_STATE
    );
    render(
      <MemoryRouter>
        <Demo />
      </MemoryRouter>
    );
    await screen.findAllByText("Aster Components (synthetic)");
    fireEvent.click(screen.getByRole("button", { name: "Reset demo" }));
    await waitFor(() => expect(document.body.textContent).toContain("run-2"));
    const resetCall = fn.mock.calls.find(([url]) => String(url).endsWith("/api/v1/demo/reset"));
    expect(resetCall).toBeTruthy();
    expect((resetCall![1] as RequestInit).method).toBe("POST");
  });

  it("switches period through GET /api/v1/demo/state?period=2026-10", async () => {
    const fn = mockFetch((url) =>
      url.includes("period=2026-10") ? { ...MOCK_STATE, period: "2026-10" } : MOCK_STATE
    );
    render(
      <MemoryRouter>
        <Demo />
      </MemoryRouter>
    );
    await screen.findAllByText("Aster Components (synthetic)");
    fireEvent.click(screen.getByRole("button", { name: "Oct 2026" }));
    await waitFor(() =>
      expect(fn.mock.calls.some(([url]) => String(url).includes("/api/v1/demo/state?period=2026-10"))).toBe(true)
    );
  });
});

describe("Demo exception page", () => {
  const MOCK_DETAIL: ExceptionDetail = {
    ...MOCK_STATE.exceptions[1]!,
    evidence: [
      { ...MOCK_LINE, source_row_no: 1 },
      { ...MOCK_LINE, side: "gstr2b", source_row_no: 2, igst_paise: 18000, cgst_paise: 0, sgst_paise: 0 },
    ],
  };

  it("shows the label, action, evidence rows and head-wise difference", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify(MOCK_DETAIL), { status: 200, headers: { "Content-Type": "application/json" } })
      )
    );
    render(
      <MemoryRouter initialEntries={["/demo/exceptions/ex-diff"]}>
        <DemoException />
      </MemoryRouter>
    );
    await screen.findByText("Value or rate difference");
    const text = document.body.textContent ?? "";
    expect(text).toContain("Chase supplier");
    expect(text).toContain("OM/1601");
    expect(text).toContain("MOCK note: heads split.");
    expect(text).toContain("Evidence");
    expect(text).toContain("Back to the demo workspace");
    expect(text).toContain("not built yet");
  });
});
