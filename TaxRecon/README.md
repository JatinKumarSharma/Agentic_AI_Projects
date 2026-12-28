# TaxRecon

[![taxrecon ci](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/taxrecon-ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

GST input tax credit (ITC) reconciliation for Indian freelancers and small
businesses. TaxRecon matches a purchase register against GSTR-2B, separates
what can be auto-reconciled from what needs a human decision, and drafts the
supplier follow-up for mismatches — it never files returns on its own.

**Status: pre-alpha, under active development.** Phase P0 foundations and the
first P1 items (database foundation, snapshot store, GSTR-2B and register
parsers, normalisation pipeline) are built — see the phase tracker in
[`docs/05-implementation-plan.md`](docs/05-implementation-plan.md).
Live demo URL: _to be added when the hosted edition ships (P8)_.

This folder is self-contained and part of the
[`Agentic_AI_Projects`](../README.md) monorepo.

## Why TaxRecon is different

GST reconciliation is not an empty space — it is a crowded one. The GST
portal's own IMS inbox handles 2B downloads and accept/reject/pending for free;
GSP-connected suites (ClearTax, TallyPrime, Zoho Books, GSTHero, Cygnet,
Avalara, Taxilla) sell matching inside paid compliance products; a 2026 wave
of upload-based tools (GST Copilot, Xegality, Filtax) starts at
₹499–₹999/month; AI-native entrants (InLedge, Greyquill, CORAA, Apragya,
Clear's Recon AI Agent) layer agents on top; and GitHub alone returns roughly
600 repositories for "GST reconciliation". Pricing, claims and sources for all
of them are collected in
[`docs/01-problem-landscape-and-differentiation.md`](docs/01-problem-landscape-and-differentiation.md).

Reading across all of them exposed one consistent gap: matching in code plus
LLM judgement with a human approval gate is now the standard pattern — **but
none of them publishes an evaluation set, a reproducible benchmark or measured
accuracy.** The "98%+ auto-match" figures are vendor statements, and several
"best tool" comparisons are written by the vendors they rank. TaxRecon is
built to close exactly that gap.

| What the market offers today | What TaxRecon is building |
|---|---|
| Vendor-stated accuracy, no public benchmark | A frozen gold set, a reproducible eval runner and committed reports, scored every release — with a CI eval gate (P1-09) so a quality regression fails the build |
| A black-box "AI match" | A deterministic engine that owns the arithmetic: GSTIN check digit, invoice-key normalisation with variants, exact and tolerant tiers, a ₹1 tolerance on totals, and ambiguity parked as `ambiguous` instead of guessed. The LLM never does the tallying |
| A list of mismatches | Every mismatch diagnosed with a root-cause label and the evidence that produced it — the exact register row, the exact 2B row, the check-digit result, the period window that explains a timing difference (P4) |
| One-month snapshots | A cross-month exception tracker that carries an unmatched invoice into later 2B periods, closes it when the supplier files, and ages it with the Section 16(4) deadline and Section 50(3) interest exposure attached (P1-10, P4) |
| An email sent or an IMS action taken for you | Drafts only: supplier follow-ups, IMS action lists and GSTR-3B Table 4 summaries wait for human approval, recorded with who approved what, on which snapshot and reasoning trace. TaxRecon never files a return (P5) |
| A hosted subscription or a GSP licence | Apache-2.0 source that runs on your own machine (Docker or natively) with a local LLM or your own API key, plus a free hosted demo for visitors who just want to see it work (P7–P8) |

> *TaxRecon is the GST reconciliation agent that shows its work — every match
> is arithmetic you can audit, every diagnosis is evidence you can check, and
> quality is a published number, not a marketing claim.*

**Where that stands today.** The deterministic engine, GSTIN check digit,
GSTR-2B and register parsers, and the normalisation pipeline are in the repo
(P1-01–P1-05), together with the first evaluated result: 39/39 expected pairs
matched on the 50-case synthetic `gold-v0`, precision 1.0, recall 1.0, 0 false
matches ([report](evals/reports/engine-spike.json)). The full match engine
(T0–T3, margin rule, tax-head diff) is P1-06. The diagnosis, cross-month
tracker, decision maths, audit trail and approval-gated drafts are specified
and scheduled in P4–P6, not built yet; every task and its status is tracked in
[`docs/05-implementation-plan.md`](docs/05-implementation-plan.md).

## What exists today

- **Deterministic engine** (`src/taxrecon/engine/`) — GSTIN validation with
  check digit (bad rows flagged, never dropped), money-to-paise parsing,
  invoice-key normalisation with variants, document-type classification,
  duplicate detection at the ₹1 tolerance, amendment pairing, and T0–T2
  matching with ambiguity handling on both sides. The LLM never does the
  tallying.
- **Ingestion pipeline** (`src/taxrecon/engine/parsers/`, `services/snapshots.py`) —
  GSTR-2B JSON and register CSV/XLSX parsers (Tally, Zoho, Busy column
  mappings, downloadable templates), immutable sha256 snapshot storage on
  filesystem or Postgres, `POST/GET /api/v1/snapshots`, and a SQLite/Postgres
  schema with Alembic migrations (`db/`, `models/`).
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
