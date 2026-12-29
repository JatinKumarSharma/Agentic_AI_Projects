# L0 Spike Results — Can a small local model feed the station line?

Date: 2026-12-24. Status: done.
Related: `docs/adr/0008-assembly-line-pipeline.md`, `docs/plan/architecture-roadmap.md` § L0.

## Verdict

**Conditional pass.** A 3B local model passed the rule checks within 2 repairs in **20/20**
trials on both stations once the station prompt (or repair hint) carried the computed
arithmetic the rules depend on — the allowed bay counts for the plot, and the per-scene
duration split. With rules stated only, the same model scored **14/20** (vector script) and
**16/20** (building plan), below the 18/20 bar. The model never failed by returning prose or
free choices: every one of the 148 attempts parsed as JSON, and every fallback came from one
arithmetic choice (duration sum or bay count).

Two requirements follow for L1–L3:

1. The prompt builder precomputes discrete arithmetic options from the typed brief (valid
   `bays_x` / `bays_z` counts for the plot; the per-scene duration split) and puts them in the
   prompt, or the check hint names the exact value to use.
2. The deterministic fallback must satisfy the same checks as the model (see Finding 3).

## Setup

- **Model:** Qwen2.5-3B-Instruct, Q4_K_M GGUF (2.1 GB), llama.cpp `b13688` `llama-server`,
  4 CPU threads, no GPU, loopback OpenAI-compatible endpoint. Temperature 0.7, JSON-object
  response mode, max 1200 tokens, one seed per trial.
- **Harness:** throw-away script (not committed, deleted after), 20 briefs per station.
  Flow per trial: call → parse and validate against the station schema → run `check()` →
  if blocking issues and fewer than 2 repairs used, send the candidate JSON and the issues
  (message + hint) back to the model → otherwise use the deterministic fallback.
  Outcome: **pass** = first attempt clean, **repaired** = passed on attempt 2 or 3,
  **fallback** = still failing after 3 attempts (fallback itself passed the checks on all 20
  briefs per station).
- **Vector script station:** schema `{title, logline, scenes[{title, on_screen_text,
  narration, duration_seconds}]}`; 20 briefs with 3–8 scenes and 12–24 s targets. Blocking:
  exact scene count, duration sum within one frame (1/30 s), `on_screen_text` ≤ 6 words,
  no empty fields. Warnings only: title 2–4 words, narration 8–20 words.
- **Building plan station:** 21 catalog values from ADR 0008 §4 for 20 briefs (plots 6–30 m,
  1–8 floors). Blocking: every bay 2.5–6.0 m, column ≥ external wall and smaller than a bay,
  door/ window top + lintel + beam ≤ floor height, opening ≤ bay − column, clear height ≥
  2200 mm, wall thickness 230/115 mm, course fit and whole-brick wall length. Catalog range
  violations are warnings only (ADR: clamped at the plan checkpoint).
- **Arms:** *Generic* = rules in the prompt, repair hint restates the rule. *Concrete* = the
  repair hint carries the computed answer (per-scene duration split; list of valid bay counts).
  *Options-in-prompt* = building only, valid bay counts listed in the initial prompt as well.

## Results

| Arm | Station | First try | Repaired | Fallback | Passed | Mean attempts |
|---|---|---|---|---|---|---|
| Generic hints | Vector script | 11 | 3 | 6 | 14/20 (70%) | 1.75 |
| Generic hints | Building plan | 14 | 2 | 4 | 16/20 (80%) | 1.60 |
| Concrete hints | Vector script | 12 | 8 | 0 | 20/20 (100%) | 1.40 |
| Concrete hints | Building plan | 14 | 2 | 4 | 16/20 (80%) | 1.50 |
| Options in prompt | Building plan | 17 | 3 | 0 | 20/20 (100%) | 1.15 |

## Failure analysis

- **Vector script — duration sum.** All 20 blocking issues raised across the generic arm were
  `duration_sum` (plus one schema miss, repaired). The model picked a plausible per-scene
  length instead of hitting the target (e.g. 4 scenes × 3 s = 12 s for a 16 s brief; 6 scenes
  × 3.5 s = 21 s for a 24 s brief); the generic hint ("adjust durations so they sum to 24.0")
  failed both repairs in all 6 fallback trials. With the concrete hint ("set every scene duration_seconds to 4.0"), every
  affected trial passed on the first repair (7 trials; the eighth repair was one schema miss).
- **Building plan — bay count.** Every fallback in both the generic and concrete-hint arms
  ended on `bay_size`: the model chose too many bays for the plot (8×6 bays = 1.5 m on
  12×9 m; 4×4 on 6×6 m; 2 bays = 8 m depth on 16 m); one also missed required footing keys
  before that. Listing valid bay counts in the repair hint did not fix it (16/20 again, four
  different trials failed), but listing them in the initial prompt did: `bay_size` never
  appeared and 20/20 passed. The 3 repairs in that arm were one schema miss and two trials
  that proposed `floor_height_m` 2.5 (door/window/clear-height fit), fixed on the next
  attempt.
- **Other building rules** (`opening_width`, `column_wall`, `wall_thickness`, course fit,
  brick fit) never caused a fallback in any arm.
- **Warnings (non-blocking):** vector trials averaged 3.4–4.2 warnings per passed trial
  (mostly title word count and narration 8–20 words). Building arms had 0 warnings except
  the options-in-prompt arm's 2 clamped `floor_height_m` values.

## Findings for the next phases

1. **Precompute, do not ask a 3B model to do arithmetic.** Valid bay counts per plot and the
   per-scene duration split belong in the prompt builder (typed brief → options); the check
   hint should carry the computed value when it can. This is the difference between 14–16/20
   and 20/20.
2. **Schema misses are rare and repairable** (6 misses in 148 attempts: missing keys such as
   `duration_seconds` or the footing fields, one fractional integer for `bays_z`) — schema
   validation plus one repair handles them; no prose or unparseable JSON appeared.
3. **The existing offline template fails the planned vector checks.** `template_script`
   (`src/pvse/production/scriptwriter.py`) was tested against the vector station rules on all
   20 briefs and failed 20/20 (it returned 1–2 scenes for 3–8-scene targets, and headlines
   over 6 words on 5 briefs). The L2 deterministic fallback must be rewritten to meet the same
   checks, not swapped in unchanged.
4. **The criterion should read as**: pass if the station prompt includes the computed
   arithmetic options/splits; the raw "rules only" prompt does not reach 18/20 at 3B.

## Not verified

- One model only (Qwen2.5-3B-Instruct Q4_K_M on CPU); 7–8B models, other open-weight models
  and cloud providers were not measured. Decode speed varied from ~28 to ~4.5 tokens/s on the
  shared 4-core CPU during the run, unrelated to the harness.
- Rules were transcribed from ADR 0008 §4 and §7 into the throw-away harness; they are not the
  final `src/pvse/line` checks, and the spike did not test prompt or output quality beyond the
  rule checks, nor stations that consume earlier stations' artifacts.
