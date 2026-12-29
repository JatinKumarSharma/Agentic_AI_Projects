# Colony quality plan — small models, flagship-or-better output

Date: 2026-12-26. Status: implemented (phases C0–C6). The scripted evaluation and gates pass; the
blind comparison against a connected flagship model has not been run yet (`scripts/blind_compare.py`).
Related: `docs/adr/0008-assembly-line-pipeline.md`, `docs/plan/l0-spike-results.md`.

## 1. Goal

Make the three production lines (Vector, Building, Character) reach, on a golden set of
briefs, output that is **at least as good as a single flagship-model pass** — and in the
structured parts measurably better — while the text work is still done by small local or
free hosted models.

"Flagship quality" is only useful as a measured claim, so it is defined as three pass bars
on the golden set (§6):

| Measure | Bar |
|---|---|
| Deterministic rules pass (existing checks + new semantic gates) | 100% of briefs, 0 unverified fallbacks |
| Rubric questions (binary, evidence-quoted) passed per brief | >= the flagship single-shot baseline |
| Blind pairwise preference (randomised order, position-swapped) | >= 50% wins, reported as a ratio not a claim |

## 2. Why a colony of small models can match a flagship

An ant colony builds cities no ant could plan. Four mechanisms do the work, and each maps
directly to a piece of software we can build:

1. **Task partitioning.** Each ant does one tiny local job with local feedback. A small model's
   error rate grows with output length and with the number of decisions in one answer; one
   decision per call keeps it inside its reliable range.
2. **Stigmergy (pheromone trails).** Ants coordinate through the shared environment, not
   through memory. Models have no memory between calls, so the run's accepted artifacts and
   findings must live in a shared board that every later call reads.
3. **Redundancy with selection.** Thousands of ants, one nest: many cheap attempts, selection
   by what fits the local rules. A weak generator plus a cheap verifier is far more reliable
   than one strong generator with no check, because checking is an easier task than producing.
4. **Positive feedback and evaporation.** Trails that lead to accepted work get stronger; trails
   that do not fade. Our version: the style of accepted units is fed forward, and per-model
   outcome statistics bias future sampling; stale statistics decay.

Add one fifth rule that ants do not need but text generation does: **anything checkable is
decided by code, never by a model.** The L0 spike measured this — a 3B model on CPU reached
20/20 rule-pass on both stations once arithmetic options were precomputed and put in the
prompt, against 14/20 and 16/20 with rules alone (`docs/plan/l0-spike-results.md`).

## 3. What exists today (verified in code)

- Every line has exactly one model station: vector `PlanStation` (`src/pvse/production/vector_line.py:277`),
  building `BuildingPlanStation` (`src/pvse/build3d/line.py:129`), character `CharacterPlanStation`
  (`src/pvse/studio3d/line.py:183`). Everything after it is deterministic code.
- One call, one big JSON answer: `run_assisted` (`src/pvse/line/providers.py:111`) calls the model,
  validates the schema, runs `check()`, sends the *whole* candidate back with the issue list for at
  most `MAX_REPAIRS = 2` retries (`providers.py:14`), then falls back to a template.
- Routing tries the ranked providers and returns the **first** that answers (`TaskLLM.__call__`,
  `src/pvse/production/model_router.py:454`); sampling is fixed at temperature 0.7, no seed, 2048
  max tokens (`src/pvse/production/providers.py:1280`).
- Checks are structural/arithmetic only: scene count, duration sum, word limits, motif list
  (`vector_line.py:356`); geometry rules for building. No check reads whether the words mean
  anything, and the final verify only probes file existence, duration and size
  (`vector_line.py:727`).
- Gates: errors block, warnings are kept (`src/pvse/line/gates.py:18`). The runner caches whole
  stations by input hash (`src/pvse/line/runner.py:88`), so changing one scene today recomputes
  the whole plan.
- What the spikes already proved: JSON parsing is reliable on small models (148/148 attempts);
  the failures are arithmetic and schema; precomputed options in the prompt fix the arithmetic.

