/* The landing page's measured numbers come straight from the committed eval
   report (ADR-0013) — bundled at build time, never typed into components. */
import raw from "../../../evals/reports/engine-spike.json";

export interface EvalSummary {
  reportPath: string;
  gold: string;
  cases: number;
  expectedPairs: number;
  matched: number;
  wrongPair: number;
  precision: number;
  recall: number;
  falseMatch: number;
  precisionGate: number;
  recallGate: number;
  maxFalseMatch: number;
  pass: boolean;
}

export const evalReport: EvalSummary = {
  reportPath: "evals/reports/engine-spike.json",
  gold: raw.gold,
  cases: raw.per_case.length,
  expectedPairs: raw.totals.expected_pairs,
  matched: raw.totals.matched,
  wrongPair: raw.totals.wrong_pair,
  precision: raw.match_precision,
  recall: raw.match_recall,
  falseMatch: raw.false_match,
  precisionGate: raw.gates.match_precision_min,
  recallGate: raw.gates.match_recall_min,
  maxFalseMatch: raw.gates.false_match_max,
  pass: raw.pass,
};
