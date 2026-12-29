# PVSE Studio documentation

PVSE Studio turns an idea or a building plot into a rendered video on your own computer. One FastAPI engine (`src/pvse`) renders three production lines — vector animation, building visualisation with an interactive 3D walkthrough, and 3D characters — and the React/Electron app in `pvse-studio/` is the interface to all of them.

## Start here

| You want to… | Read |
|---|---|
| Install and make a first video | [Getting started](guides/getting-started.md) |
| Watch the included demo videos | [`pvse-studio/public/demos/`](../pvse-studio/public/demos/README.md) |
| Make a vector animation video | [Vector animation guide](guides/produce-vector.md) |
| Visualise a house being built and walk inside it | [Building Studio guide](guides/building-studio.md) |
| Build and animate a 3D character | [Character Studio guide](guides/character-studio.md) |
| Connect a model, set resolution, storage or GPU offload | [Settings and models](guides/settings-and-models.md) |
| Fix an error or a stuck render | [Troubleshooting](guides/troubleshooting.md) |
| Look up an environment variable or file path | [Configuration reference](reference/configuration.md) |
| Find the code for a feature | [Module map](reference/modules.md) |
| Understand stations, gates, approvals and pause/resume | [How runs work](explanation/how-runs-work.md) |
| Call the engine over HTTP | [API endpoint index](api/openapi.yaml) |
| Run the local Docker stack | [Local deployment runbook](runbook/deploy-local.md) |

## Documentation map

- **Guides** (task-oriented): `getting-started.md`, `produce-vector.md`, `building-studio.md`, `character-studio.md`, `settings-and-models.md`, `troubleshooting.md`; older component guides `assets.md` and `renderer-adapters.md` cover the platform asset registry and renderer adapters.
- **Reference** (lookup): `reference/configuration.md` (environment variables, settings files, data layout, auth), `reference/modules.md` (every package in `src/pvse`, the renderer and the Studio UI), `api/openapi.yaml` (all 85 HTTP paths / 104 method routes).
- **Explanation**: `explanation/how-runs-work.md` (run states, station contract, checkpoints, colony layer, pause/resume); `plan/architecture-roadmap.md` (architecture history, current container diagram, tracker T1–T40); `adr/` (decision records 0001–0010); `plan/colony-quality-plan.md`, `plan/3d-character-studio.md`, `plan/math-proofs.md`.
- **Specification**: `spec/vsdl-1.0.md` and the schema corpus in `schemas/vsdl/`.
- **Runbook**: `runbook/deploy-local.md`.

## How this documentation is kept true

- Counts and lists come from the running code: endpoints from the FastAPI app, style presets from `pvse.production.vector_styles`, providers from `pvse.production.providers`, building form fields from `pvse.build3d.planner.CATALOG`, and test results from the commands below.
- Every command shown in a guide is run from the repository root unless stated otherwise.
- Check the current state with:

```bash
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio run type-check
```

Last verified in this repository on 2026-12-28: 825 tests passed, coverage gate 90% reached (90.57%), `mypy --strict` clean, Studio type check clean.