## 4. Target architecture: a colony layer under the existing Station contract

New package `src/pvse/colony/`. It does not replace the line runtime: a colony plan is still one
`Station`, so checkpoints, gates, retry, edits and the store stay as they are. The station's
`run()` delegates to a small unit DAG instead of one prompt.

### 4.1 The board — stigmergy (`colony/board.py`)

Per run, an append-only JSONL file next to the station artifacts:
`data/runs/<id>/stations/NN-plan/colony/board.jsonl`. One line per event:

```json
{"unit": "scene_07", "attempt": 2, "role": "writer", "provider": "ollama", "model": "qwen2.5:3b",
 "candidate": {"on_screen_text": "Roots hold the wall", "narration": "..."},
 "checks": {"ok": true, "issues": []},
 "critique": [{"id": "names_beat", "pass": true, "quote": "Roots hold the wall"}],
 "score": 2, "accepted": true, "ts": "..."}
```

Two readers: later units (accepted neighbours + style card + accepted facts), and the UI/API
(provenance). Cross-run, `data/colony/stats.json` keeps, per role and provider+model, the count
of candidates that were accepted vs rejected, over a rolling window of the last 50 outcomes
(decay 0.9 per run). It is used only as a ranking tie-break in the router — data from our own
runs, not another model's opinion.

Why it works: the model cannot remember, so the environment must. The board also makes every
run inspectable and re-usable at the unit level.

### 4.2 Unit tasks — task partitioning (`colony/units.py`)

A unit is the smallest answer worth judging: one question, one small JSON object (target <= 120
output tokens), its own pydantic model, its own deterministic check, its own rubric.

For the vector plan the single call becomes:

| Unit | Output (one small object) | Deterministic check | Why it is a separate unit |
|---|---|---|---|
| `outline` | n beats, each `{role, claim}` (`claim` <= 8 words) once; roles from the pacing template | count = n, distinct, word limit, first role = hook | This is the one place that needs the whole idea at once; small enough to sample freely |
| `title_logline` | `{title, logline}` | title 2-5 words, logline <= 25 words, no repetition of the raw brief | Taste choice; 3 cheap candidates are better than one |
| `scene_i` (x n, independent) | `{on_screen_text, narration}` for beat i | <= 6 words; narration 8-22 words; reading speed <= 2.6 words/s of the computed scene length; digits in narration must appear in the brief; not a duplicate of an accepted line; not a template placeholder | n short calls, cacheable, regenerable, parallel |
| `assemble` | none (code) | existing `PlanStation.check` | Numbers, durations, motifs, indices are copied by code |

The outline is generated first; title, logline and all scenes then run in parallel. Each scene
prompt carries: the brief, its beat, the previous beat and the accepted previous scene's last
line, the title, the style card (§4.6) and, if accepted, the platform hook for scene 0.

Building and Character plans are mostly enum picks (already 1.15 attempts at 3B in L0), so they
stay one call; they gain a critic unit on title/story and, for building, one small
`stage_captions` unit (one <= 4-word caption per stage, same machinery as vector scenes).

### 4.3 Roles — castes (`colony/rubrics.py`, `colony/critics.py`)

Each role is its own routing task id added to `TASK_CATALOG` (`model_router.py:23`) and to
`_TASK_TO_CATALOG`, so a user can pin a model per role and routing picks the best available:

- `colony_outline`, `colony_scene_writer`, `colony_title`, `colony_caption` — writers. Sampled.
- `colony_critic` — reads one candidate and answers 2-4 binary questions with a quote from the
  candidate. Sampled twice when possible.
- `colony_repair` — given the candidate and the exact failed findings, returns only the changed
  fields. Used once per unit; if it still fails, the next candidate is tried instead.
- `vector_edit` (future) — turns a free-form change note into per-field edits for the runner's
  existing `ctx.edits` mechanism (`src/pvse/line/station.py:88`).

There is no "arbiter" model. Selection is code (§4.4).

### 4.4 Sampling and selection — redundancy with selection (`colony/sampler.py`)

