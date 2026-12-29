# Colony quality evaluation results

These numbers come from the deterministic scripted small model (`pvse.colony.eval.ScriptedLLM`), not from a hosted or local LLM, so they measure the colony pipeline (sampling, critics, repair, gates), not model quality.

- Briefs: 45 (45 passed deterministic gates, 100%)
- Units: 370 (fallbacks 0, repaired 0, cached 0)
- Critic coverage: 100% of units carry a passing critic vote (740 votes)
- Scripted wall time: 2.31 s for 45 briefs

| Brief | Passed | Units | Fallbacks | Repaired | Critic votes | Issues |
| --- | --- | --- | --- | --- | --- | --- |
| vector/vec-01 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-02 | yes | 18 | 0 | 0 | 36 | none |
| vector/vec-03 | yes | 10 | 0 | 0 | 20 | none |
| vector/vec-04 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-05 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-06 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-07 | yes | 10 | 0 | 0 | 20 | none |
| vector/vec-08 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-09 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-10 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-11 | yes | 10 | 0 | 0 | 20 | none |
| vector/vec-12 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-13 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-14 | yes | 18 | 0 | 0 | 36 | none |
| vector/vec-15 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-16 | yes | 10 | 0 | 0 | 20 | none |
| vector/vec-17 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-18 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-19 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-20 | yes | 18 | 0 | 0 | 36 | none |
| vector/vec-21 | yes | 10 | 0 | 0 | 20 | none |
| vector/vec-22 | yes | 12 | 0 | 0 | 24 | none |
| vector/vec-23 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-24 | yes | 14 | 0 | 0 | 28 | none |
| vector/vec-25 | yes | 18 | 0 | 0 | 36 | none |
| building/bld-01 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-02 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-03 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-04 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-05 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-06 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-07 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-08 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-09 | yes | 2 | 0 | 0 | 4 | none |
| building/bld-10 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-01 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-02 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-03 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-04 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-05 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-06 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-07 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-08 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-09 | yes | 2 | 0 | 0 | 4 | none |
| character/chr-10 | yes | 2 | 0 | 0 | 4 | none |

## What was run

- `python -m pvse.colony.eval --out docs/plan/colony-eval-results.md` over `tests/fixtures/golden_briefs.json` (25 vector, 10 building, 10 character briefs).
- Settings: `k=3` candidates per unit, `2` critics per candidate, parallel 3, token budget 400000.
- The scripted model answers each colony task deterministically (outline, title, scene writer, background, stage captions / look, critic with verbatim quotes). It is not an LLM benchmark: it proves the pipeline (sampling, critics on every unit including backgrounds, quote validation, repair, fallback, gates) works on all 45 briefs with zero fallbacks and full critic coverage.

## Not run (open)

- A live comparison of the colony plan against a flagship model is not included: no hosted key was connected during this run. Run the same briefs with a real model by connecting one in the app (or setting a provider key in the environment) and repeating the vector / building / character runs.
- Blind A/B comparison tool is ready at `scripts/blind_compare.py`:

```
python scripts/blind_compare.py prepare --left colony_outputs/ --right flagship_outputs/ --out blind/
# reviewer fills blind/scorecard.csv with A, B or tie per brief
python scripts/blind_compare.py tally --out blind/
```

  It copies each brief's pair as `blind/items/<brief>/A.json` and `B.json` in a seeded random order and keeps the mapping in `blind/key.json`.
