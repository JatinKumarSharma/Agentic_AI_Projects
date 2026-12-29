# ADR 0008: Assembly-Line Pipeline — Typed Stations, Gates and User Checkpoints

## Status
Proposed — 2026-12-24

## Context

The owner asked for both content verticals (vector animation, 3D character and 3D building
visualisation) to run like a **car assembly line**: raw input goes in at one end, every step is
fixed and checked, the next step only accepts a verified output, and the final product does not
depend on the skill of the worker — here, the LLM. The line must stay reliable with a small
model (3–10B parameters), must involve the user at **major** stages only, and must have a
planner + question step that decides every detail (for a house: brick size, wall thickness,
colours, layer by layer) before anything is built or rendered.

What the code does today (read 2026-12-24):

- **V1 vector is a straight chain, not a line.** `src/pvse/production/pipeline.py:68-125`
  runs script → storyboard SVG → VSDL → Remotion in one task with no check between steps and
  no user stop. `ProductionRequest` (`production/models.py:13-19`) has idea, duration, aspect,
  style and title — there is no plan or question step.
- **LLM output is trusted or silently swapped.** `production/scriptwriter.py:157-214`
  parses free JSON from the model with ad-hoc `str()[:80]` truncation; any exception makes
  `generate_script` (`scriptwriter.py:217-227`) return the template labelled
  `"template (model failed)"`. There is no rule check and no repair attempt.
- **No approvals.** The platform `approvals` router returned 501 for both endpoints
  (`src/pvse/api/routes/approvals.py:25-42`); it is now wired to `ApprovalService`
  (`src/pvse/api/deps.py`), but the UI and V1/V2A flows still use line gates instead
  (roadmap T19).
- **V2A character has an editor, not a line.** `studio3d` exposes project/character/part/
  animation/render routes (`api/routes/studio3d.py:74-197`); the user has to know every part
  to add. There is no plan, no questions, no checkpoint before a long render.
- **V2B building has no planner at all.** Nothing in `src/pvse/` describes a building.

Two words are used loosely in the request and are fixed here:

- **Pipeline station** — a step in producing the video (plan, storyboard, geometry, render).
- **Content stage** — a thing the video *shows* (e.g. "excavation", "floor 2 columns"). Content
  stages are **data** produced by the planner; they are not pipeline code.

## Decision

Adopt a generic **assembly line runtime** (`src/pvse/line/`, new) that every vertical plugs its
stations into. Verticals keep their domain packages (ADR 0006); the runtime owns ordering,
checks, gates, persistence, resume, checkpoints and the API.

### 1. A run is a list of stations

```mermaid
flowchart LR
  brief["Brief<br/>(form)"] --> plan["Planner<br/>+ questions"]
  plan --> spec["Spec / Plan<br/>typed, checked"]
  spec --> design["Design:<br/>script+storyboard | parts | building plan"]
  design --> build["Build:<br/>SVG scenes | mesh | geometry+schedule"]
  build --> render["Render<br/>MP4"]
  subgraph gate[" "]
    g1{{"AUTO GATE"}}
    g2{{"USER CHECKPOINT"}}
  end
  spec --- g2
  design --- g2
  render --- g1
```

Every station implements one protocol (`src/pvse/line/station.py`, proposed):

```python
class Issue(BaseModel):
    code: str                 # "duration_sum", "brick_course_fit", ...
    severity: Literal["error", "warn"]
    field: str | None
    message: str
    hint: str | None = None   # fed back to the model on repair

class Station(Protocol):
    id: str                   # "plan", "design", "geometry", "render"
    version: str              # bump ⇒ cached artifacts invalid
    title: str
    kind: Literal["deterministic", "assisted"]   # assisted = may call an LLM
    checkpoint: bool          # True = major stage, waits for user approval
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    def run(self, inp, ctx) -> BaseModel: ...
    def check(self, out, inp, ctx) -> list[Issue]: ...
    def preview(self, out, inp, ctx) -> list[Path]: ...   # what the user sees at a checkpoint
```

A station's input is always the typed artifact of earlier stations, never free text from an
earlier LLM call. Everything a station needs is in its `input_model`, so a small model never
has to "remember" earlier answers.