1. Writer samples `k` candidates (default 3) concurrently: different providers when several are
   connected (one reply from each of the top three ranked providers), otherwise the same model
   at temperatures 0.2 / 0.4 / 0.7 and seeds 1 / 2 / 3.
2. Deterministic check filters. Candidates that fail a hard check are dropped (the existing
   hints are concrete, so a single repair is allowed when `k` leaves none).
3. Surviving candidates are scored by critics (§4.5): +2 for each critic pass with valid quote,
   -2 for each fail. Candidates with a split verdict (2 critics disagreeing) get one extra
   critic vote when `k > 1`.
4. Code picks the highest score. Ties: smaller Jaccard overlap with already accepted lines wins
   (variety), then the candidate order (temperature ascending) — deterministic and reproducible.

Why it works: if a small model passes a unit on 70% of first tries, best-of-3 with a valid
filter reaches ~97%; and the critics raise the bar from "valid" to "good". Tokens stay small
because candidates are tiny.

Selection parameters are environment settings with these defaults:
`PVSE_COLONY=1`, `PVSE_COLONY_K=3`, `PVSE_COLONY_CRITICS=2`, `PVSE_COLONY_PARALLEL=4`,
`PVSE_COLONY_UNIT_TIMEOUT=90`, `PVSE_COLONY_MAX_REPAIRS=1`. The 90-second call limit leaves room for local CPU models; set `PVSE_LLM_TIMEOUT` (default 180) for the station-level model calls. When only one single-slot local
model is connected, the automatic profile drops to `K=1, CRITICS=1` to keep latency close to
today's.

### 4.5 Rubrics — local judgement with evidence (`colony/rubrics.py`)

One critic call per candidate answers all questions for that unit in one small JSON object:

```json
{"answers": [{"id": "names_beat", "pass": true, "quote": "Roots hold the wall"}]}
```

Rules for a rubric question: binary, answerable from the candidate text alone, named by the
unit type, and tied to a concept a flagship judge would use. Vector scene examples:
`names_subject` (on-screen text names what the scene is about), `states_action` (narration
describes an action or change, not just a label), `adds_information` (narration is not a
restatement of the on-screen text), `matches_beat` (both fit beat i), `no_cliche` (no phrase
from the banned list). Title: `specific` (not generic), `no_spoiler`, `fits_idea`.

Validation of the critic: the reply must parse, must contain every question id, and each `pass`
must carry a `quote` that is a substring of the candidate (case/whitespace-normalised). An
answer without a valid quote counts as **fail** — this stops a lazy reader from rubber-stamping
and stops a writer-worshiping critic from inventing praise. When a second provider of a
different model family is connected it is preferred for critics, so writer and judge errors
are not correlated.

Why it works: judging is easier than writing; a 3B model is a usable judge when the question
is binary and it must quote. Majority of two with quote validation turns tickets into votes.

### 4.6 The style card — voice trail (`colony/style.py`)

After the first accepted scene, the board stores a compact style card: title, point of view
(second person / impersonal), tense, banned clichés, the idea's 5-8 key nouns, and whether the
platform hook is in use. Every later scene prompt includes the card and the last accepted line.

Why it works: splitting causes drift; the card is the trail the next ant follows. It is built
by code from accepted text (word lists, not a model call), so it cannot drift itself.

### 4.7 Deterministic workers

Anything with a right answer is code: scene count and frame split (`split_frames`), motifs
(`_motif_list`), bay candidates, stage list, colours from palettes, captions fit, SVG layout.
This is the same rule that gave L0 its 20/20 and it stays the first line of defence.

### 4.8 Semantic gates (`colony/checks.py`, called by existing stations)

New checks in the same `Issue` format, so they block or warn through `gates.evaluate`:

- Vector, after VSDL compile and after pre-render: every accepted `on_screen_text` and
  `narration` string appears in the compiled VSDL/SVG text (normalised) — catches dropped or
  truncated text; text shrink factor above 0.75 (no micro-type); reading-speed check; hook text
  in scene 0 when platform guidance was accepted; no duplicate on-screen lines; no template
  placeholders.
