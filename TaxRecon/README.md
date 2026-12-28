# TaxRecon

[![taxrecon ci](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

GST input tax credit (ITC) reconciliation for Indian freelancers and small
businesses. TaxRecon matches a purchase register against GSTR-2B, separates
what can be auto-reconciled from what needs a human decision, and drafts the
supplier follow-up for mismatches — it never files returns on its own.

**Status: pre-alpha, under active development.** Phase P0 is in progress — see
the phase tracker in [`docs/05-implementation-plan.md`](docs/05-implementation-plan.md).
Live demo URL: _to be added when the hosted edition ships (P8)_.

This folder is self-contained and part of the
[`Agentic_AI_Projects`](../README.md) monorepo.

## What exists today

- **Deterministic engine** (`src/taxrecon/engine/`) — GSTIN validation with
  check digit, money-to-paise parsing, invoice-key normalisation with
  variants, and T0–T2 matching with ambiguity handling on both sides. The LLM
  never does the tallying.
- **Evaluation** (`evals/`) — 50-case synthetic gold set (`gold-v0`), schema
  validator, engine eval runner with gates, and the committed report
  [`evals/reports/engine-spike.json`](evals/reports/engine-spike.json):
  39/39 expected pairs matched, precision 1.0, recall 1.0, 0 false matches.
- **API skeleton** (`src/taxrecon/`) — FastAPI app with `GET /api/v1/health`,
  request-id middleware, JSON logging with secret redaction and a uniform
  error envelope.
- **Frontend scaffold** (`frontend/`) — Vite + React + TypeScript + Tailwind
  with a placeholder landing page.

## Documentation

| Document | What it covers |
|---|---|
| [`01-problem-landscape-and-differentiation.md`](docs/01-problem-landscape-and-differentiation.md) | The ITC problem, root cause, competitors and TaxRecon's differentiation |
| [`02-architecture.md`](docs/02-architecture.md) | Core architecture, ADR-0001–0003, pipeline stages and failure modes |
| [`03-llm-providers-and-model-compatibility.md`](docs/03-llm-providers-and-model-compatibility.md) | Local model vs API key, minimum requirements, model discovery and the eval gate |
| [`04-deployment-and-editions.md`](docs/04-deployment-and-editions.md) | Hosted demo, Docker and native self-host editions |
| [`05-implementation-plan.md`](docs/05-implementation-plan.md) | Phased build plan and progress tracker |
| [`SECURITY.md`](SECURITY.md) | Vulnerability reporting |

## Development

Requires Python 3.12 (`uv`) and Node 24. Run from this folder:

```sh
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest tests/unit -q
uv run python evals/validate_gold_set.py
uv run python -m evals.run_engine_eval --gate
node scripts/check_docs.mjs

cd frontend
npm ci
npm run lint
npm run typecheck
npm run build
```

`make lint`, `make typecheck`, `make test`, `make eval`, `make build` and
`make dev` wrap these commands (see [`Makefile`](Makefile)).

## Layout

```text
src/taxrecon/engine/   GSTIN, money, normalisation and matching (no network, no LLM)
src/taxrecon/api/      FastAPI app, middleware, error envelope, routers
frontend/              Vite + React + TypeScript + Tailwind SPA
evals/                 gold-set schema, gold-v0, validator, eval runner, reports
docs/                  problem, architecture, providers, deployment, implementation plan
```

## License

Apache-2.0 — see [`LICENSE`](LICENSE).