### 2. The worker is replaceable: the LLM contract

For a station with `kind="assisted"`:

1. Build the prompt from the typed input only. One job, one JSON object matching
   `output_model`'s schema, one page of instructions, ≤ 2k output tokens. No chat history.
2. Parse and validate against `output_model`. A parse failure is an `Issue`, not an exception.
3. `check()` runs the same rule checks as a deterministic station.
4. If blocking issues remain, **repair**: call the model again with the candidate and the issue
   list (its `message` + `hint`), at most 2 attempts.
5. If blocking issues still remain, use the station's **deterministic fallback** (defaults or
   template) and mark the artifact `source="fallback"`. The station still passes, but the
   fallback flag is shown at the next checkpoint and stored.
6. Every assisted station **must** declare a deterministic fallback. A model being down, slow
   or weak never stops the line and never produces unchecked output.

Consequence: output quality degrades from "model-written" to "template" as the worker gets
weaker, but never to "broken". Prompts contain the parameter catalog rules (ranges, units,
workmanship) instead of hoping the model knows them.

### 3. Two kinds of gate

| Gate | Who | When | What happens |
|---|---|---|---|
| **Automatic gate** | engine | after every station | `check()` errors block. Storage of the check report alongside the artifact. |
| **User checkpoint** | owner | `checkpoint=True` stations only | Run pauses in `awaiting_user` with previews. User **approves**, or **requests change** with a note (and optionally edits fields). A change re-runs that station with the note and pinned edits; later artifacts are marked `superseded` (kept on disk) and regenerated when the run resumes. |

Checkpoint policy — a station is a checkpoint only if (a) the next step is expensive to redo
(render), or (b) it completes a whole element the user can judge as a whole: the plan/spec,
the finished script+storyboard, the assembled character, the building plan + stage stills, the
pre-render contact sheet. Stations inside those (SVG layout, geometry conversion, VSDL compile)
are automatic-only. A vertical declares its checkpoints in its station list; there are at most
4 per run.

The user can also answer the planner's questions. Questions are grouped in **layers/rounds**
(≤ 8 per round, every one with a default and a "use defaults" action). Answering is separate
from approving: a round unlocks once the brief is read; the assembled plan is then shown at
the plan checkpoint for approval.

### 4. Planner and parameter catalog (the missing 3D planner)

Each vertical has a **planner** that turns the brief into a typed plan. The planner is ordinary
code plus a declarative **parameter catalog**; an LLM, when present, only proposes values for
catalog entries, and every value is clamped/checked against the catalog.

| Field | Default | Plausible range / rule | Why it exists |
|---|---|---|---|
| plot width × depth | 12 × 9 m | 6–30 m each | user input |
| floors | 5 (demo) | 1–10 | user input |
| floor-to-floor height | 3.0 m | 2.7–3.3 m | common residential practice |
| bay grid (x × z) | 4 × 3 bays | 1–8 bays; bay 2.5–6 m | derives column grid |
| column size | 230 × 230 mm | ≥ wall thickness; 230–600 mm | must hold walls |
| footing | 1.2 × 1.2 × 0.3 m, depth 1.5 m | depth 1.0–2.5 m | geotechnical default |
| plinth beam & plinth height | 230 × 300 mm, 0.6 m | 0.3–1.0 m | damp protection |
| floor slab thickness | 125 mm | 100–150 mm | workmanship |
| brick | 190 × 90 × 90 mm + 10 mm mortar (modular), or 230 × 110 × 75 mm | one of two standards | "how big is a brick" |
| course height | brick height + mortar (100 or 85 mm) | derived | drives brickwork animation |
| wall thickness | 230 mm external, 115 mm internal | matches brick bond | "how thick are the walls" |
| clear height per floor | floor height − beam depth | must be ≥ 2.2 m | fit check |
| courses per floor | ⌊clear height / course height⌋; remainder in lintel band | derived; remainder 0–150 mm | course fit check |
| openings | door 0.9 × 2.1 m, window 1.2 × 1.2 m, sill 0.9 m | 0.6–3.0 m; must fit between columns and below lintel | ask layer 2 |
| lintel | 150 mm deep, 150 mm bearing each side | 100–250 mm | over openings |
| plaster | 12 mm | 10–15 mm | finishes layer |
| paint / floor finish | palette default | catalogue colours | finishes layer |
| camera & labels | one orbit per stage + final reveal; stage name + "Day N" | fixed presets | presentation layer |