- Building, on stage stills (the repo already decodes PNGs): not blank (luminance std-dev),
  differs from the previous stage (pixel diff above a floor), caption present in the overlay.
- Character, on stills: silhouette not clipped by frame edges (alpha bounds), feet at the ground
  line, non-blank; on video: motion present between sampled frames.

Why it works: most "this looks broken" defects are binary and visible in the pixels the engine
already produces; finding them in code is instant and certain.

### 4.9 Partial failure and local repair

A unit that exhausts its candidates and repair gets its deterministic template and is marked
`fallback` on the board; the run continues and the checkpoint shows the exact scenes that fell
back. The whole station fails only if the final assembled plan fails the existing gate, which
the template also satisfies. "The colony loses ants, not the nest."

### 4.10 Scheduling, caching, latency

- Unit DAG: ready units run in a `ThreadPoolExecutor(max_workers=PVSE_COLONY_PARALLEL)` with the
  existing sync HTTP client. On a local `llama-server` use `-np` equal to the parallel count;
  the L0 server ran `--parallel 1`, which serialised everything.
- Unit-level cache keyed by (unit id, unit input hash, prompt template version, provider+model)
  next to the run's artifacts. Editing one scene or accepting a change note recomputes only the
  affected units and any unit whose input (e.g. previous accepted line) changed.
- Budget guard: per-station token ceiling (default 60k output tokens) and per-call timeout 90 s (`PVSE_COLONY_UNIT_TIMEOUT`);
  when the ceiling is reached remaining units use `k=1, critics=0` and the reduction is flagged.
- `chat_json` gains optional per-role `temperature`, `seed`, `max_tokens` (`providers.py:1264`)
  and `TaskLLM` gains `sample(n)` that returns up to n replies instead of the first success.

## 5. How each vertical uses the colony

- **Vector** — full colony plan (outline, title/logline, per-scene, assemble) plus semantic
  gates. This is where text quality lives and where the gain is largest.
- **Building** — plan stays one call (enum picks), plus `colony_critic` on the plan title and a
  `stage_captions` unit; semantic gates on stage stills. Low cost, closes the "the words are
  filler" gap.
- **Character** — plan stays one call, plus a critic on look/motion choice and a one-line
  `look_description` unit used on the stills card; semantic gates on stills.

## 6. Evaluation — the golden set and the blind comparison

- `tests/fixtures/golden_briefs.json`: 25 vector briefs (3-35 scenes, 12 s-5 min, with
  and without platform advice, plain and difficult ideas), 10 building, 10 character.
- `src/pvse/colony/eval.py` + `tests/unit/test_colony_eval.py`: runs the station against a
  scripted stub LLM offline (unit tests) and against real providers when
  `PVSE_EVAL_LIVE=1`. Reports per brief: deterministic passes, rubric passes, candidates used,
  repairs, fallbacks, wall seconds, output tokens.
- Blind comparison: the same briefs through (a) the colony pipeline and (b) one flagship model
  in one shot, with instructions in both to satisfy the same rules; judges are a different
  flagship model (or the user) with order randomised and every pair shown in both orders. A win
  counts only if it wins both orders (ties excluded). Numbers go in
  `docs/plan/colony-eval-results.md`.

Why it works: this is the only way "better than flagship" can be said honestly; L0 is the
precedent for how a small measured arm decides the design.

## 7. Phases

