# Agentic AI Projects

Three applied AI projects in one monorepo. Each folder is self-contained with
its own dependencies, tests and evaluation evidence — and each records what
worked, what did not, and what the numbers do not claim.

[![financial offline checks](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/financial-offline-checks.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/financial-offline-checks.yml)
[![cvi tests](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/cvi-tests.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/cvi-tests.yml)
[![sovereign-ai tests](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml)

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
```

CI runs the same three offline checks on every push touching a project folder:
[financial](.github/workflows/financial-offline-checks.yml),
[CVI](.github/workflows/cvi-tests.yml) and
[sovereign-ai](.github/workflows/sovereign-ai-tests.yml).

## Repository layout

```text
Agentic_AI_Projects/
├── financial-research-assistant/        # tool-calling agent + React chat UI + eval log
├── adaptive-customer-voice-interviewer/ # LangGraph voice platform + tests + eval log
├── sovereign-ai/                        # CPU LLM lifecycle + raw eval reports + tests
├── .github/workflows/                   # path-filtered offline CI for all three projects
├── main.py, requirements.txt            # Render shims for financial-research-assistant
├── render.yaml
├── LICENSE
└── README.md
```

## Conventions

- One project per top-level directory. Each project owns its own
  `requirements.txt`, `.env.example`, `README.md` and `eval-runs/` evidence.
- Evidence lives beside the system it evaluates, not in a separate report.
- No API keys, secrets, client data or participant recordings enter the repository; `.env`
  is ignored at every level.
- Scores are not comparable across projects. Financial Research Assistant is
  scored on 5-D free-text responses over a fixed five-question suite; CVI is
  scored on deterministic system contracts and test groups; Sovereign AI is a
  closed-label classification (yes / no / maybe) plus latency benchmark on a
  frozen 1,000-example eval set.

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
project folders (`adaptive-customer-voice-interviewer/`, `sovereign-ai/`) are
self-contained and are not part of the Render root build.

## Licensing

The repository is MIT-licensed (see [`LICENSE`](LICENSE)). `sovereign-ai/` is
licensed separately under Apache-2.0; see its [`LICENSE`](sovereign-ai/LICENSE)
and [`NOTICE`](sovereign-ai/NOTICE).