Rules the planner's `check()` enforces before the plan can pass: column count = (bays x + 1)
× (bays z + 1); every bay ≥ minimum; door height + lintel + beam depth ≤ floor height;
opening width ≤ bay width − column width; course count × course height ≤ clear height and the
remainder fills the lintel band; wall length fits a whole number of bricks ± one cut brick.
Values outside their range are clamped and reported as warnings at the plan checkpoint.

Question layers for building: **0 Brief** (what, floors, plot, stylised or realistic) →
**1 Structure** (grid, member sizes) → **2 Envelope** (brick, wall thickness, doors/windows)
→ **3 Finishes** (plaster, paint, floor, roof) → **4 Presentation** (length, camera, labels).
Each layer shows its questions with defaults; the user changes what they care about; the
resolved plan is one checkpoint.

Vector planner: brief (topic, duration, aspect, style) → story (scripts, scenes) → visual
(palette, motifs, on-screen text, per-scene assets) → render (resolution, fps).
Character planner: brief (who/what, style) → parts (proportions, per-part size, material) →
motion (rig, clip preset, duration, camera) → render.

### 5. Artifacts, state and resume

```
data/runs/<run_id>/
  run.json                         # status, current station, station states, revisions
  stations/<nn>-<station>/
    input.json                     # typed input as run received it
    output.json                    # verified artifact
    checks.json                    # issues from check()
    preview.*                      # only for checkpoint stations
  revisions/0001.json              # user note, pinned edits, station, time
```

Station states: `pending → running → (passed | needs_answer | needs_review | failed)`;
`superseded` when a later user change invalidates it. Run states: `queued`, `running`,
`awaiting_answer`, `awaiting_user`, `done`, `failed`, `cancelled`.

- **Idempotent:** a passed station is not re-run if its input hash, station version and pinned
  edits are unchanged. Re-entering the app resumes from the stored state.
- **Crash-safe:** a station left `running` with no finalized artifact is treated as interrupted
  and re-run from its stored input; earlier passed stations are reused.
- **Failure is local:** a failed station stops the line; the user sees its issues and can
  re-run it. Earlier stations are never redone for a later failure.
- **Retention:** keep the latest 2 superseded artifacts per station; older ones are deleted.

### 6. Boundaries

| Layer | Package | Owns | Must not |
|---|---|---|---|
| Line runtime | `src/pvse/line/` (new) | station protocol, `Issue`/`check`, gates, checkpoints, revision, run store, runner, LLM draft port (schema+repair+fallback), `/api/v1/runs` router | Know about bricks, scripts or pixels |
| Vertical | `production/`, `studio3d/`, `build3d/` | its brief, planner, parameter catalog, station list, station implementations, previews | Implement its own pause/resume, store or LLM loop |
| Providers | `production/providers.py` + `api/routes/providers.py` (existing) | which LLM is reachable, auth gate | Be called by stations directly; only `line.providers` calls it |
| UI | `pvse-studio` | one generic `RunPage` (stations, question form, checkpoint preview, revisions) + vertical forms | Decide checks or gate rules |

API (all under `/api/v1/runs`): `POST` (vertical, brief) → run; `GET /{id}` (state, stations,
pending questions, pending checkpoint); `POST /{id}/answers`; `POST /{id}/stations/{sid}/decision`
(`approve` | `change` with note and optional edits); `POST /{id}/stations/{sid}/rerun`;
`GET /{id}/stations/{sid}/artifact` and `/previews/{name}`; `POST /{id}/cancel`.
Decisions carry the station attempt token; a stale token returns 409, so two tabs cannot
approve the same state twice.

Existing `/api/v1/productions` and `/api/v1/studio3d` routes stay for now. The vector page
moves to a run created by the line; the old production router becomes a compatibility wrapper
that creates a run with checkpoints auto-approved (or is removed once the UI no longer calls it).

