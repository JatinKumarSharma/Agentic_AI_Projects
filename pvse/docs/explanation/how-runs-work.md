# How runs work

A PVSE production is an **assembly line**: a `Line` has ordered `Station`s. Each station does one job, records artifacts in the run folder, and either advances automatically or stops at a **checkpoint** for you to approve or request changes.

## Lines and stations

All three lines share the runtime in `src/pvse/line/`:

| Line id | Title | Stations (kind, checkpoint) |
|---|---|---|
| `vector` | Vector animation | `plan` (assisted, yes) → `storyboard` (deterministic, yes) → `vsdl` (deterministic, no) → `preview` (deterministic, yes) → `render` (deterministic, no) → `verify` (deterministic, no) |
| `building` | Building Studio | `plan` (assisted, yes) → `schedule` (deterministic, yes) → `stills` (deterministic, yes) → `render` (deterministic, no) → `verify` (deterministic, no) |
| `character` | Character Studio | `plan` (assisted, yes) → `stills` (deterministic, yes) → `render` (deterministic, no) → `verify` (deterministic, no) |

`GET /api/v1/runs/lines` lists them with brief questions, brief field names and options. An **assisted** station may call a language model (or the colony layer, or fall back to a deterministic template when no model is connected); a **deterministic** station is pure code. A **checkpoint** station stops the run in `awaiting_user` after producing its artifacts so you can review them on `/runs/:runId`.

## Run states

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> awaiting_user: checkpoint reached
    awaiting_user --> running: approve
    awaiting_user --> running: change request (revision)
    running --> done: all stations passed
    running --> paused: pause requested
    paused --> running: resume
    running --> failed: station error
    failed --> running: retry
    done --> [*] : delete
```

`RunStatus = queued | running | awaiting_user | paused | done | failed`.
`StationState = pending | running | passed | needs_review | failed | superseded`.

Each station record keeps its `state`, artifacts, issues and errors. Requesting changes (`POST /api/v1/runs/{run_id}/decide` with action `change`) records a `Revision` and reruns that station (and any later stations whose inputs changed); approving (`action: approve`) advances, and advancing a `done` run is a no-op. `POST /api/v1/runs/{run_id}/regenerate` regenerates one unit; `POST /api/v1/runs/{run_id}/retry` retries a failed run. `GET /api/v1/runs/{run_id}/artifact/{station_id}` returns a station's structured artifact; `GET /api/v1/runs/{run_id}/file/{path}` serves files.

## Pause and resume

Long renders (anything over 1 minute) are rendered in 60-second chunks (`PAUSE_GRANULARITY_SECONDS = 60`) so a pause takes effect quickly:

1. `POST /api/v1/runs/{run_id}/pause` sets a pause request on a `queued` or `running` run (returns a conflict on other states) by writing a `pause.request` marker in the run folder. The runner checks the request between chunks, finishes the chunk in flight, saves finished segments and marks the run `paused`.
2. `POST /api/v1/runs/{run_id}/resume` clears the marker and continues from the next unfinished segment; finished segments are not re-rendered.
3. Pause state is persisted in the run record, so a paused run stays paused across engine/Studio restarts. If the engine dies while a station is `running`, startup marks that station failed ("Engine restarted before this station finished") so the run can be retried instead of staying stuck.
4. Only finished runs (`done`/`failed`) can be deleted; deleting a running or paused run returns HTTP 409.

The same pattern works for 3-hour videos: a vector render longer than 30 minutes is split into 30-minute segments (`RENDER_SEGMENT_SECONDS = 1800`) which are joined into one MP4 after they all finish, and each segment is itself pausable at 60-second chunks.

## Approvals, revisions and issues

A station reports typed `Issue`s (severity `error` or `warn`, a rule code, message, and optional path). Errors block advancement; warnings are shown. On the run page each checkpoint opens a review dialog (`GateModal`) listing artifacts, issues and editable fields. Approving passes the station; changing records the reviewer's note as a revision and reruns; failed stations show the error and a retry action. The older platform workflow also exposes `POST /api/v1/approvals` and `POST /api/v1/approvals/{approval_id}/decide` for project-level approvals.

## The colony layer

For assisted plan stations, `src/pvse/colony/` builds better plans than a single model call:

- `units.py` defines checkable units (outline, title, scenes, background motif, captions, critics, repairs).
- `sampler.py` samples `k` candidates per unit (default 3), asks `critics` voters (default 2) to score them against rubrics, accepts the best passing candidate, and repairs a failing unit up to `max_repairs` (default 1).
- `checks.py`, `rubrics.py`, `style.py`, `critics.py`, `board.py` provide deterministic checks, rubric scoring, style consistency, critique prompts and shared role statistics.
- `vector_colony.py` integrates this with the vector line; `production/model_router.py` routes `colony_*` tasks to suitable models/critics.
- Disable with `PVSE_COLONY=0`. With a single local model and no explicit K/critics, settings switch to the `single_local` profile (1 sample, 1 critic).

## Storage of a run

Under the data root (`data/` by default):

```text
runs/<run_id>/
  run.json          run record: status, brief, answers, stations, issues
  ...station files  script/scenes JSON, storyboard layers, VSDL, preview, frames, segments, final MP4
```

`GET /api/v1/runs/{run_id}/artifact/{station_id}` returns a station's structured artifact and `GET /api/v1/runs/{run_id}/file/{path}` serves a working file (404 outside the run folder).

## Vector rendering pipeline in detail

1. **plan** — script and scene beats (`SceneSpec`), scene count and durations, animation style per scene from `resolve_scene_styles`.
2. **storyboard** — SVG layers per scene via `design.py` and `vector_looks.py` for the chosen look.
3. **vsdl** — compile scenes, effects and timings into VSDL; validated by `domain/vsdl/validator.py` (schema in `schemas/vsdl`).
4. **preview** — a contact sheet of up to 24 sampled scenes (`PREVIEW_MAX = 24`).
5. **render** — Remotion worker renders frames per scene at the saved resolution (default 1920×1080, 30 fps), ffmpeg encodes each segment and joins them for the final MP4.
6. **verify** — ffprobe confirms duration, width, height and MP4 container.

## Error model

- `LineError` subclasses: `NotFound` → HTTP 404, `Conflict` → 409, `InputError(issues)` → 422 with the issue list.
- A station error is recorded on the station and run; the run becomes `failed` with a message. `mark_failed` exists so an uncaught engine error does not leave a run `running`.
- Validation errors on settings (resolution) return HTTP 400 with a message naming the invalid value or rule.
- Auth and host failures return 401/400 as described in [Configuration](../reference/configuration.md).