| Phase | What | Files | Exit criterion | Why first / why this order |
|---|---|---|---|---|
| C0 (0.5-1 d) | Baseline harness | `tests/fixtures/golden_briefs.json`, `src/pvse/colony/eval.py`, `tests/unit/test_colony_eval.py` | Baseline numbers for all three lines on the golden set | Without before/after numbers nothing else can be judged |
| C1 (2-3 d) | Colony core: board, unit schema, sampler, rubric validation, records | `src/pvse/colony/{board,units,sampler,critics,rubrics,style,checks,runner}.py`, `station.py` (optional `colony` hook), `runner.py` (record summary) | Unit tests with a scripted LLM cover: best-of-k, quote-invalid = fail, split vote, partial fallback, cache reuse, order independence; existing line tests green | Core is vertical-agnostic and testable without any model |
| C2 (2-3 d) | Vector plan on the colony (station version `"2"`; version `"1"` kept behind `PVSE_COLONY=0`) | `src/pvse/production/vector_line.py`, `model_router.py` (new tasks), `providers.py` (per-role sampling, `sample()`) | Golden-set vector: rules 100%, rubric pass >= baseline, fallback rate <= baseline, p50 latency within 1.5x of today with the default profile | Largest quality surface; every later line reuses the same code |
| C3 (1-2 d) | Semantic gates | `src/pvse/colony/checks.py`, `vector_line.py` Verify/Vsdl checks, `build3d/line.py` Stills check, `studio3d/line.py` Stills check | Each gate fails on a seeded defect fixture and passes on a good run | Gates make defects impossible to ship rather than unlikely |
| C4 (1-2 d) | Building and character critics + captions/look line | `src/pvse/build3d/line.py`, `src/pvse/studio3d/line.py`, `colony/rubrics.py` | Golden-set rubric pass up, rules still 100%, no extra first-call failure | These plans are mostly enum picks; only the words need the colony |
| C5 (1-2 d) | Blind evaluation and tuning of k, temperatures, rubrics | `src/pvse/colony/eval.py`, `docs/plan/colony-eval-results.md` | Results written; default `PVSE_COLONY=1` only if every bar in §1 is met | The design is switched on by evidence, not hope |
| C6 (1 d) | Provenance and per-unit regeneration | `src/pvse/line/runner.py` (`regenerate_unit`), `src/pvse/api` plan routes, `pvse-studio` checkpoint panel | Regenerating one scene changes only that scene; board reasons shown at the plan checkpoint | Human-in-the-loop is the last ant in the colony |

Rollback: every phase is additive; `PVSE_COLONY=0` restores today's single-call station
(version `"1"` cache keys are untouched).

## 8. Cost and honest limits

- Tokens rise about 4-6x per plan (k writers + 2 critics on small objects); wall time stays
  comparable only with parallel slots. On hosted free tiers this is cheap; on a single-slot CPU
  model the auto profile falls back to `K=1, CRITICS=1`.
- Taste is only as good as the rubric. Rubrics encode our judgement, and a small model can
  learn to satisfy the wording of a rubric without the quality behind it; quote validation and
  blind comparison limit that, they do not remove it. Claims stay limited to what the golden
  set measures.
- With one weak model only, writer and critic errors correlate; the gain then comes from
  best-of-k plus deterministic gates, which is real but smaller than with two model families.
- Video-level "flagship look" (lighting, camera, art direction) is a renderer question, not a
  text-colony question, and is out of scope here.

## 9. Open questions and gaps

- **Which flagship is the baseline?** Default: whichever strong model the user connects; if
  none is connected, C5 compares against the frozen baseline numbers from C0 and says so.
- **How many critics?** Default 2 (majority with quote validation); 3 when k >= 3 and the
  providers are free/hosted.
- **Fine-grained regen surface.** Default: plan-checkpoint API first, UI button in C6; scene
  edits beyond that go through the existing change-note path.
- **Cross-run statistics sharing.** Default: one stats file per data root (`data/colony/stats.json`);
  cleared when the user resets model settings.
- **Long-form (15 minutes to 3 hours) pacing.** The pacing template repeats the 5-part arc per
  section (`pacing_roles`). Above 36 scenes `build_sectioned_plan` writes the outline in 12-beat
  sections and the scenes in 6-scene batches, samples 18 beats for the title, cycles background
  motifs by code and makes on-screen captions unique at assembly. A 3 h plan (1080 scenes, 271
  units) passes every gate with the scripted model.

## Not verified

No code changed and no checks were run for this plan; the numbers quoted from L0 come from
`docs/plan/l0-spike-results.md`.
