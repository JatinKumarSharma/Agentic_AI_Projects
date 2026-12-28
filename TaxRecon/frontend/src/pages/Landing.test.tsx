import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import report from "../../../evals/reports/engine-spike.json";
import Landing from "./Landing";

function pct(value: number): string {
  return `${(value * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}%`;
}

describe("Landing measured results", () => {
  it("renders the numbers from the committed eval report, not hardcoded ones", () => {
    render(
      <MemoryRouter>
        <Landing />
      </MemoryRouter>
    );
    const text = document.body.textContent ?? "";

    expect(text).toContain(report.gold);
    expect(text).toContain(String(report.per_case.length));
    expect(text).toContain(pct(report.match_precision));
    expect(text).toContain(pct(report.match_recall));
    expect(text).toContain(pct(report.gates.match_precision_min));
    expect(text).toContain(pct(report.gates.match_recall_min));
    expect(text).toContain(
      `${report.totals.matched} of ${report.totals.expected_pairs}`
    );
    expect(text).toContain(`CI gate: ${report.pass ? "pass" : "fail"}`);
  });
});