### 7. Station lists per vertical

| Vertical | Stations (★ = user checkpoint) | Auto checks (examples) |
|---|---|---|
| V1 Vector | brief → **plan (questions + script)** ★ → **storyboard + assets** ★ → VSDL compile → **pre-render preview** ★ → render → verify | scene count, durations sum to target ± 1 frame, headline ≤ 6 words, no empty scene, SVG parses and is non-blank, every layer references an existing asset, VSDL valid, MP4 probe matches requested duration/aspect/fps |
| V2A Character | brief → **part plan (questions)** ★ → assemble → **assembled still** ★ → motion clip plan → render → verify | every part has colour/dimensions in range, rig has ≥ 1 bone per part group, clip length matches, still is non-blank |
| V2B Building | brief → **plan (questions layer by layer + catalog resolve)** ★ → geometry + schedule → **stage stills** ★ → timeline/camera → **pre-render contact sheet** ★ → render → verify | every catalog rule in §4, element count per stage matches plan (footings = columns), no negative dimensions, stage order, opening fits, frame count, MP4 probe |

"Verify" is a deterministic station: probe the output file, decode two sample frames and
confirm they differ (not a single-colour video), and record size and duration.

## Consequences

Positive
- One runtime makes pause/resume, checkpoints, revisions, idempotency and the LLM guard
  identical for vector, character and building work.
- A small local model (3–10B) is enough: each prompt is one typed job with rules and a
  fallback; the plan carries all memory.
- The owner reviews at 3–4 meaningful points and never watches a long render that is wrong.
- Building details (brick size, wall thickness, courses, finishes) come from one reviewed
  catalog with real-world ranges, and the same numbers drive the plan, the checks and the
  prompt.
- Stations can be tested one by one with a fake LLM: good reply, repair-then-good, always
  bad → fallback, timeout.

Negative / costs
- V1 and V2A are refactored behind the runtime: their current endpoints stay but their UI
  paths change. Budgeted in L2 and L5 of the roadmap.
- More artifacts on disk (input/output/checks per station); retention keeps it small.
- User checkpoints add waiting time by design; capped at 4 per run and skippable with
  "use defaults and approve".
- A station's `version` must be bumped when its prompt or rules change, or stale cached
  artifacts are reused. The runner stores the version in `run.json` and the test suite covers
  invalidation.

## Alternatives considered

**A. Keep the vertical pipelines and add checks inline.** Smallest change, but pause/resume,
checkpoints and LLM repair are then written three times, and a long render in V1 still blocks
start-to-finish. Rejected as the architecture; the inline checks in it become station `check()`s.

**B. Build on the scaffolded workflow layer** (`domain/approval_workflow.py`,
`domain/storyboard_planner.py`, `queue/` with Temporal/Celery, platform routers). Already in the
repo, but it is a different domain model (approval objects by UUID, not per-station revisions),
has no LLM contract, is not on any working request path, and Temporal is heavy for a local
Windows/CPU setup. Rejected; parts may be borrowed as reference.

**C. One LLM agent with tools drives the whole production.** Fewest components, but output
depends directly on model capability and context window (the opposite of the requirement),
and failures are hard to locate. Rejected.

**D. Generic station runner + gates + catalog, spoken to by an LLM port with mandatory
fallback (chosen).**

## Follow-ups and risks

- **Riskiest assumption to prove first (L0):** a 3–8B local model, given one station schema and
  the catalog rules, passes the rule checks within 2 repair attempts in ≥ 18 of 20 trials. If
  not, the model is used only to propose free-text ideas and the plan is chosen from catalog
  options by the user; the line is unaffected.
- Renderer backend assumption stays as in ADR 0007 (P0 spike).
- Checkpoint fatigue: start with 3 checkpoints for vector and 3 for building; drop any that
  the owner always approves unchanged.

## Related
- ADR 0006: verticals over one engine (packages and boundaries)
- ADR 0007: Building Studio render backend
- `docs/plan/architecture-roadmap.md` §4.5, §7, §8
