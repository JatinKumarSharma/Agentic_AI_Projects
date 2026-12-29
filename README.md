# Agentic AI Projects

Five projects in one monorepo. Each folder is self-contained with its own
dependencies, tests and evaluation evidence — and each records what worked,
what did not, and what the numbers do not claim.

[![financial offline checks](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/financial-offline-checks.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/financial-offline-checks.yml)
[![cvi tests](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/cvi-tests.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/cvi-tests.yml)
[![sovereign-ai tests](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml)
[![taxrecon ci](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml)

## Projects

### Financial Research Assistant

[`financial-research-assistant/`](financial-research-assistant/) — a tool-calling
agent that selects financial data tools, chains multi-step research calls, and
grounds answers in retrieved data. Deterministic guardrails normalize provider
output, attribute web sources and refuse rather than fabricate when a source
cannot answer.

- **Live:** [Web UI](https://financial-research-assistant-web.vercel.app) · [API](https://financial-analyst-api-fw98.onrender.com)
- **Docs:** [`README.md`](financial-research-assistant/README.md) · [`eval-runs/EVAL_LOG.md`](financial-research-assistant/eval-runs/EVAL_LOG.md)
- **Offline checks:** 38 guardrail checks + 28 source-adapter checks, no API keys or network calls.

### Adaptive Customer Voice Interviewer (CVI)

[`adaptive-customer-voice-interviewer/`](adaptive-customer-voice-interviewer/) —
an evidence-first LangGraph voice research platform: adaptive interviews,
verbatim source-quote contracts, tenant isolation, a durable worker queue and
audit-ready reports. The public demo runs on a constrained Render + Neon free
profile; the strict production target is documented in `docs/deployment.md`.

- **Demo:** [Researcher Dashboard (demo)](https://cvi-portfolio.onrender.com/researcher)
- **Docs:** [`README.md`](adaptive-customer-voice-interviewer/README.md) · [`PORTFOLIO.md`](adaptive-customer-voice-interviewer/PORTFOLIO.md) · [`eval-runs/EVAL_LOG.md`](adaptive-customer-voice-interviewer/eval-runs/EVAL_LOG.md)
- **Offline suite:** 439 passed, 4 skipped (the four skips are opt-in live-LLM probes).

### Sovereign AI

[`sovereign-ai/`](sovereign-ai/) — a local-first LLM lifecycle on CPU: PubMedQA
dataset pipeline → Qwen3-0.6B LoRA fine-tune → int8 quantization benchmark →
loopback-only HTTP serving. Every metric is committed as a reproducible JSON
report with config, git commit, dataset digest and per-item predictions.

- **No hosted demo by design** — local-only. [Demo video](sovereign-ai/assets/sovereign-ai-demo.mp4) · [Portfolio case study](https://jatin-sharma-portfolio-ten.vercel.app/case-study/sovereign-ai)
- **Docs:** [`README.md`](sovereign-ai/README.md) · [`eval-runs/EVAL_LOG.md`](sovereign-ai/eval-runs/EVAL_LOG.md)
- **Offline suite:** 77 tests; raw reports under [`sovereign-ai/eval-runs/`](sovereign-ai/eval-runs/).

### TaxRecon

[`TaxRecon/`](TaxRecon/) — GST input tax credit (ITC) reconciliation for Indian
freelancers and small businesses. A deterministic matching engine compares the
purchase register against GSTR-2B (GSTIN check digit, invoice-key
normalisation with variants, exact and fuzzy tiers that park ambiguous lines
instead of guessing); a planned agent layer diagnoses mismatches with cited
evidence and drafts follow-ups, never filing returns. Pre-release: P0
foundations and the first P1 items (database foundation, snapshot store,
GSTR-2B and register parsers, normalisation pipeline) are built; the full
checklist is in the tracker.

- **Live:** not deployed yet — hosted demo planned in P8 on free tiers (Render + Neon + Groq).
- **Docs:** [`README.md`](TaxRecon/README.md) · [`docs/02-architecture.md`](TaxRecon/docs/02-architecture.md) · [`docs/05-implementation-plan.md`](TaxRecon/docs/05-implementation-plan.md)
- **Why it stands apart:** a survey of the market (ClearTax, TallyPrime, Zoho, GST Copilot, Xegality, Filtax, InLedge, Greyquill, CORAA and ~600 GitHub repos) found one standard pattern — code matching plus an LLM layer with human approval — and no product publishing an eval set or measured accuracy. TaxRecon answers with a deterministic, auditable engine, a frozen gold set and committed reports, and a plan for evidence-cited diagnosis, cross-month exception tracking, deadline and interest maths, and approval-gated drafts. Survey with sources: [`docs/01-problem-landscape-and-differentiation.md`](TaxRecon/docs/01-problem-landscape-and-differentiation.md).
- **Engine eval:** 39/39 expected pairs matched on gold-v0, precision 1.0, recall 1.0, 0 false matches (deterministic engine; LLM layer not built yet) — report at [`evals/reports/engine-spike.json`](TaxRecon/evals/reports/engine-spike.json).

### PVSE — Programmatic Visual Storytelling Engine

[`pvse/`](pvse/) — a local-first production studio: a FastAPI engine
(`pvse/src/pvse/`) and a React/Electron app (`pvse/pvse-studio/`) for three
production lines — vector animation (idea → script → storyboard → VSDL → MP4,
26 style presets, videos up to 3 hours with pause/resume), Building Studio
(plot/floor form → day-by-day construction video and a first-person 3D
walkthrough) and 3D characters (assemble, rig, animate, render or export glTF).
Planning is separated from deterministic rendering (Remotion + ffmpeg for
vector; a shared 3D rasterizer for building and characters).

- **No hosted demo** — runs on your own computer. Demo videos and the two
  render works: [`pvse/pvse-studio/public/demos/`](pvse/pvse-studio/public/demos/)
  (7 language demos, Building Studio and 3D Studio showcases) and
  [`pvse/showcase/`](pvse/showcase/) (project files for the Building Studio and
  3D Studio renders).
- **Docs:** [`README.md`](pvse/README.md) · [`docs/README.md`](pvse/docs/README.md) · [`docs/guides/`](pvse/docs/guides/) · [`docs/api/openapi.yaml`](pvse/docs/api/openapi.yaml)
- **Checks:** 832 Python tests, 90% coverage gate reached (90.58%), mypy
  `--strict` clean (213 files), Studio `tsc --noEmit` clean.

## Verify locally

Run each command from the project folder. The checks themselves need no API
keys, GPU or microphone, and no network once dependencies are installed.

```bash
# Financial Research Assistant
cd financial-research-assistant
python -X utf8 eval-runs/guardrails_test.py      # 38/38 checks passed
python -X utf8 eval-runs/source_tools_test.py    # 28/28 checks passed

# Adaptive Customer Voice Interviewer
cd ../adaptive-customer-voice-interviewer
pip install -r requirements-dev.txt
CVI_LLM_PROVIDER=ollama PYTHONPATH=. pytest -q   # 439 passed, 4 skipped

# Sovereign AI
cd ../sovereign-ai
pip install torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt
pytest -q                                        # 77 passed

# TaxRecon (Python 3.12 with uv)
cd ../TaxRecon
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest tests/unit -q                      # 33 passed
uv run python evals/validate_gold_set.py         # GOLD SET OK (50 cases)
uv run python -m evals.run_engine_eval --gate    # 39/39 pairs, precision 1.0, recall 1.0
node scripts/check_docs.mjs                      # DOC CHECKS OK
cd frontend && npm ci && npm run lint && npm run typecheck && npm run build

# PVSE (Python 3.13 + Node 20+)
cd ../../pvse
python3.13 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio ci && npm --prefix pvse-studio run type-check
```

CI runs the same offline checks on every push touching a project folder:
[financial](.github/workflows/financial-offline-checks.yml),
[CVI](.github/workflows/cvi-tests.yml),
[sovereign-ai](.github/workflows/sovereign-ai-tests.yml) and
[taxrecon](.github/workflows/taxrecon-ci.yml). PVSE checks run locally as
listed above (its CI recipe is in [`pvse/.github/workflows/ci.yml`](pvse/.github/workflows/ci.yml)).

## Repository layout

```text
Agentic_AI_Projects/
├── financial-research-assistant/        # tool-calling agent + React chat UI + eval log
├── adaptive-customer-voice-interviewer/ # LangGraph voice platform + tests + eval log
├── sovereign-ai/                        # CPU LLM lifecycle + raw eval reports + tests
├── TaxRecon/                            # GST ITC reconciliation engine, docs, gold set, eval report + React UI scaffold
├── pvse/                                # local video studio: vector animation, Building Studio, 3D characters + demo videos
├── .github/workflows/                   # path-filtered offline CI for the four hosted projects
├── main.py, requirements.txt            # Render shims for financial-research-assistant
├── render.yaml
├── LICENSE
└── README.md
```

## Conventions

- One project per top-level directory. Each project owns its own dependency
  manifests (`requirements.txt`; for TaxRecon `pyproject.toml` + `uv.lock` and
  `frontend/package-lock.json`), `.env.example`, `README.md` and evaluation
  evidence (`eval-runs/`; for TaxRecon `evals/reports/`).
- Evidence lives beside the system it evaluates, not in a separate report.
- No API keys, secrets, client data or participant recordings enter the repository; `.env`
  is ignored at every level.
- Scores are not comparable across projects. Financial Research Assistant is
  scored on 5-D free-text responses over a fixed five-question suite; CVI is
  scored on deterministic system contracts and test groups; Sovereign AI is a
  closed-label classification (yes / no / maybe) plus latency benchmark on a
  frozen 1,000-example eval set; TaxRecon is a deterministic matcher scored on
  a frozen synthetic gold set (pair precision / recall / false matches), with
  its LLM diagnosis layer still to be built.

## Deployment compatibility

The root `main.py` and `requirements.txt` are thin deployment shims only. They
exist so the existing Render service — which builds from the repository root
and runs `uvicorn main:app` — keeps working after the monorepo restructure. All
real code and dependencies live in `financial-research-assistant/`. There is no
need to change Render's Root Directory setting.

Dependencies are pinned to the versions used for the recorded evaluation runs.
Leaving `openbb` unpinned resolves to 5.x, which installs the CLI, MCP server,
devtools and charting stacks and exceeds Render's 512 MiB free-tier memory at
startup. `render.yaml` records the exact build and start commands.

The root shims build and serve only `financial-research-assistant/`. The other
project folders (`adaptive-customer-voice-interviewer/`, `sovereign-ai/`,
`TaxRecon/`) are self-contained and are not part of the Render root build.

## Licensing

The repository is MIT-licensed (see [`LICENSE`](LICENSE)). `sovereign-ai/` and
`TaxRecon/` are licensed separately under Apache-2.0; see their `LICENSE` files
(and [`sovereign-ai/NOTICE`](sovereign-ai/NOTICE)).
