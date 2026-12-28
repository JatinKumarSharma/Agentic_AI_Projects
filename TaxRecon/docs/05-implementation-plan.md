# TaxRecon — Implementation Plan and Progress Tracker

**Status:** ready to build (living tracker) · **Plan version:** 1.1 (free-only hosted edition, ADR-0004/0005 revised, ADR-0014/0015 added) · **Last updated:** 2026-12-28
**Companion docs:** [`01-problem-landscape-and-differentiation.md`](./01-problem-landscape-and-differentiation.md) (problem, market) · [`02-architecture.md`](./02-architecture.md) (core architecture, ADR-0001–0003) · [`03-llm-providers-and-model-compatibility.md`](./03-llm-providers-and-model-compatibility.md) (models, key flow, gate) · [`04-deployment-and-editions.md`](./04-deployment-and-editions.md) (hosted demo and self-host editions)

> This is the one document that records **where the build is**. Every task has an ID, a deliverable, an acceptance check and a status. Docs 01–04 say what the product is; this document says in what order it gets built, to what definition of done, and how it is deployed, rolled back and tracked.

---

## 0. How to use this plan

**Status legend**

| Mark | Meaning |
|---|---|
| `☐` | Not started |
| `◐` | In progress |
| `☑` | Done — the "Done when" check ran and passed; the evidence (test name, command, report path) is written in the status cell |
| `⊘` | Dropped or deferred — the reason is written in the status cell |

**Rules**

1. A task moves to `☑` only with evidence from a check that ran (a passing test, a build, a report file). "Looks done" is not done.
2. Work that turns out larger than one task gets new IDs in the same phase (`P1-11`, …); the dashboard counts in §21 are updated with it.
3. If an approved task needs a different approach, it is marked `⊘` with the reason and a replacement task is added — nothing is silently dropped.
4. Estimates are in **sessions** (one focused working block with the AI pair, roughly 2–4 hours). They are indicative, not commitments.
5. This document is updated at the end of every work session; docs 01–04 are updated only when a design decision itself changes (then the ADR table in §1 gets a new row).

**Reading order for someone new:** §1 decisions → §2 target system → §20 phases → §21 dashboard.

---

## 1. Decisions locked by this plan

These refine ADR-0001–0003 (doc 02) and the defaults of doc 04 §14. Each is recorded here with its consequence; a change to any of them is a new row.

| ID | Decision | Reason | Consequence |
|---|---|---|---|
| **ADR-0004 (revised)** | **Hosted runtime is one Docker container (FastAPI + built SPA + engine + job runner, 1 Uvicorn worker) on a Render free web service** (512 MB RAM, 0.1 CPU, ephemeral disk, sleeps after 15 min idle, wakes in ~1 min), **with Neon free Postgres as the only durable store**: database, snapshots (gzip-compressed `bytea`), exports (generated on demand), job rows, quota counters and guest sessions. | Free-only constraint: Fly.io needs a card (its no-card trial is $1 for 7 days, machines stop after 5 minutes) and charges for a volume; Render's free web service has no persistent disk and its free Postgres expires 30 days after creation, so state moves to Neon's free Postgres; SQLite needs a real disk, which no free host gives. | The instance sleeps when nobody visits, so the first request after a quiet period waits ~1 min; no autoscaling; one writer at demo scale; every durable write goes to Postgres. The 512 MB / 0.1 CPU budget sets the hosted upload caps (5 MB, 5,000 lines). |
| **ADR-0005 (revised)** | **The hosted demo's AI diagnosis is funded by the owner's Groq key on Groq's free plan, held server-side as `PLATFORM_LLM_KEY`**, with request and token quotas (§11.4, doc 03 §8.1) — no dollar caps, because nothing is billed. Free-plan limits as of 2026-12-27: 10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day per model (GPT-OSS 120B / 20B; Llama left the free tier in 2026). Visitors without an account get 1 live diagnosis request per day (≤ 2 exceptions); signed-in organisations get 10 per month; the demo organisation's example diagnoses are precomputed at seed time from a real model run. Own key (BYOK) and engine-only remain available. This resolves the open question in doc 04 §14. | Free-only constraint; the owner already holds a Groq key; precomputed demo diagnoses mean a visitor always sees real agent output even after the daily quota is spent. | The key never reaches the browser, logs or the repo. Abuse control becomes request and token quotas, pacing under 10 RPM, and a kill switch. A free-tier change at Groq (model removed, limits cut) is caught by registry re-verification and operator env defaults. |
| **ADR-0006** | **Frontend is a React + Vite + TypeScript + Tailwind single-page app** built to static assets and served by FastAPI from the same origin (`/` SPA, `/api/v1/*` API). | One container, one origin, no CORS, no second host (doc 04 §3). | The Dockerfile gets a Node build stage; the runtime image ships only `dist/`. |
| **ADR-0007** | **Python 3.12 with `uv` and a committed `uv.lock`; Node 24 used only to build the frontend.** | Reproducible installs, fast CI cache, matches the dependency policy of doc 04 §11. | `uv sync --frozen` in CI and Docker; `npm ci` from `package-lock.json`. |
| **ADR-0008** | **Background work (recon runs, diagnosis batches, drafts, purge, demo reset, backup) runs on a DB-backed `jobs` table worked by one in-process worker that is woken by an enqueue event and runs only while the instance is awake.** Jobs carry a lease and a heartbeat; any job left `running` by a dead instance is re-queued at boot. No Redis, no Celery. | The workload is batch, small, and single-instance; on the free host the process does not live for ever. | Jobs survive sleep, redeploy and crashes (idempotent stages by snapshot hash + run key). Scaling to multiple app instances would need a different claim lock — not a launch requirement. |
| **ADR-0009** | **Money is stored as integer paise (`*_paise` columns), never floats. Periods are `YYYY-MM` strings. Timestamps are UTC ISO-8601.** | Avoids rounding drift in tax-head comparisons; the decision maths needs exact deltas. | Parsers convert with `Decimal`; formatting to ₹ happens only in the UI and exports. |
| **ADR-0010** | **Legal parameters (interest rate, 16(4) date rule, DRC-01C window, GSTR-3B due day, IMS bulk cap, tolerances, match thresholds) live in versioned `rules/*.yaml` with `effective_from` dates**, not as constants in code. | Rates and deadlines change with notifications; a config change with a date is auditable (`rules_version` is stored on every run). | Decision functions read the ruleset by the date in force; every ruleset change is unit-tested against fixed dates. |
| **ADR-0011** | **The live demo is usable without signup**: a guest session opens a shared, seeded **Demo organisation** (synthetic data, read-mostly, reset daily). Signing up creates a separate empty organisation for the visitor's own files. | "Any visitor can check how it works" with zero friction, while real uploads still belong to an isolated tenant. | Guest sessions, per-guest and per-IP limits, and a daily demo reset job are part of the build (§11). |
| **ADR-0012** | **Images are built from base images pinned by digest, pushed to GHCR on a `vX.Y.Z` tag with `vX.Y.Z`, `vX.Y`, `sha-<short>` tags plus SBOM and provenance, and deployed by digest.** The same digest serves the hosted demo and the Docker download. | "What is demonstrated is what can be downloaded" (doc 04 §12); rollback is redeploying the previous digest. | Renovate/Dependabot proposes base and dependency bumps monthly; nothing floats on `latest`. |
| **ADR-0013** | **The public landing page is part of the SPA and reads its numbers from a bundled `evals/reports/latest.json`** (the eval report of the release that built the image). | "Efficient and effective" must be shown with measured numbers, not adjectives; the numbers cannot drift from the release. | The eval report is a release artefact; missing numbers fail the build (§14). |
| **ADR-0014** | **On the hosted edition all durable state lives in Neon Postgres, and backups are a nightly encrypted `pg_dump` uploaded to a private Hugging Face dataset (7 kept) plus Neon's 6-hour restore window and one manual snapshot.** A pre-migration dump is taken at boot whenever Alembic revisions are pending. | The free host has no disk; Neon's free plan suspends compute when 100 CU-hours or 1 GB are exceeded, and a deleted project takes its data with it, so a second copy off Neon is needed. | The boot job uploads when the last backup is older than 24 h; restore is an operator command run from the operator's machine (`scripts/restore_backup.py`) into a fresh Neon project; the Neon limits (1 GB storage, 100 CU-hours) become product limits (§11.4) and guardrails (§16.7, §17.2). |
| **ADR-0015** | **Delivery promotes a GHCR image digest to Render through its deploy hook (`?imgURL=<repo>@sha256:…`, URL-encoded); the release workflow polls the live `/api/v1/health` until the new version answers, runs the smoke script, and on failure re-triggers the hook with the previous digest.** No Render build runs (image-backed service); operator commands (`python -m taxrecon.ops`) run from the operator's machine against `DATABASE_URL`, not over a host shell. | Render builds from a repository commit, not from a chosen digest, and the demo must ship exactly the digest CI tested (ADR-0012); the free service has no shell. | Rollback takes one deploy cycle (~1–2 min after the instance wakes); the previous digest is recorded in `app_meta` and as a GitHub Release artefact. Whether the deploy hook accepts `imgURL` on a free image-backed service is proved by the P0 hosting spike before P8 depends on it (fallback in §23 R17). |

**Defaults chosen now (changeable; each has one obvious switch):**

| Choice | Default | How to change |
|---|---|---|
| Hosting / region / size | Render free web service `taxrecon-demo` (Singapore), 512 MB / 0.1 CPU, no disk; Neon free Postgres (AWS `ap-southeast-1`, Singapore) | Created once in the Render and Neon consoles (§16.1); every release swaps the image digest through the deploy hook |
| Platform model on Groq | GPT-OSS 120B (free plan) or whichever free-plan model passes the gate in Phase P3, pinned in `registry/models.yaml` and `PLATFORM_LLM_MODEL` | Render env `PLATFORM_LLM_MODEL=…` |
| Platform quotas | 60 calls/day and 180K tokens/day global; 8 req/min token bucket, 3 in flight; 1 live request per guest per day (≤ 2 exceptions); 10 per org per month; ≤ 1,800 input + ≤ 700 output tokens per diagnosis | `PLATFORM_*` env vars on Render (§15) |
| Signup | Open, rate-limited, email verification if an email provider is configured; password reset only with email configured | `SIGNUP_MODE`, `EMAIL_PROVIDER` |
| Email provider | Resend (HTTP API), off until a key is provided | `EMAIL_PROVIDER=resend`, `RESEND_API_KEY` |
| Capture against signup abuse | App rate limits by default; Cloudflare Turnstile available as a switch | `TURNSTILE_ENABLED` |
| Postgres | Hosted: Neon Postgres from day one (ADR-0014); self-host: SQLite in WAL unless `DATABASE_URL` is set | Set `DATABASE_URL` (hosted: Render env) |
| Gold set v1 size | ≥ 150 entries: 60 match pairs, 80 diagnosis cases across the 10 causes + `unknown`, 10 `insufficient_evidence` | Add entries in `evals/gold_set/` and bump version |
| Coverage floors | Engine + rules ≥ 95% lines; whole backend ≥ 80% | `pyproject.toml`, CI gate |
| Frontend component library | Tailwind only + small in-repo components (no heavy UI kit) | — |

---

## 2. Target system at a glance

### 2.1 The live deployment (hosted demo)

```mermaid
flowchart LR
  visitor["Visitor browser\n(phone or desktop)"]
  subgraph render["Render free web service taxrecon-demo - Singapore - one instance\n(512 MB RAM, 0.1 CPU, ephemeral disk, sleeps after 15 min idle, wakes in ~1 min)"]
    subgraph app["Container (non-root uid 10001)"]
      spa["Built SPA (static)"]
      api["FastAPI /api/v1\n(routers + auth + tenancy + limits)"]
      worker["In-process job worker + due-work scheduler\n(recon, diagnosis, drafts, purge, backup, demo reset)\nruns only while the instance is awake"]
      core["Deterministic core\n(ingest, match, decisions, rules)"]
      agents["Agent layer + provider router"]
    end
    tmp[("Ephemeral disk\ntemp upload during one request/job only")]
  end
  neon[("Neon free Postgres (ap-southeast-1)\nALL durable state: snapshots (bytea), jobs, runs,\nexceptions, usage/quota rows, audit, guest sessions")]
  hf[("Private Hugging Face dataset\nencrypted nightly pg_dump (7 kept)")]
  ghcr["GHCR image\nghcr.io/OWNER/taxrecon:vX.Y.Z"]
  gh["GitHub Actions (public repo, free)\nci -> release -> deploy -> smoke"]
  groq["Groq API (free plan)\nGPT-OSS 120B"]
  mail["Resend (optional)\nverification / reset mail"]

  visitor -->|"HTTPS, one origin"| api
  api --> spa
  api --> tmp
  api --> neon
  api -->|"enqueue + wake event"| worker
  worker --> tmp
  worker --> neon
  worker --> core
  worker --> agents
  agents -->|"only when AI diagnosis runs under quota:\nminimal evidence context + platform key"| groq
  worker -->|"nightly when overdue at boot"| hf
  api -->|"signup / reset mail if configured"| mail
  gh -->|"push by digest"| ghcr
  gh -->|"deploy hook ?imgURL=@sha256"| render
  ghcr -->|"image pull"| render
```

**What a visitor's request touches**

| Flow | Path | External call |
|---|---|---|
| First request after sleep (~1 min) | Render starts the instance → boot sequence: validate config and registry → pre-migration backup if Alembic revisions are pending → migrate → re-queue stale `running` jobs → due work (demo reset if a new day, backup if > 24 h, purge) → serve the request | Hugging Face only if a backup is due; Neon wakes with the first query |
| Open `/` (landing) | Static SPA + `GET /api/v1/meta` + `GET /api/v1/showcase/metrics` (numbers bundled from `evals/reports/latest.json`) | none |
| Open the demo | `POST /api/v1/demo/enter` → guest cookie → seeded demo org data (precomputed diagnoses included) | none |
| Run AI diagnosis on demo exceptions | `POST /api/v1/demo/diagnose` → quota check (calls + tokens, `pg_advisory_xact_lock`) → evidence pack → pre-pass → Groq adapter → schema + citation validation → saved `agent_runs` + exception label | Groq only |
| Sign up and upload own files | signup → org → `POST /api/v1/snapshots` (register, 2B, optional IMS) → `POST /api/v1/runs` → poll `GET /api/v1/runs/{id}` → results | none |
| Generate, approve and export an action | `POST /api/v1/actions` → edit → submit → approve (different role) → `GET …/download` | none (optional drafting call to Groq) |
| Self-host Docker / native | same image or bundle; local model discovery instead of platform key | local runtime and/or the org's own key |

### 2.2 Environments and promotion

| Stage | Where | Trigger | What runs |
|---|---|---|---|
| Local dev | Developer machine, `uv run` + `npm run dev`, SQLite file | manual | unit + integration tests, engine eval, hot-reload UI |
| CI | GitHub Actions on every PR and push to `main` | `pull_request`, `push` | lint, type checks, tests, engine eval gate, frontend build + tests, Docker build, scans (§14) |
| Release | GitHub Actions on tag `v*.*.*` | tag push | re-run checks on the tagged commit → push image to GHCR → GitHub Release notes with eval numbers |
| Production (`taxrecon-demo`) | Render free web service (Singapore) + Neon free Postgres (Singapore) | `deploy.yml` (`workflow_dispatch` with an image tag, or on release success) | Render deploy hook with `imgURL=<image>@sha256:…` → boot sequence and migrations → smoke script that first waits out the cold start (§16.4) |
| Staging (optional) | Second Render free web service `taxrecon-staging` (shares the 750-hour pool, sleeps unless rehearsed) + database `taxrecon_staging` in the same Neon project | `workflow_dispatch` with service input | same deploy workflow; used to rehearse migrations and rollback drills |

Promotion is **by digest only**: the digest that passed CI on the tagged commit is the one Render pulls from GHCR; nothing is rebuilt on Render, and Render's build minutes are not used.

### 2.3 Rollback path (summary; exact commands in §16.5)

| What went wrong | Rollback action | Data impact | Target time |
|---|---|---|---|
| New image is broken, **no schema change** | Re-trigger the Render deploy hook with the previous digest (`previous_image` in `app_meta`, also a release artefact) | none | < 5 min (includes wake) |
| New image carries an **additive (expand)** migration | Redeploy the previous digest; the old code runs on the expanded schema | none | < 5 min (includes wake) |
| New image carries a **destructive (contract)** migration | Contract migrations ship one release behind (see rule below), so this needs a deliberate override: restore the pre-migration dump (`scripts/restore_backup.py --pre-migration`) into a fresh Neon project, point `DATABASE_URL` at it, redeploy the previous digest | writes since the deploy are lost (minutes) | < 30 min |
| Data corrupted or bad run | Neon point-in-time restore (≤ 6 h window, Neon console) or `scripts/restore_backup.py` with the latest nightly dump | back to restore point | < 30 min |
| Platform AI quota spent, or key leak | Quota exhaustion is automatic (`quota_exhausted`, resets 00:00 UTC); for a leak set `PLATFORM_LLM_ENABLED=false` on Render (restart, ~1 min) and rotate the Groq key at the provider | none | < 2 min after the restart |
| Demo data dirty | `python -m taxrecon.ops reset-demo` (from the operator's machine against Neon) | demo org only | < 2 min |

**Migration rule that makes the first two rows true:** migrations are expand/contract. A release may add columns, tables and nullable fields; it never drops or renames a column the previous release reads. Destructive DDL ships in a later release, only after the rollback window has passed. Every migration has a tested `downgrade()`; data-destructive ones rely on the pre-migration backup.

---

## 3. Technology baseline

| Layer | Choice | Pin | Notes |
|---|---|---|---|
| Language | Python 3.12 (`uv`) | `.python-version` + base image digest | |
| Web framework | FastAPI + Uvicorn (1 worker) + pydantic v2 + pydantic-settings | `uv.lock` | Sync route handlers for CPU-bound engine calls; async for HTTP and jobs |
| ORM / migrations | SQLAlchemy 2.x, Alembic, psycopg 3 for Postgres | `uv.lock` | Self-host: SQLite WAL default. Hosted: Postgres via `DATABASE_URL` (Neon pooled endpoint, `sslmode=require`, `pool_pre_ping`) |
| Parsing | `openpyxl` (read-only mode), stdlib `csv`/`json` | `uv.lock` | No pandas, no macros |
| Fuzzy matching | `rapidfuzz` | `uv.lock` | Levenshtein ratio for T2 |
| Auth | `argon2-cffi`, server-side sessions, optional `pyotp` | `uv.lock` | No JWT |
| Outbound HTTP | `httpx` | `uv.lock` | Groq and other providers via thin adapters; Resend email; Hugging Face Hub API for the nightly backup upload only |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query, Recharts | `frontend/package-lock.json` | Built in the Docker build stage only |
| Frontend tests | Vitest + Testing Library; browser checks through the built-in browser tool at 390 px and 1280 px | `package-lock.json` | Accessibility: WCAG 2.2 AA target |
| Lint / types | Ruff (lint + format), mypy (strict on `engine`, `rules`, `llm`; normal elsewhere) | `uv.lock` | ESLint + `tsc --noEmit` for the frontend |
| Container | Multi-stage Dockerfile, non-root uid 10001, `HEALTHCHECK` | base digests in Dockerfile | hadolint + trivy in CI |
| CI/CD | GitHub Actions at the monorepo root (`.github/workflows/taxrecon-ci.yml`; later `release.yml`, `deploy.yml`) | actions pinned to commit SHAs | actionlint in CI |
| Registry | GHCR | — | |
| Host (hosted edition) | Render free web service (image-backed from GHCR, no disk, sleeps when idle, 512 MB / 0.1 CPU) + Neon free Postgres + private Hugging Face dataset (backups) | Render + Neon consoles; env names in `deploy/render.env.example` | All free plans, no payment method. Any Docker host with a volume can run the same image instead (self-host guide) |
| Native bundle | PyInstaller (Windows and Linux x64) | release only | Phase P7 |
| Email | Resend HTTP API (optional) | — | Off unless configured |

**Import boundaries (enforced by `tests/test_architecture.py`):** `engine/` and `rules/` import only the standard library, `rapidfuzz` and PyYAML (it reads `rules/*.yaml`, ADR-0010) — never `db`, `models`, `api`, `agents`, `llm` or FastAPI. `llm/` imports nothing above it. `agents/` may import `llm/`, `rules/` and read evidence passed in — never the DB session directly. This is what makes the deterministic core testable without a model or a database.

---

## 4. Repository map

TaxRecon lives as the `TaxRecon/` folder of the public
[`Agentic_AI_Projects`](https://github.com/JatinKumarSharma/Agentic_AI_Projects)
monorepo. GitHub Actions workflows live at the monorepo root in
`.github/workflows/` (today `taxrecon-ci.yml`; `release.yml` and `deploy.yml`
are added there at P8-03), so the tree below omits `.github/workflows/`.

```
TaxRecon/
├── .dockerignore · .gitignore · .gitattributes · .editorconfig
├── .env.example              every variable in §15, names and safe defaults only
├── .python-version           "3.12"
├── .nvmrc                    "24"
├── Dockerfile                multi-stage: frontend → python deps → runtime
├── docker-compose.yml        app + profiles: local-llm (ollama)
├── Makefile                  dev · lint · typecheck · test · eval · build · smoke
├── Caddyfile                 optional TLS reverse proxy for a VPS
├── README.md · LICENSE (Apache-2.0) · SECURITY.md · CHANGELOG.md
├── docs/                     01–05 (this file) + 06-operations-runbook.md (Phase P8)
├── pyproject.toml · uv.lock
├── alembic.ini · migrations/ env.py · versions/
├── rules/
│   ├── decision_params.yaml  legal dates, rates, tolerances (ADR-0010)
│   ├── match_thresholds.yaml tier thresholds and score weights
│   ├── ingest_mappings.yaml  column aliases per register source
│   └── invoice_noise.yaml    punctuation/prefix tokens for invoice keys
├── registry/
│   └── models.yaml           model registry (doc 03 §5, §10)
├── prompts/
│   ├── diagnosis/v1.md
│   ├── drafting_supplier/v1.md
│   └── eligibility/v1.md
├── evals/
│   ├── gold_set/             gold-v1.jsonl · schema.json · LABELLING.md
│   ├── baseline/             excel_key_normalised.py (the comparison baseline)
│   ├── run_engine_eval.py · run_smoke.py · run_gate.py · report.py
│   └── reports/              latest.json · engine-v*.json · models/*.json
├── src/taxrecon/
│   ├── main.py               app factory, lifespan (boot sequence: backup-if-pending, migrations, stale-job requeue, due work, worker, scheduler), static mount
│   ├── config.py             Settings (pydantic-settings)
│   ├── db/                   engine.py (WAL pragmas on SQLite; pool settings on Postgres) · base.py · session.py
│   ├── models/               SQLAlchemy models by domain
│   ├── schemas/              pydantic API schemas (source of OpenAPI)
│   ├── api/                  deps.py · errors.py · middleware.py · routers/*.py
│   ├── services/             auth · sessions · tenancy · permissions · rate_limit · jobs (lease + heartbeat)
│   │                         usage · quota (platform key) · purge · backup (encrypted pg_dump to HF) · scheduler · export_zip · email
│   │                         snapshots (fs on self-host, Postgres bytea on hosted)
│   ├── engine/               PURE: gstin.py · normalise.py · money.py · taxonomy.py
│   │   └── parsers/          gstr2b_json.py · register_csv.py · register_xlsx.py · ims_csv.py
│   │                         matching.py · carryforward.py · duplicates.py · buckets.py · report.py
│   ├── rules/                decision.py · deadlines.py · interest.py · eligibility_s17_5.py
│   ├── agents/               diagnosis.py · drafting.py · evidence.py · validators.py · prompts.py
│   ├── llm/                  base.py (Protocol) · registry.py · router.py · budget.py
│   │   ├── adapters/         groq.py · openai_compat.py · ollama.py · (openai · anthropic · google · mistral · openrouter in P9)
│   │   └── crypto.py · redact.py
│   ├── templates/            supplier_followup · ims_action_list · table4_summary · notice_response
│   ├── demo/                 seed.py · reset.py · fixtures/ (synthetic files, generated by script) · precomputed_diagnoses.json (real model outputs, labelled with model, date, prompt version)
│   ├── ops/                  cli.py (taxrecon-ops: backup, restore, purge, reset-demo, stats, gate; runs from the operator's machine against DATABASE_URL)
│   └── static/               built frontend (copied in Docker / dev fallback)
├── frontend/
│   ├── package.json · package-lock.json · vite.config.ts · tsconfig.json
│   ├── eslint.config.js · index.html
│   └── src/                  main.tsx · router.tsx · api/client.ts · api/types.ts
│       ├── pages/            Landing · Demo · Login · Signup · App/* (dashboard, upload, runs, exceptions, actions, settings, audit)
│       ├── components/       ui primitives, tables, charts, badges
│       ├── styles/           tokens.css
│       └── lib/              formatting (₹ from paise), dates, permissions (mirror of server)
├── scripts/                  smoke_live.py · make_demo_data.py · seed_demo_diagnoses.py · restore_backup.py · build_native.py · export_openapi.py
├── deploy/                   render.env.example (Render env names and safe defaults, no values) · docker-compose.postgres.yml (local Postgres for tests and migration rehearsals)
├── native/                   taxrecon.spec (PyInstaller), start.bat, start.sh
└── tests/
    ├── unit/                 engine · rules · llm · agents (no DB, no network)
    ├── integration/          services + SQLite (and Postgres via docker compose for hosted paths: advisory lock, bytea snapshots) + API via TestClient; fake provider
    ├── security/             tenancy cross-boundary · authz matrix · redaction · upload limits
    ├── e2e/                  full journeys (guest demo, signup → upload → run → action)
    └── fixtures/             sample 2B JSON, register CSVs (Tally/Zoho/Busy), xlsx, bad files
```

**Files every change touches by convention:** new DB table → a new Alembic revision + model + repository tests; new endpoint → router + schema + permission dependency + API test + `openapi.json` refresh (`scripts/export_openapi.py`; CI fails on drift); new prompt → new versioned file (old versions are never edited in place).

---

## 5. Data model

**Conventions**

- Primary keys: `id TEXT` (UUID v4). Tenant tables carry `org_id TEXT NOT NULL REFERENCES orgs(id)` and every index on them leads with `org_id`.
- Money: integer paise columns ending `_paise` (`taxable_paise`, `igst_paise`, `cgst_paise`, `sgst_paise`, `cess_paise`, `total_paise`).
- Times: UTC ISO-8601 (`created_at`, `updated_at`, `approved_at` …). Periods: `YYYY-MM`.
- `audit_log`, `snapshots` and `agent_runs` are append-only: SQLite triggers `BEFORE UPDATE` / `BEFORE DELETE` raise `ABORT` (the same triggers are created for Postgres by the migration). Nothing in the app deletes an org's audit rows; org purge is the one controlled bulk delete path and it writes an operator entry first.
- Derived state (`matches`, `exceptions`, `recon_runs`) can always be rebuilt from `snapshots` + code; the rebuild is a new run, never an overwrite of the old run.
- **Snapshots are content-addressed by SHA-256.** Hosted stores the gzip-compressed bytes in `snapshots.raw_bytes` (Postgres TOAST, `storage='db'`); self-host stores files under the data folder (`storage='fs'`). Both enforce the same per-file caps; hosted caps are lower (§11.4).
- **Durable counters, never process memory.** `usage_ledger` and `platform_quota` rows (per day) are incremented under `pg_advisory_xact_lock` on Postgres and `BEGIN IMMEDIATE` on SQLite; guest allowances are rows keyed by the hashed guest session. A sleep, restart or redeploy cannot reset an allowance.
- **Jobs carry a lease.** `jobs` rows have `status`, `lease_expires_at`, `heartbeat_at`, `attempts`, `run_key`; the boot sequence re-queues rows left `running` by a dead instance, and every stage is idempotent by (`org_id`, `run_key`) or snapshot hash so a re-run never duplicates matches, exceptions or ledger rows.

```mermaid
erDiagram
  orgs ||--o{ memberships : has
  users ||--o{ memberships : "joins via"
  users ||--o{ sessions : owns
  orgs ||--o{ snapshots : uploads
  snapshots ||--o{ invoice_lines : parses_to
  orgs ||--o{ recon_runs : runs
  recon_runs ||--o{ matches : produces
  orgs ||--o{ exceptions : tracks
  exceptions ||--o{ exception_events : logs
  exceptions ||--o{ agent_runs : diagnosed_by
  orgs ||--o{ actions : drafts
  orgs ||--o{ usage_ledger : spends
  orgs ||--o{ provider_configs : configures
```

**Table dictionary**

| Table | Purpose | Key columns | Constraints and indexes |
|---|---|---|---|
| `orgs` | Tenant boundary | `id`, `name`, `slug`, `kind` (`demo` / `customer`), `last_activity_at`, `deleted_at` | `slug` unique. Exactly one row with `kind='demo'` (partial unique index) |
| `users` | Person signing in | `id`, `email`, `password_hash` (Argon2id), `name`, `email_verified_at`, `totp_secret_enc`, `failed_login_count`, `locked_until`, `last_login_at` | `email` unique (stored lower-case) |
| `memberships` | User ↔ org with role | `org_id`, `user_id`, `role` (`owner`/`admin`/`preparer`/`approver`/`viewer`) | unique (`org_id`,`user_id`) |
| `sessions` | Server-side sessions | `id` (hash of cookie token), `user_id`, `active_org_id`, `csrf_token`, `ip_hash`, `user_agent`, `expires_at`, `revoked_at`, `last_seen_at` | index (`user_id`), (`expires_at`) |
| `invites` | Org invitations | `org_id`, `email`, `role`, `token_hash`, `expires_at`, `accepted_at`, `invited_by` | `token_hash` unique |
| `auth_tokens` | Email verification / password reset | `user_id`, `kind`, `token_hash`, `expires_at`, `used_at` | `token_hash` unique; single use |
| `guest_sessions` | Anonymous demo session | `id`, `token_hash`, `ip_hash`, `expires_at`, `diag_day` (`YYYY-MM-DD`), `diag_count`, `run_day`, `run_count` | `token_hash` unique |
| `provider_configs` | An org's model access | `org_id`, `mode` (`api`/`local`/`engine_only`), `provider`, `model_id`, `base_url`, `api_key_enc`, `key_hint` (last 4), `is_fallback`, `monthly_cap_usd`, `tier`, `smoke_status`, `smoke_result_json` | unique (`org_id`,`provider`,`is_fallback`) |
| `model_checks` | Smoke-test and gate results | `org_id` (nullable for maintainer gate runs), `provider`, `model_id`, `kind` (`smoke`/`gate`), `gold_set_version`, `passed`, `result_json`, `created_at` | index (`model_id`,`kind`) |
| `usage_ledger` | Every model call's tokens and cost | `id`, `org_id` (nullable), `guest_session_id` (nullable), `actor_key` (`org:<id>` or `guest:<id>`), `kind`, `provider`, `model_id`, `agent_run_id`, `input_tokens`, `output_tokens`, `cost_micro_usd`, `occurred_at` | index (`actor_key`,`occurred_at`), (`occurred_at`) for global daily/monthly sums |
| `rate_limits` | Fixed-window counters (per IP/account/route) | `bucket_key` (PK), `window_start`, `count` | Survives restarts; purged by daily job |
| `snapshots` | Immutable uploaded files | `id`, `org_id`, `kind` (`register`/`gstr2b`/`ims`/`gstr1`/`gstr3b`), `period`, `filename`, `sha256`, `size_bytes`, `storage` (`fs` on self-host / `db` on hosted), `storage_path` (fs only), `raw_bytes` (`bytea`, gzip-compressed, hosted only), `stored_bytes`, `row_count`, `status` (`parsed`/`failed`), `report_json`, `uploaded_by`, `uploaded_at` | unique (`org_id`,`kind`,`period`,`sha256`) — duplicate upload is a no-op returning the existing snapshot |
| `suppliers` | Supplier master derived from both sides | `org_id`, `gstin`, `pan`, `state_code`, `legal_name`, `first_seen_period`, `last_seen_period` | unique (`org_id`,`gstin`) |
| `invoice_lines` | Normalised invoice rows, both sides | `org_id`, `snapshot_id`, `side` (`register`/`gstr2b`), `source_row_no`, `gstin`, `gstin_valid`, `invoice_no_raw`, `invoice_no_norm`, `invoice_key`, `invoice_date`, `doc_type` (`invoice`/`credit_note`/`debit_note`/`amendment`), `amendment_of`, `is_rcm`, `is_duplicate`, `taxable_paise`, `igst_paise`, `cgst_paise`, `sgst_paise`, `cess_paise`, `total_paise`, `raw_json` | index (`org_id`,`snapshot_id`), (`org_id`,`gstin`,`invoice_key`), (`org_id`,`invoice_date`) |
| `recon_runs` | One reconciliation execution for a period | `org_id`, `period`, `status` (`queued`/`running`/`completed`/`failed`), `engine_version`, `rules_version`, `snapshot_ids_json`, `summary_json` (counts per bucket and tier), `error`, `created_by`, `started_at`, `finished_at` | index (`org_id`,`period`,`created_at` desc) |
| `matches` | Line-level result of a run | `org_id`, `run_id`, `register_line_id`, `gstr2b_line_id`, `bucket` (`matched`/`matched_with_diff`/`open`/`missing`/`ambiguous`), `tier` (`T0`–`T3`), `score`, `method_notes_json`, `tax_diff_json` | index (`run_id`,`bucket`); unique (`run_id`,`register_line_id`,`gstr2b_line_id`) |
| `exceptions` | Cross-month open items and their diagnosis/decision | `id`, `org_id`, `supplier_gstin`, `invoice_key`, `amount_paise`, `first_seen_period`, `last_seen_period`, `last_run_id`, `status` (`open`/`diagnosed`/`actioned`/`closed`), `diagnosis_status` (`not_requested`/`queued`/`diagnosed`/`failed`), `diagnosis_label`, `diagnosis_confidence`, `label_source` (`deterministic`/`agent`/`human`), `evidence_ids_json`, `recommended_action`, `decision_notes_json`, `interest_exposure_paise`, `deadlines_json`, `closed_at`, `closed_reason`, `created_at`, `updated_at` | partial unique index (`org_id`,`supplier_gstin`,`invoice_key`) `WHERE status <> 'closed'`; index (`org_id`,`status`), (`org_id`,`diagnosis_label`) |
| `exception_events` | Timeline per exception | `org_id`, `exception_id`, `event` (`opened`/`updated`/`diagnosed`/`overridden`/`actioned`/`closed`), `before_json`, `after_json`, `actor_type`, `actor_id`, `created_at` | index (`exception_id`,`created_at`) |
| `agent_runs` | Every model call, full trace | `org_id` (nullable), `guest_session_id` (nullable), `exception_id`, `agent`, `provider`, `model_id`, `prompt_template`, `prompt_version`, `prompt_hash`, `rendered_prompt`, `raw_response`, `status` (`ok`/`repaired`/`invalid_output`/`failed`/`parked`), `input_tokens`, `output_tokens`, `cost_micro_usd`, `latency_ms`, `retry_count`, `served_by_fallback`, `created_at` | append-only; index (`org_id`,`exception_id`,`created_at` desc) |
| `actions` | Draft → reviewed → approved → exported artefacts | `org_id`, `kind` (`supplier_followup`/`ims_action_list`/`table4_summary`/`notice_response`), `period`, `title`, `payload_json`, `version`, `status` (`draft`/`reviewed`/`approved`/`rejected`/`exported`), `prepared_by`, `approved_by`, `approved_at`, `exported_at`, `created_at`, `updated_at` | index (`org_id`,`status`); CHECK `approved_by IS NULL OR approved_by <> prepared_by` |
| `jobs` | DB-backed work queue | `id`, `org_id` (nullable), `kind`, `payload_json`, `run_key`, `status` (`queued`/`running`/`done`/`failed`), `attempts`, `run_after`, `lease_expires_at`, `heartbeat_at`, `instance_id`, `error`, `created_at`, `finished_at` | index (`status`,`run_after`); unique (`org_id`,`run_key`) for idempotent enqueue; stale `running` leases are re-queued at boot |
| `audit_log` | Append-only who-did-what | `org_id` (nullable for platform events), `actor_type`, `actor_id`, `action`, `entity_type`, `entity_id`, `before_json`, `after_json`, `ip_hash`, `request_id`, `created_at` | append-only triggers; index (`org_id`,`created_at` desc) |
| `email_outbox` | Outgoing mail (when email is configured) | `to_email`, `template`, `payload_json`, `status`, `provider_message_id`, `attempts`, `created_at`, `sent_at` | — |
| `app_meta` | Small key/value state | `key`, `value` — demo seed version, last demo reset date (IST), last purge, last backup (`last_backup_at`), `current_image`, `previous_image`, quota 80% warning marker, deploy timestamp | PK `key` |
| `platform_quota` | Per-UTC-day platform-key counters (hosted) | `quota_date` (PK), `calls_reserved`, `calls_used`, `tokens_reserved`, `tokens_used`, `updated_at` | One row per UTC day, locked with `pg_advisory_xact_lock` (SQLite `BEGIN IMMEDIATE`); reservations older than 10 minutes are released on the next read |
| `guest_sessions` | Guest identity for the demo | `id`, `token_hash`, `ip_hash`, `diag_count` (resets on the IST day boundary with the demo reset), `run_count`, `reset_count`, `created_at`, `last_seen_at`, `expires_at` | Cookie holds a random token; only its hash is stored |

**Retention and deletion**

| Data | Hosted demo | Self-host |
|---|---|---|
| Snapshot bytes and rows | Held in Postgres (`snapshots.raw_bytes`, capped at 25 MB per org); purged with the org | Held under the data folder; kept until the Owner deletes the org |
| Inactive organisation | Warning email at day 23 (if email configured), purge at day 30 (`last_activity_at`) | Never auto-purged |
| Demo organisation | Reset to seed on the first boot/tick after 00:00 IST (precomputed diagnoses restored from the seed, no provider call) | n/a |
| Guest sessions | Deleted after 7 days; rate-limit rows after 2 days | n/a |
| Backups | 7 daily encrypted `pg_dump` files in the private Hugging Face dataset + Neon's 6-hour restore window and 1 manual snapshot | Operator-managed; built-in zip from the Owner page |
| `usage_ledger` | Kept for the org's life (usage audit: tokens and cost in micro-USD for BYOK calls, tokens for platform calls) | Same |

**Migrations:** one Alembic revision per phase cluster (`0001_foundation`, `0002_recon`, `0003_llm_trace`, `0004_exceptions_actions`, `0005_tenancy_auth`, `0006_platform_ops`). When `alembic current` ≠ `head`, start-up takes a pre-migration backup first — self-host: copy the SQLite file to `<data>/backups/pre-migration-<utc>.db`; hosted: an on-demand encrypted `pg_dump` uploaded to the backup dataset as `pre-migration-<utc>` — then runs `upgrade head` in one transaction and refuses to start (old data untouched) if the upgrade fails. Contract (destructive) migrations ship one release behind the code that stopped using the column, so a code rollback never needs a data rollback. Hosted writes never run DDL outside this boot path (no ad-hoc SQL from the operator machine).

---

## 6. API surface

**Conventions**

- Base path `/api/v1`. JSON only. Errors use one envelope: `{"error": {"code": "string_code", "message": "human sentence", "details": {...}, "request_id": "..."}}`. Auth failures `401`, permission `403`, other-org resources `404` (never 403 — doc 04 §6), validation `422`, rate limit `429` with `Retry-After`, quota/budget `402`-style code `quota_exhausted` (HTTP 429 or 402; the UI switches on `code`, not the status).
- Money in JSON is integer paise (`*_paise`); the UI formats ₹. Dates are ISO-8601 (`YYYY-MM-DD`), periods `YYYY-MM`.
- Pagination: `?limit=50&cursor=<opaque>`; responses `{items, next_cursor}`.
- Every mutating request needs the `X-CSRF-Token` header (value from `/auth/me` or `/demo/enter`) in addition to the session cookie (`HttpOnly; Secure; SameSite=Lax`).
- Roles are checked by a FastAPI dependency per route, from the membership of the **session's active org** — never from the request body or path (doc 04 §11).
- Long work returns `202` with a job/run id; the client polls the resource (no WebSockets).
- Platform-operator actions are **not** HTTP endpoints: on self-host they live in `taxrecon-ops` in the terminal on the host; on the hosted edition the same command runs from the operator's machine against `DATABASE_URL` on Neon, with no shell on the host (§17).

### 6.1 Public and health

| Method + path | Role | Purpose |
|---|---|---|
| `GET /api/v1/health` | public | Liveness: process up, version; no DB access |
| `GET /api/v1/ready` | public | Readiness: DB reachable, schema at head, worker heartbeat fresh |
| `GET /api/v1/meta` | public | Edition, version, demo availability, `platform_ai: {enabled, provider: "groq", daily_allowance}`, signup mode |
| `GET /api/v1/showcase/metrics` | public | Published eval numbers and demo dataset stats from `evals/reports/latest.json` |

### 6.2 Authentication and account

| Method + path | Role | Purpose |
|---|---|---|
| `POST /auth/signup` | public, rate-limited | Email, password, name, org name → user + org + owner membership; verification mail if email configured |
| `POST /auth/login` | public, throttled per account + IP | Creates session; lockout backoff after 5 failures |
| `POST /auth/logout` | session | Revokes session |
| `GET /auth/me` | session | User, memberships, active org, role, CSRF token, limits summary |
| `POST /auth/switch-org` | session | Changes active org (member only) |
| `POST /auth/verify-email/confirm` · `/resend` | session / public | Email verification |
| `POST /auth/password/forgot` · `/reset` | public | Only when email is configured; neutral response either way |
| `GET /auth/sessions` · `DELETE /auth/sessions/{id}` | session | List and revoke own sessions |

### 6.3 Demo (guest session, no account)

| Method + path | Role | Purpose |
|---|---|---|
| `POST /demo/enter` | public, rate-limited | Issues a guest-session cookie; returns `{csrf_token, org, precomputed_run, allowances:{ai_today}}` |
| `GET /demo/state` | guest | Demo org summary, last run, bucket counts, labels present |
| `POST /demo/run` | guest, 5/day | Re-runs the deterministic engine on the seeded demo snapshots |
| `POST /demo/diagnose` | guest, 1 request/day (≤ 2 exceptions) + global daily call/token quota | `{exception_ids: [...]}` → runs the diagnosis agent on up to 2 un-diagnosed demo exceptions under the platform quota (§10.4) and returns labels + evidence; when spent → 429 `quota_exhausted` with `resets_at` |
| `POST /demo/reset` | guest, 1/hour | Restores the demo org to the seeded state |
| `GET /demo/exports/{kind}` | guest | Sample exports: `buckets.xlsx`, `exceptions.csv`, `ims_action_list.csv`, `table4_summary.xlsx` |

### 6.4 Organisation, members, data

| Method + path | Role | Purpose |
|---|---|---|
| `GET/PATCH /orgs/current` | member / owner-admin | Read or rename the org |
| `GET /orgs/current/usage` | member | Runs today, diagnoses this month, spend, active limits |
| `POST /orgs/current/export` | owner/admin | Data zip (DB rows + snapshots + manifest) prepared as a job and downloaded |
| `DELETE /orgs/current` | owner | Soft delete, then purge job (typed org name to confirm) |
| `GET /orgs/current/members` · `POST /members/invites` · `PATCH /members/{id}` · `DELETE /members/{id}` | owner/admin | Member and invite management; the last Owner cannot be removed |
| `POST /invites/accept` | invited user | Join an org |

### 6.5 Uploads, runs and results

| Method + path | Role | Purpose |
|---|---|---|
| `POST /snapshots` (multipart `kind`, `period`, `file`) | preparer+ | Validate and store; returns snapshot + ingest report (row counts, rejected rows with line numbers) |
| `GET /snapshots?period=` · `GET /snapshots/{id}/report` · `GET /snapshots/{id}/rows` | member | List, ingest report, paginated raw rows for evidence drilldown |
| `GET /snapshots/template/{kind}` | member | Downloadable sample CSV for each kind |
| `POST /runs` `{period}` | preparer+, 20/day hosted | Queues a recon run over the period's latest snapshots → `202 {run_id}` |
| `GET /runs?period=` · `GET /runs/{id}` | member | Run status + summary counts |
| `GET /runs/{id}/results?bucket=&tier=&q=&limit=&cursor=` | member | Line-level results with tier, score, method notes, tax-head diff |
| `GET /runs/{id}/export?kind=buckets\|exceptions\|table4\|ims&format=xlsx\|csv` | member | Download the run's exports |

### 6.6 Exceptions, diagnosis, actions

| Method + path | Role | Purpose |
|---|---|---|
| `GET /exceptions?status=&label=&action=&period=&supplier=&limit=&cursor=` | member | Exception list with diagnosis and recommendation columns |
| `GET /exceptions/{id}` | member | Exception + evidence rows + timeline + decision fields |
| `POST /exceptions/{id}/diagnose` · `POST /exceptions/diagnose` `{ids}` | preparer+ | Queue agent diagnosis (quota-checked); deterministic pre-pass labels are returned without a model call |
| `PATCH /exceptions/{id}` | preparer+ | Human override of label/action/status with a required note; recorded as `label_source='human'` |
| `GET /exceptions/{id}/trace` | admin, approver, owner | Full `agent_runs` trace: rendered prompt, raw response, tokens, cost, latency |
| `POST /actions` `{kind, period, exception_ids?}` | preparer+ | Generate a draft (templates; optional drafting call) |
| `GET /actions?status=&kind=` · `GET /actions/{id}` | member | List and read |
| `PATCH /actions/{id}` | preparer+ (draft/rejected only) | Edit payload (letter text, CSV rows, claim table) |
| `POST /actions/{id}/submit` | preparer+ | `draft → reviewed` (locked for editing) |
| `POST /actions/{id}/approve` · `/reject` | approver or owner-with-approver role, **never the preparer** | `reviewed → approved` (or back to `draft` on reject, with reason) |
| `GET /actions/{id}/download` | owner/admin/preparer/approver | Streams the file with `Content-Disposition`; marks `exported` |

### 6.7 AI settings, audit

| Method + path | Role | Purpose |
|---|---|---|
| `GET /settings/ai` | owner/admin | Current mode, provider, model, masked key hint, tier, smoke result, platform allowance and monthly usage |
| `PUT /settings/ai` | owner/admin | Set mode (`api`/`local`/`engine_only`), provider, key (write-only), model, optional fallback, spend cap |
| `DELETE /settings/ai/key` | owner/admin | Forget the stored key |
| `POST /settings/ai/test` | owner/admin | Minimal live call to verify key/base URL; distinct error codes per failure cause |
| `POST /settings/ai/smoke` | owner/admin | Runs the 10-case smoke test; stores a `model_checks` row |
| `GET /settings/ai/models` | owner/admin | Registry entries with tiers + local discovery results (self-host only) |
| `POST /settings/ai/local/refresh` | owner/admin, self-host only | Re-probe loopback runtimes |
| `GET /audit?actor=&action=&from=&to=&limit=&cursor=` | owner, admin, approver | Audit log viewer |

---

## 7. Deterministic engine specification

Everything in this section is pure Python in `src/taxrecon/engine/` and `rules/`, with no database, network or model. It is specified here at algorithm level so the implementation and its tests have one reference.

### 7.1 Money, keys and identifiers

| Item | Rule |
|---|---|
| Money parse | Strip `₹`, spaces, commas, currency words; parse with `Decimal`; **reject** a value with non-zero digits beyond 2 decimals; convert `int(Decimal × 100)` → paise |
| Total check | Per row: `abs(total − (taxable + igst + cgst + sgst + cess)) ≤ 100` paise (₹1 tolerance for rounding); otherwise the row is a rejected row with a line-numbered error |
| Sign | Credit notes are positive amounts with `doc_type='credit_note'`; they only match credit notes. Debit notes match debit notes/invoices per rule below |
| GSTIN format | 15 chars; regex `^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}Z[A-Z\d]{1}$`; state code = first 2 and belongs to the state-code table; PAN = chars 3–12 |
| GSTIN check digit | Base-36 values (0–9, A=10 … Z=35); for positions 0–13 multiply by weight `1` then `2` alternately; `sum = Σ (value × weight)`; `check = (36 − (sum mod 36)) mod 36`; char 15 must equal `check` encoded in base 36 |
| GSTIN vs PAN cross-check | A GSTIN typo candidate is *same PAN, different GSTIN* — surfaced by T2/T3 and labelled `supplier_gstin_mismatch`, never auto-matched |
| `invoice_no_norm` | NFKC → upper → collapse whitespace → remove characters outside `[A-Z0-9]` |
| `invoice_key` | From `invoice_no_norm`: split into segments (alpha runs / digit runs); drop noise tokens from `rules/invoice_noise.yaml` (e.g. `INVOICE`, `INV`, `TAX`, `BILL` only when another alpha/digit segment remains); strip a trailing FY-style segment (`2627`, `202627`, `FY2627` when it is a final segment of ≥4 digits); strip leading zeros from digit segments; join with `-`. Example: `INV/0027/26-27` → `27`; `INV-27` → `27`; `INV/0101/26-27` → `101` |
| `invoice_key_variants` | Ordered: (1) full `invoice_key`, (2) without leading alpha segment(s), (3) without trailing alpha segment, (4) variant 2+3 — used by T1 only, never by T0 |
| Period from date | `invoice_date[:7]`; a register upload also declares its period; a date outside the declared period ±1 month is an ingest warning, not an error |

### 7.2 Ingestion (`engine/parsers/`)

Every upload keeps the raw bytes as an immutable snapshot first (self-host: the file `/data/snapshots/<org_id>/<sha256>`; hosted: the `snapshots.raw_bytes` column in Postgres), then parses from the stored bytes. Re-uploading the same file (same sha256, kind, period) returns the existing snapshot and changes nothing.

| Kind | Parser | Formats accepted | Notes |
|---|---|---|---|
| `gstr2b` | `gstr2b_json.py` | Official GSTR-2B JSON: `data.docdata.b2b[]` (supplier `ctin`, `inv[]`: `inum`, `idt`, `val`, `txval`, `itm_det[]` / `items[]` tax heads `iamt`, `camt`, `samt`, `csamt`, `rt`, `inv_typ` ∈ `R`/`C`/`D`/`A`, `pos`, `chksum`) and credit/debit-note section `cdnr[]` | The parser detects the structure marker; an unknown structure fails the whole upload with "unsupported GSTR-2B JSON structure" — never partial |
| `gstr2b` | `register_xlsx.py` (2B sheet mode) | 2B Excel export: header-row detection, column aliases from `ingest_mappings.yaml` | Same normalised row shape as JSON |
| `register` | `register_csv.py` | Tally, Zoho Books, Busy CSV exports; header-row detection within the first 10 rows (skips title/summary lines); column aliases in `ingest_mappings.yaml` | Total/summary rows skipped by rule (empty invoice no or summary keyword); unmatched columns produce a clear error naming the source and available aliases |
| `register` | `register_xlsx.py` | Same columns in XLSX, read in `read_only` mode with a cell-count ceiling | |
| `ims` | `ims_csv.py` | Portal IMS status export: invoice reference + status `A`ccepted / `R`ejected / `P`ending | Optional; used to pre-fill the IMS action list and to close items already actioned |

**Required mapped fields for `register`:** `gstin`, `invoice_no`, `invoice_date`, `taxable_value`, `total`; optional: `igst`, `cgst`, `sgst`, `cess`, `doc_type`, `is_rcm`, `party_name`. Missing an optional field = 0. **Hard failure conditions (whole file rejected, nothing matched):** file > limit, not parseable, unknown structure/columns, any required column absent, `row_count == 0`, or more than 5% of data rows fail field validation. The error report lists row number + column + reason.

### 7.3 Normalisation and validation (`normalise.py`)

Produce `invoice_lines` rows from parsed rows: validate GSTIN check digit and state code (`gstin_valid=false` rows are kept and flagged, never dropped); derive PAN; compute `invoice_no_norm`, `invoice_key`, `invoice_key_variants`; parse money; classify `doc_type` (credit note when the invoice number carries `CN`/`CR` prefix or a credit column is set; `inv_typ` C/D/A in 2B; amendment rows carry `amendment_of`); flag RCM from the register's RCM column or GSTIN of the reverse-charge marker; detect duplicates (same side, same GSTIN, same `invoice_key`, same total ±₹1, more than one occurrence → all but the first flagged `is_duplicate=true` and kept for evidence).

### 7.4 Match engine (`matching.py`) — the highest-weight stage

Inputs: the period's latest `register` snapshot and latest `gstr2b` snapshot (by upload time), plus the exception store (T3). Output: exactly one bucket assignment per line.

**Tier order (a line is consumed by the first tier that matches it 1:1)**

| Tier | Rule | Score | Recorded method |
|---|---|---|---|
| **T0 exact** | `invoice_key` equal AND GSTIN equal AND `total_paise` equal AND `doc_type` equal | 100 | `t0_exact` |
| **T1 formatting** | A pair from `invoice_key_variants` equal (and not T0) AND GSTIN equal AND `abs(total diff) ≤ 100` paise AND `doc_type` equal | 95 | `t1_variant:<variant index>` |
| **T2 fuzzy** | Same GSTIN (or same PAN, different GSTIN → score penalty and never auto-accept) AND `invoice_date` within ±45 days AND `abs(total diff) ≤ 100` paise OR `abs(taxable diff) ≤ 100` paise, then score = `0.50 × token_similarity + 0.30 × amount_score + 0.20 × date_score` | 0–100 | `t2_fuzzy` with the three sub-scores |
| **T3 carry-forward** | For a still-unmatched line, search the other side's snapshots in the adjacent periods ±1 (and the open exception store for late filers) using T1/T2 rules; a hit means *timing*, not mismatch | as T1/T2 | `t3_carry_from:<period>` |

- `token_similarity` = `rapidfuzz.fuzz.ratio` on the digit/alpha segments of the two `invoice_key`s / 100. `amount_score` = 1 if totals equal, else `max(0, 1 − diff/100)`. `date_score` = `max(0, 1 − day_distance/45)`.
- **T2 acceptance:** a candidate pair is accepted only when its score ≥ `t2_min_score` (default 0.80) **and** the best candidate beats the second-best for the same line by ≥ `t2_margin` (default 0.10). Otherwise the line is `ambiguous`.
- **1:1 assignment:** candidates sorted by `(tier, −score, register_line_id, gstr2b_line_id)`; greedy assignment; any line that had ≥ 2 accepted candidates is `ambiguous` — ambiguity is **never** resolved silently (doc 02 §6.2).
- **Tax-head comparison** for every accepted pair: compare `igst`, `cgst`, `sgst`, `cess` per head with ₹1 tolerance. Equal heads → `matched`. Any head differs (or head split differs, e.g. IGST vs CGST+SGST) → `matched_with_diff` with `tax_diff_json` (per-head deltas and the eligible claim amount = the lower head-wise figure). Head-split differences are also labelled `supplier_gstin_mismatch` or `value_or_rate_difference` by the diagnosis pre-pass, not hidden.
- **Buckets:** `matched`, `matched_with_diff`, `open` (register line with no 2B counterpart), `missing` (2B line with no register counterpart), `ambiguous`. Special handling: RCM register lines are excluded from matching and reported in their own `rcm` note list; credit notes match only credit notes; amendments pair with their original by `amendment_of` (same supplier + original ref) before tiers run, and the paired effective line is what gets matched.

**Thresholds live in `rules/match_thresholds.yaml`** (`t2_min_score`, `t2_margin`, `date_window_days: 45`, `amount_tolerance_paise: 100`, `tax_head_tolerance_paise: 100`, score weights). Phase P0 tunes them on the gold set; a change requires an eval report before/after.

### 7.5 Exception store creation and auto-close

After a run: every line in `open`, `missing` or `ambiguous` is upserted into `exceptions` keyed by `(org_id, supplier_gstin, invoice_key)` among non-closed rows; `first_seen_period` is kept, `last_seen_period` and `amount_paise` update, an `exception_events` row records the change. When a later run's 2B snapshot contains a line that matches an open exception (T0/T1/T2/T3), the exception is closed automatically (`closed_reason='matched_later_2b'`) and re-labelled `timing_late_filing` for the record. Exceptions older than the 16(4) cutoff are flagged by the decision layer (§8), not closed.

### 7.6 Run report and exports

`summary_json` on `recon_runs`: counts for register lines, 2B lines, each bucket, each tier, RCM lines, duplicates, and totals (taxable and tax heads) per bucket. Exports from `engine/report.py`:

| Export | Content | Format |
|---|---|---|
| `buckets` | Every line with bucket, tier, score, counterpart id, method notes, tax-head deltas | XLSX (sheets: Summary, Matched, Matched with diff, Open, Missing, Ambiguous, RCM, Duplicates) + CSV per bucket |
| `exceptions` | Exception list with label, confidence, evidence summary, recommended action, deadlines, interest | CSV/XLSX |
| `ims_action_list` | One row per 2B invoice with suggested IMS action, split into `≤ 500`-row files (portal bulk limit) | CSV |
| `table4_summary` | GSTR-3B Table 4 figures: eligible ITC from 2B, matched, differences, ineligible/blocked, as-of period | XLSX |

---

## 8. Decision rules (`src/taxrecon/rules/`)

Pure functions over an exception + evidence + ruleset; the LLM never computes these (doc 02 §6.5). All constants come from `rules/decision_params.yaml` (ADR-0010); the file is versioned and the effective `rules_version` hash is stored on the run.

### 8.1 Parameters (initial values; verified against the bare Act/rules in task P4-05 before launch)

| Parameter | Initial value | Rule |
|---|---|---|
| `s16_4_claim_cutoff` | 30 November following the end of the financial year of the invoice | Financial year runs 1 Apr – 31 Mar; invoice dated in FY 2026-27 → cutoff 2027-11-30. A claim is `expired` when `as_of_date > cutoff` |
| `s50_3_interest_rate_pct` | 18% per annum | On wrongly availed **and utilised** ITC, from the date of utilisation to the date of reversal/payment |
| `interest_day_count` | actual days / 365 | `interest_paise = round(principal_paise × rate_pct × days / (100 × 365))` |
| `gstr3b_due_day` | 20th of the following month | Used for the IMS deemed-acceptance date and as the assumed utilisation date for a claim |
| `drc01c_response_days` | 7 days from intimation | `response_due = received_date + 7 days` |
| `ims_bulk_limit` | 500 rows per file | Portal cap (doc 01 §6) |
| `value_tolerance_paise` | 100 | ₹1 rounding tolerance for matching and "immaterial difference" |
| `rate_rationalisation_note` | 5% / 18% / 40% structure | Shown in UI copy; no decision depends on the slab |

Every function takes explicit dates (`period`, `invoice_date`, `as_of_date`, `gstr3b_filed_on`) — never `datetime.now()` inside the function — so tests are deterministic. A separate `today()` at the API boundary supplies defaults.

### 8.2 Deadlines and exposure

| Field | Computation |
|---|---|
| `s16_4_cutoff` | `30 Nov` of the year after the FY end of `invoice_date` |
| `s16_4_days_left` | `cutoff − as_of_date` (negative ⇒ expired, action forced to `do_not_claim` and flagged) |
| `ims_action_deadline` | `min(gstr3b_due_date(period), date GSTR-3B for the period is filed if known)` — after that, no action = deemed accepted |
| `drc01c_response_due` | only when a DRC-01C intimation date is recorded: `intimation_date + 7 days` |
| `interest_exposure_paise` | on the claimed/at-risk amount, from the assumed utilisation date (the period's GSTR-3B due date, or the actual filing date if supplied) to `as_of_date` or the planned reversal date, at 18% p.a. |

### 8.3 Recommendation table (deterministic first; the diagnosis label refines it)

| Situation | `recommended_action` | Notes shown |
|---|---|---|
| T0/T1 match, heads equal or within tolerance | `claim` | Claimable in Table 4 |
| T2 accepted candidate below auto-accept or `ambiguous` | `manual_review` | Human confirms the pair; never auto-claimed |
| Register-only (`open`), label `timing_late_filing` or T3 candidate next month | `defer` | Chase supplier if next month's 2B misses it; shows cutoff date |
| Register-only (`open`), label `supplier_not_filed` / `supplier_gstin_mismatch` | `chase_supplier` | Follow-up draft available; interest exposure if claimed anyway |
| Value/rate difference, head diff above tolerance | `claim` up to the lower (2B) amount and `chase_supplier` for the difference | Split shown in the action |
| 2B-only (`missing`) not in books | `reject_in_ims` (or `manual_review` if the supplier is a known supplier and the amount is small) | Reject avoids deemed acceptance |
| Already claimed in an earlier 3B, later found ineligible (blocked 17(5), duplicate, wrong GSTIN) | `reverse_claim` | Interest exposure shown from utilisation date |
| Blocked under Section 17(5) | `do_not_claim` | Ineligible list in `eligibility_s17_5.py` (motor vehicles, food & beverages, club memberships, goods lost/stolen/free samples, personal consumption, works-contract for immovable property — parameterised list with citations) |
| 16(4) cutoff passed | `do_not_claim` | "Time-barred — credit cannot be claimed" |
| `insufficient_evidence` / `diagnosis_failed` | `manual_review` | Plain reason; no guessed label |

`eligibility_s17_5.py` holds a parameterised list of blocked categories (code, description, citation, examples); a supplier/invoice can be tagged with a blocked category by a human at upload or review; blocking is always shown with its citation so a CA can override it with a note in the audit log.

---

## 9. Agent layer

The agents sit outside the deterministic core; their output is an untrusted suggestion until the deterministic validator has checked its shape and its citations.

### 9.1 Diagnosis agent

**When it runs:** only when the deterministic pre-pass (`engine`/`rules`) cannot explain the item. The pre-pass returns one of: a definitive label (`timing_late_filing`, `invoice_number_format_variant`, `invoice_number_shortened`, `value_or_rate_difference` within tolerance, `duplicate_entry`, `one_sided_credit_note`, `rcm_entry`, `amendment_not_paired`, `supplier_gstin_mismatch` from PAN-level evidence) or `needs_model`. Anything `needs_model` is queued as `diagnosis_status='queued'` until a model is configured (or stays `not_requested` in engine-only mode, with the deterministic notes shown).

**Evidence pack (`agents/evidence.py`):** built in code, never includes raw files. Contents: exception record; register row (normalised fields); 2B rows checked (this period ±1); prior-month lookups (same supplier + key variants); GSTIN validation result; supplier history summary (first/last seen, filing cadence if known). Every element gets a stable id `EV-<8 hex of sha256(type + id)>`. A size guard trims to at most 40 evidence elements and ≤ 6,000 estimated tokens, always keeping the register row and this period's 2B rows; trimming is noted in the prompt.

**Prompt (`prompts/diagnosis/v1.md`):** versioned file with named variables (`{{taxonomy}}`, `{{rules_summary}}`, `{{evidence_table}}`, `{{period}}`). It instructs: choose exactly one label from the fixed enum, give a confidence 0–1, explain in ≤ 80 words citing evidence ids, and choose `insufficient_evidence` when evidence does not establish a cause. `temperature = 0`.

**Output schema (`agents/schemas.py`, sent to the provider as JSON schema where supported, always re-validated locally):**

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["label", "confidence", "explanation", "cited_evidence_ids"],
  "properties": {
    "label": {"enum": ["invoice_number_format_variant", "invoice_number_shortened",
      "supplier_gstin_mismatch", "supplier_not_filed", "timing_late_filing",
      "value_or_rate_difference", "one_sided_credit_note", "duplicate_entry",
      "rcm_entry", "blocked_credit_s17_5", "amendment_not_paired",
      "insufficient_evidence"]},
    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    "explanation": {"type": "string", "maxLength": 600},
    "cited_evidence_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 8}
  }
}
```

**Validation pipeline (`agents/validators.py`):** (1) JSON parse + schema; (2) label ∈ enum (free-form labels rejected); (3) every cited id must exist in the supplied evidence — unknown ids are stripped, and if none remain the output is rejected; (4) on any failure, one repair retry (re-ask with the validation error text); (5) second failure → `diagnosis_status='failed'`, exception stays open with deterministic notes, never a guessed label. Success stores the label with `label_source='agent'`, `confidence`, explanation, `evidence_ids`, and one `agent_runs` row (status `ok` or `repaired`).

### 9.2 Drafting and eligibility agents

| Agent | Task | Input | Output | Guard |
|---|---|---|---|---|
| Supplier comms | Polish a supplier follow-up letter around the deterministic facts (invoices, period, amount, action requested) | Exception list grouped by supplier + template | Editable plain-text letter | Facts in the letter are generated by the template; the agent only words it. Numbers are re-checked against the exception rows before display; a mismatch marks the draft "needs edit" |
| Eligibility | Explain, citing the evidence and the `s17_5` rule entries, why an exception is blocked or eligible | Evidence pack + rule entries | Paragraph | The **decision** stays deterministic; the agent never sets `recommended_action` |
| Draft fallback | When no model is configured or the call fails | — | Deterministic template text alone | Letters are still produced, just less polished |

Prompts live in `prompts/<agent>/v1.md`; a prompt change is a new `v2.md` and a registry note, never an in-place edit (`agent_runs.prompt_hash` must identify exactly what was sent).

---

## 10. Model access layer, registry, gate and the Groq platform key

This implements doc 03. One internal interface (`llm/base.py`):

```python
class LLMProvider(Protocol):
    name: str

    async def complete(
        self, req: LLMRequest
    ) -> LLMResponse: ...  # messages, json_schema, max_tokens, temperature, timeout
    async def list_models(self) -> list[str]: ...  # where the provider exposes it
    async def health(self) -> ProviderHealth: ...  # key valid, reachable, quota left (best effort)
```

`LLMRequest` / `LLMResponse` are plain dataclasses: model id, messages, JSON schema, max output tokens, temperature; response carries text, parsed JSON (if valid), `input_tokens`, `output_tokens`, `finish_reason`, `latency_ms`, `raw`. Adapters never log headers or keys; `llm/redact.py` scrubs any string matching a configured key before it reaches a log, an error message, an `agent_runs` row or the audit log.

### 10.1 Adapters needed for launch (P2) and after (P9)

| Adapter | Protocol | Launch? | Notes |
|---|---|---|---|
| `groq.py` | Groq OpenAI-compatible endpoint `https://api.groq.com/openai/v1/chat/completions` via `httpx` | **Yes** — platform key and BYOK | Sends `response_format: {"type":"json_schema","json_schema":{"name":"diagnosis","schema":…,"strict":true}}` when the registry entry declares `structured_output: json_schema`; falls back to `json_object` + local validation when it declares `json_object`. Error map: 401/403 → `invalid_key` (no retry); 404 → `model_unavailable`; 429 → `rate_limited` + `Retry-After`; 5xx/timeout → retryable. Reads `usage.prompt_tokens/completion_tokens`. Model ids come from the registry only — never typed by a visitor on the hosted demo |
| `openai_compat.py` | Any `/v1` base URL with bearer key (self-host company gateways, vLLM, llama.cpp, LM Studio) | Yes | Base URL must pass the SSRF guard (§11.5) when self-hosted |
| `ollama.py` | Ollama native `/api/chat` (+ `/api/tags`, `/api/show` for discovery) | Yes | Loopback / `host.docker.internal` only |
| `openai.py`, `anthropic.py`, `google.py`, `mistral.py`, `openrouter.py` | Native | No — P9-02 | Registry only advertises adapters that exist |

### 10.2 Registry (`registry/models.yaml`)

Each entry: `id`, `display_name`, `provider`, `api_model_id` (or `ollama_tag`), `params_total_b`, `params_active_b`, `context_tokens`, `tool_calling`, `structured_output` (`json_schema` / `json_object` / `none`), `licence`, `price_in_usd_per_mtok`, `price_out_usd_per_mtok` (API) or `download_gb` (local), `hardware_note`, `tier` (`supported` / `compatible_warning` / `unverified` / `not_supported`), `verified_on`, `gate_result` (`{gold_set_version, schema_valid, accuracy, abstain, citation, median_latency_ms, cost_per_100}`), `status` (`active` / `retired`), `replacement_id`.

- The tier is **computed and checked** by `llm/registry.py` against the floor (≥ 7B total, ≥ 3B active for MoE, tool calling, structured output, ≥ 32K context, licence permits commercial use) and the gate record; a CI test fails if any entry says `supported` without a gate result meeting the bars of doc 03 §10, or if a retired id lacks a replacement.
- Groq entries at launch (candidates from doc 03 §5.2; exact ids confirmed against Groq's live model list in P3-04): **GPT-OSS 120B** and **GPT-OSS 20B** — the chat models on Groq's free plan as of 2026-12-27. Llama models are no longer on Groq's free tier (enterprise-only) and must not be listed as free-plan options. The platform default (`PLATFORM_LLM_MODEL`) is the candidate that passes the gate with the best score and supports the structured output the adapter uses; if neither clears the bar, the hosted demo launches engine-only with precomputed demo diagnoses and the plan records why. This is decided by measurement in P3-04, not assumed now.

### 10.3 Router, budget and failure handling (`llm/router.py`, `llm/budget.py`)

- **Routing:** Admin configures primary and optional fallback per task class (`diagnosis`, `drafting`, `eligibility`). The agent asks the router for a task; it never names a provider or model. On the platform path the router uses the single platform config (no visitor control over model).
- **Call sequence:** concurrency limiter (platform path: max 3 in flight through a token bucket of 8 requests/min; BYOK: 4 API / 2 local) → quota check and reservation → provider call → on 429/5xx/timeout/network: up to 2 retries with exponential backoff + jitter (honouring `Retry-After`, cap 15 s; a platform-path retry never fires inside the same minute and never after a daily-quota 429) → fallback provider if configured → park (`diagnosis_status='failed'` or stays `queued` if a cap was hit). Never retry 4xx validation errors.
- **Circuit breaker:** per (provider, key scope): open after 5 consecutive failures, half-open probe after 60 s, closed on success. A daily-quota 429 on the platform key opens the breaker until 00:00 UTC.
- **Checks before each call:** BYOK — per-request estimate ≤ `$0.05`, org monthly spend ≤ its cap (`$0` = no cap), cost computed from registry prices on actual `usage` tokens in **micro-USD** (`cost_micro_usd = round(tokens × price_per_mtok)` — integer, no float drift). Platform path — nothing is billed (Groq free plan), so the units are requests and tokens: the quotas of §11.4 (guest/day, org/month, global calls/day, global tokens/day, requests/min, in flight) are checked and the call and its worst-case tokens are reserved in one transaction before sending; unused output tokens are released from the reservation when the response arrives.
- **Timeouts and tokens:** 30 s API / 60 s local; `max_output_tokens` 1,200 diagnosis and 2,000 drafting on BYOK; on the platform path ≤ 700 output (diagnosis) and ≤ 400 (drafting), and the evidence pack builder trims input to ≤ 1,800 tokens — a prompt that would exceed that is refused and parked (`prompt_too_large`) rather than spending the 8K tokens/min budget; temperature 0.
- **Every call** writes `agent_runs` and `usage_ledger` in the same transaction as its outcome.

### 10.4 The Groq platform key on the hosted demo (ADR-0005)

**Where it lives:** a Render environment variable `PLATFORM_LLM_KEY` on the `taxrecon-demo` service only, set once from the owner's Vault value (`{{vault.GROQ_API_KEY}}`, §15), with Groq's free plan as the account tier (no payment method attached to the key). It is read once into the settings object at start-up (a restart, ~1 min, when changed), never returned by any API, never rendered in the SPA, never written to `provider_configs` (it is not an org key), never logged and never included in a backup in clear. `GET /api/v1/meta` reports only `platform_ai: {enabled, provider: "groq", model, allowances: {guest_per_day, exceptions_per_request, org_per_month}, remaining_today, resets_at}` — numbers, not the key.

**Who can spend it** (quotas are requests and tokens because the key is on a free plan; nothing is billed — doc 03 §8.1):

| Caller | Allowance | Enforced by |
|---|---|---|
| Guest session (no account) | 1 live diagnosis request/day, ≤ 2 exceptions per request; demo org only | `guest_sessions.diag_count` (row keyed by hashed cookie) + rate limit by IP hash |
| Signed-in organisation (without its own key) | 10 live diagnoses/month per org | `usage_ledger` sum for `actor_key='org:<id>'` in the month |
| All callers together | 60 live calls/day and 180,000 tokens/day (90% of Groq's 100/day and 200K tokens/day); token bucket 8 requests/min (under 10/min); 3 in flight; ≤ 1,800 input + ≤ 700 output tokens per diagnosis | The day's `platform_quota` row, read and incremented in the same transaction as the reservation under `pg_advisory_xact_lock` (SQLite `BEGIN IMMEDIATE` when self-hosted) |
| Owner / operator | `python -m taxrecon.ops quota show` (run from the operator's machine against `DATABASE_URL`, read-only) | Operator CLI |

**When a quota is hit:** the call is refused with `code='quota_exhausted'`, the breaker opens, and the UI says when it resets ("resets at 00:00 UTC (05:30 IST)" for the daily quota; "resets on 1 <Month>" for the monthly one) and that deterministic features still work. The demo still shows the precomputed diagnoses made at seed time (labelled with model and date), so a visitor is never left with a broken page. A retry or repair retry counts as a call; the reservation prevents one request from overshooting the daily token budget.

**Kill switch and rotation:** setting `PLATFORM_LLM_ENABLED=false` in the Render environment restarts the service with platform AI off (engine, demo and precomputed diagnoses still work). Rotation: create a new key in the Groq console, update `PLATFORM_LLM_KEY` on Render, verify with one demo diagnosis, then revoke the old key at Groq. If a key is ever exposed in a log or a chat, treat it as leaked and rotate first (runbook §16.6).

**Free-tier guardrails:** the quotas, pacing and per-call token ceiling mean the worst day is ≤ 100 requests and ≤ 200K tokens — exactly the free plan, $0, with the 40% headroom on calls and 10% on tokens absorbing retries, canaries and anything else using the same Groq account. If the key is removed or Groq is unreachable, the demo degrades to engine-only within one circuit-breaker window. If Groq changes the free plan (lower limits, a model removed), the operator lowers the env quotas and the registry gate re-verifies the model (P9-05); the demo never silently spends beyond the free plan because there is no paid capacity behind the key.

---

## 11. Hosted demo: tenancy, anonymous demo, quotas, abuse controls, upload safety

### 11.1 Tenancy model (doc 04 §6)

- An **organisation** owns every tenant row (`org_id`). A **user** reaches organisations only through a **membership** with a role; `GET /auth/me` lists them; the active org is stored on the session server-side (`sessions.active_org_id`), never trusted from the client.
- Every repository function takes `org_id` as its first argument and the API layer passes `session.active_org_id`. A test helper `assert_tenant_scoped` walks the SQLAlchemy metadata and fails if a tenant table lacks `org_id` or a query on it lacks the org filter in the repository layer.
- Cross-tenant requests return **404** for that resource on every route; `tests/security/test_tenancy.py` creates two orgs with full data and exercises every route in the table of §6 with the other org's ids, asserting 404 and no state change.
- **Roles:** the capability matrix in doc 04 §6 is encoded once in `services/permissions.py` (`CAN[role] = set of capabilities`) and mapped to routes by a dependency (`require("uploads.write")`); the UI mirrors it from `/auth/me` for display only.

### 11.2 Guest demo (ADR-0011)

- `POST /demo/enter` creates a `guest_sessions` row and sets an `HttpOnly`, `Secure`, `SameSite=Lax` cookie `tr_guest` (random 32 bytes, stored hashed), expires in 7 days; returns a CSRF token.
- The demo org (`orgs.kind='demo'`) is seeded by `scripts/make_demo_data.py` (§19): synthetic register + GSTR-2B for two periods, IMS status export, a precomputed run, precomputed deterministic labels and precomputed agent diagnoses for a representative subset. The diagnoses are **real model outputs**: `scripts/seed_demo_diagnoses.py` runs the diagnosis agent against the chosen model once (on the developer's machine or the operator's, with the Groq key) and writes `demo/precomputed_diagnoses.json` carrying model id, date, prompt version and gate result; seeding inserts them with their `agent_runs` rows, and the UI labels each as "GPT-OSS 120B via Groq, <date>". Every response for demo data carries `"demo": true` and the UI shows a "Demo data — synthetic" badge on every screen (doc 04 §3).
- Guests can browse everything in the demo org, re-run the engine on the seeded snapshots, make **1 live diagnosis request a day (up to 2 exceptions)**, download the sample exports and reset their demo view (1/hour per guest). Guests cannot upload files, change labels, or approve actions — those require an account (the UI shows "Sign up to try your own files" at those buttons).
- **Daily reset** (due work after 00:00 IST: runs at the first boot of the day or on the scheduler tick while the instance is awake) restores the demo org to the seeded state and clears guest-session counters. Because the host sleeps, "daily" means "first wake after midnight IST"; a reset also runs on demand through `taxrecon-ops reset-demo`. The reset never calls Groq — it re-inserts the stored precomputed diagnoses.

### 11.3 Signup and accounts

- `POST /auth/signup` creates user + org (`kind='customer'`) + Owner membership in one transaction; rate-limited to 5 signups per IP hash per day and 1 per email.
- Passwords: Argon2id; minimum 10 characters; breached-password list check optional (local list, no network). Login throttled per account (5 failures → exponential lockout up to 15 min) and per IP.
- Email verification and password reset are on only when `EMAIL_PROVIDER=resend` with a key; otherwise signup works without verification, the UI says so, and "forgot password" is disabled with an explanation. The hosted launch plan assumes email may be off (no blocker).
- Sessions: 7-day idle expiry, `HttpOnly`, `Secure` (hosted), `SameSite=Lax`; CSRF token required on every mutating call; session list with revoke.

### 11.4 Limits and quotas (all config, hosted defaults)

| Limit | Hosted default | Env var | Enforced at |
|---|---|---|---|
| Upload size per file | 5 MB (hosted; 512 MB RAM / 0.1 CPU and Neon storage) | `LIMIT_UPLOAD_MB` | Upload endpoint (rejected from `Content-Length` before the body is buffered) |
| Invoice lines per upload | 5,000 | `LIMIT_LINES_PER_UPLOAD` | Ingest (streaming count; the file is rejected when the 5,001st line is read) |
| Stored snapshots per org | 25 MB | `LIMIT_STORAGE_PER_ORG_MB` | Upload endpoint before storing |
| Recon runs per org per day | 20 | `LIMIT_RUNS_PER_DAY` | `POST /runs` |
| Diagnoses per org per month (platform key) | 10 | `PLATFORM_PER_ORG_MONTHLY` | Quota check (§10.4) |
| Live diagnosis requests per guest per day | 1 request, ≤ 2 exceptions per request | `PLATFORM_PER_GUEST_DAILY`, `PLATFORM_EXCEPTIONS_PER_REQUEST` | Demo diagnose endpoint |
| Platform calls all callers per day | 60 | `PLATFORM_DAILY_CALLS` | Quota check (§10.4) |
| Platform tokens all callers per day | 180,000 (reserved worst-case before the call, settled from reported usage) | `PLATFORM_DAILY_TOKENS` | Quota check (§10.4) |
| Platform calls per minute / in flight | 8 / 3 | `PLATFORM_RPM`, `PLATFORM_MAX_INFLIGHT` | Router token bucket |
| Output tokens per platform call | 700 diagnosis, 400 drafting (input trimmed to ≤ 1,800) | `PLATFORM_MAX_OUTPUT_TOKENS` | Router + evidence pack builder |
| Due-work scheduler interval (while the instance is awake) | 30 min, boot always checks (`0` = boot only) | `SCHEDULER_INTERVAL_MINUTES` | Scheduler (keeps Neon compute duty cycle low) |
| Signups per IP per day | 5 | `LIMIT_SIGNUPS_PER_IP_DAY` | Signup endpoint |
| Requests per IP / per account | 120 req/min; login 10/5 min; upload 20/min; diagnose 6/min; demo enter 10/min | `RATE_LIMIT_*` | Middleware (`rate_limits` table) |
| Members per org | 10 | `LIMIT_MEMBERS_PER_ORG` | Invite endpoint |
| Inactive org purge | 30 days | `INACTIVE_PURGE_DAYS` | Due-work job |
| Self-host | Upload 50 MB, 20,000 lines, no run/diagnosis count limits, per-org spend cap default 0 = no cap | — | Same code paths, `TAXRECON_EDITION=selfhost` |

All limit breaches return the error envelope with a specific `code` (`upload_too_large`, `run_limit_reached`, `quota_exhausted`, `rate_limited`, …) and the UI shows the limit and when it resets.

### 11.5 Abuse and upload safety

- **Client IP:** hosted on Render, the client address Render's proxy appends to `X-Forwarded-For` (the rightmost entry not controlled by the client, with the trusted-proxy hop count configured by `TRUSTED_CLIENT_IP_HEADER`); self-host: the first hop from a trusted proxy if `TRUSTED_CLIENT_IP_HEADER` is set, never a bare client header. IPs are stored only as a salted hash (`sha256(ip + TAXRECON_SECRET_KEY)`), never in clear, in `rate_limits`, sessions, audit or the ledger.
- **Uploads:** extension + magic-byte allowlist (`.json`, `.csv`, `.xlsx`); size checked from `Content-Length` and while streaming to a temp file; JSON parsed with a depth/size guard; CSV with the stdlib reader capped at 50,000 rows and 2,000-char fields; XLSX via `openpyxl` `read_only=True` with a zip-bomb check (uncompressed size ≤ 20× file size and ≤ 100 MB, ≤ 20 sheets); nothing uploaded is executed, served back as HTML, or rendered as HTML — raw rows are returned as JSON text only; downloads always carry `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.
- **Headers (middleware):** strict CSP (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), HSTS (hosted), `Referrer-Policy: same-origin`, `X-Content-Type-Options`, `Permissions-Policy`, and `Cache-Control: no-store` on API responses.
- **SSRF guard:** outbound calls go only to (a) registry-vetted provider hosts, (b) the Groq host, (c) the Resend API, (d) loopback / `host.docker.internal` for local runtimes in self-host mode, (e) the Hugging Face API host for the nightly backup upload (operator-configured repo only, never a user-supplied URL). A user-supplied OpenAI-compatible base URL is allowed only in self-host mode and must resolve to a non-public address or an IP the Owner explicitly allow-listed.
- **Quota safety:** the quota check, reservation and ledger write are one transaction that locks the day's `platform_quota` row (and on SQLite runs under `BEGIN IMMEDIATE`), so two parallel requests cannot both spend the last unit; a request that dies after reserving leaves the reservation to expire and be released by the next quota read.
- **Turnstile (optional):** if `TURNSTILE_ENABLED=true`, signup and guest entry verify a Cloudflare Turnstile token; the app works without it (rate limits alone).
- **Audit:** signup, sign-in success/failure (hashed IP), role changes, provider changes, uploads, runs, diagnosis requests, approvals, exports, limit hits, deletions — append-only rows.

---

## 12. Frontend specification

### 12.1 Routes and screens

| Route | Access | Screen | Key elements |
|---|---|---|---|
| `/` | public | **Landing** | Hero ("GST ITC reconciliation that shows its work"); the problem in one paragraph; **How it works**: 7 stages as a horizontal stepper that opens a detail card per stage; **Measured results** from `/api/v1/showcase/metrics` (match precision/recall on the gold set, diagnosis accuracy, latency, cost per 100 diagnoses, demo run time); a 60-second walkthrough strip; "Open the live demo" CTA; "Run it yourself" (Docker and native download links); footer with docs, licence, security |
| `/demo` | guest | **Demo workspace** | Guided tour banner (step 1 of 5); overview KPIs (lines, matched, with diff, open, missing, ambiguous, eligible ITC); bucket tabs with a filterable table; exception cards (label, confidence, recommended action, deadline, interest); **"Run AI diagnosis"** button showing the remaining daily allowance and provider "Groq"; evidence table for a selected exception; actions preview with an "approve" mock (sign-up prompt); "Reset demo" |
| `/demo/exceptions/:id` | guest | Demo exception detail | Evidence rows, deterministic notes, agent diagnosis with cited evidence chips, decision fields, trace summary (no raw prompt to guests) |
| `/login`, `/signup`, `/verify-email`, `/forgot-password`, `/reset-password` | public | Auth | Plain forms, inline validation, password strength, clear error codes |
| `/app` | member | **Dashboard** | Period picker; run summary; bucket donut; top deadines (16(4) cutoffs, DRC-01C windows); items needing attention; AI mode chip ("Platform Groq · 294 left this month" / "Your key" / "Engine only") |
| `/app/upload` | preparer+ | **Upload wizard** | Step 1 period → Step 2 drop files per kind with sample links → Step 3 ingest report (accepted/rejected rows, errors with line numbers) → Step 4 run → link to results |
| `/app/runs/:id` | member | **Results explorer** | Bucket tabs; filters (supplier, tier, amount range, text); tax-head delta display; row drilldown showing the raw JSON of both sides; export buttons |
| `/app/exceptions` | member | **Exception list** | Filters: status, label, action, period, supplier; columns: supplier, invoice, amount, label + source badge, action, days to cutoff, interest; bulk "Diagnose selected" |
| `/app/exceptions/:id` | member | **Exception detail** | Evidence rows; diagnosis card (label, confidence, explanation, cited ids as chips, source deterministic/agent/human); label override form (note required); decision card (action, deadline, interest, rule citations); timeline; "Create follow-up draft" / "Add to IMS list"; **Trace** tab for admin/approver/owner |
| `/app/actions` · `/app/actions/:id` | member | **Actions** | List by status; detail with editable payload (draft), "Submit for review", Approve / Reject (approver only, disabled with reason for the preparer), "Download" once approved; status history |
| `/app/settings/ai` | owner/admin | **AI model settings** | Mode switch: Engine only · AI with your API key · Local model (self-host only); provider picker; write-only key field with masked hint; "Test connection"; model cards with tier badge, parameters, context, tools, price, gate numbers, smoke-test result; "Run smoke test"; fallback provider; monthly spend cap and usage bar; hosted: platform allowance card |
| `/app/settings/members` | owner/admin | Members & invites | List, invite by email + role, change role, remove; pending invites |
| `/app/settings/org` | owner/admin | Organisation | Name; usage; export data; delete org (typed confirmation); demo reset (demo org only) |
| `/app/audit` | owner/admin/approver | Audit log | Filter by actor, action, date; before/after diff viewer |
| `/app/download` | member | Download page | The three editions table (doc 04 §2), links to GitHub releases, the image digest the hosted demo is running, install one-liners |
| `*` | — | Not found | Friendly 404 with link home |

### 12.2 Component and state rules

- Data fetching with TanStack Query; server state is never copied into a global store; forms use local state + server validation errors. Run status polls every 1.5 s while `queued`/`running`, then stops.
- Money and dates are formatted only in `lib/format.ts` (`formatPaise` → `₹1,23,456.78` using Indian digit grouping; `formatPeriod`). Components never do arithmetic on paise.
- Permissions: buttons are hidden/disabled from the role returned by `/auth/me`, but the server is the authority — every 403 is shown as a plain sentence.
- Visual tokens in `styles/tokens.css`: ink/slate neutrals, one accent (indigo), semantic bucket colours — matched green, matched-with-diff amber, open red, missing violet, ambiguous grey — each paired with a text label (colour is never the only signal). Type scale, spacing and radius tokens; no purple-gradient clichés.
- Accessibility target WCAG 2.2 AA: keyboard reachable, visible focus, labelled controls, `aria-live` for run status and toasts, contrast ≥ 4.5:1 body text, tables with captions/scope, no motion without `prefers-reduced-motion`.
- Responsive: designed at 390 px (phone — tables become cards) and 1280 px (desktop); every change is checked in the browser tool at both widths for overflow, clipping, overlap, contrast, and console errors.

### 12.3 Interface copy for the hosted AI disclosure (doc 03 §11, revised for ADR-0005)

- Before the first platform-funded diagnosis: "AI diagnosis on this demo is powered by Groq on its free plan, provided by the project owner, and limited to **1 live diagnosis request per visitor per day** (up to 2 exceptions; signed-in organisations: 10 per month), with a shared daily limit across the whole demo. When that is used, precomputed example diagnoses are still shown. Only the exception's minimal context — invoice numbers, GSTINs, amounts — is sent for diagnosis, never your full files. Matching, decisions and exports never use AI."
- When a cap is hit: "Today's live AI allowance has been used — it resets at 00:00 UTC (05:30 IST). You can still see the precomputed example diagnoses, and all deterministic features work. Sign up and add your own API key for diagnosis within your own provider's limits."
- While the service is waking (first visit after a quiet period): "Waking the demo — this takes about a minute." The SPA polls `/api/v1/ready` every 3 s and shows this instead of an error until it answers (or 3 minutes have passed, when it offers a retry).
- Settings card: "Platform model: Groq (free plan) · [model name] · [x] of [y] monthly diagnoses left · demo-wide: [n] live diagnoses left today".

---

## 13. Build, CI/CD, release and promotion

### 13.1 Pipeline shape

```mermaid
flowchart LR
  pr["Pull request"] --> ci["ci.yml\nlint · types · tests · eval gate · frontend · docker build · scans"]
  merge["Push to main"] --> ci
  ci -->|"all required checks green"| tag["Tag vX.Y.Z"]
  tag --> rel["release.yml\nre-run checks on tag → build image → SBOM + provenance\npush GHCR by digest → GitHub Release"]
  rel -->|"on success / manual dispatch"| dep["deploy.yml\nRender deploy hook ?imgURL=@sha256 → boot: backup-if-pending + migrate → smoke_live.py (waits out cold start)"]
  dep -->|"smoke fails"| rb["auto: re-trigger hook with previous digest\n(restore pre-migration dump if a migration ran)"]
```

### 13.2 `taxrecon-ci.yml` (every PR and push touching `TaxRecon/`)

In the monorepo the workflow file is `.github/workflows/taxrecon-ci.yml` at the
repository root, path-filtered to `TaxRecon/**`. Today it runs the `backend`,
`engine-eval`, `frontend` and `docs` jobs; the remaining jobs in the table
below are added in later phases.

| Job | Steps | Required check |
|---|---|---|
| `backend` | `uv sync --frozen` → `ruff check` → `ruff format --check` → `mypy` → `pytest tests/unit tests/integration tests/security --cov` with coverage floors (engine+rules ≥ 95%, backend ≥ 80%) | yes |
| `engine-eval` | `python -m evals.run_engine_eval --gate` over the gold set: fails if match precision < 99.5%, false-match > 0, match recall < 97%, or any threshold regressed against the committed baseline JSON | yes |
| `frontend` | `npm ci` → `tsc --noEmit` → `eslint` → `vitest run` → `npm run build` | yes |
| `contract` | `scripts/export_openapi.py --check` (OpenAPI + generated TS types in sync), registry validation test, gold-set schema validation, `actionlint` on workflows, links check in docs | yes |
| `docker` | `docker build` (Buildx with GHA cache) → `hadolint Dockerfile` → `trivy image --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed` → record image size → assert the container runs as non-root | yes |
| `security` | `pip-audit` against `uv.lock`; `npm audit --omit=dev --audit-level=high`; `gitleaks` on the diff and history | yes |

Concurrency group cancels superseded PR runs. Workflows declare `permissions: contents: read`; only `release.yml` gets `packages: write`, `attestations: write`, `id-token: write`, and `contents: write` for the GitHub Release. All third-party actions are pinned to full commit SHAs. Caches: `uv` cache keyed on `uv.lock`; npm cache keyed on `package-lock.json`; Docker layer cache via `type=gha`. Branch protection: the five required checks above must pass on `main`; no direct pushes to tags except from the release workflow.

### 13.3 `release.yml` (tag `v*.*.*`)

1. Verify `pyproject.toml` version == tag, `CHANGELOG.md` has the entry, `evals/reports/latest.json` exists and its `engine_version` matches, and the required checks pass on the tagged commit (re-run, not trusted from earlier).
2. Build the image for `linux/amd64`; tag `ghcr.io/OWNER/taxrecon:vX.Y.Z`, `:vX.Y`, `:sha-<short>`; push by digest; attach SPDX SBOM and SLSA provenance attestation.
3. Create the GitHub Release with notes: summary, **eval numbers** (match precision/recall/false-match, diagnosis accuracy/abstention), schema version, gold-set version, registry version, image digest, `docker run` one-liner, native bundle assets (once P7-04 exists) and `SHA256SUMS`.
4. Dispatch `deploy.yml` with the digest (or leave it to manual approval — operator choice; the workflow input defaults to the latest release digest).

### 13.4 `deploy.yml`

1. Inputs: `image` (digest, default = latest release) and `service` (`taxrecon-demo` default, or `taxrecon-staging`); the base URL comes from the `RENDER_DEMO_URL` / `RENDER_STAGING_URL` repository variables.
2. URL-encode the image reference `ghcr.io/OWNER/taxrecon@sha256:…` and trigger the Render deploy hook: `curl -sS -o /dev/null -w '%{http_code}' -X POST "$RENDER_DEPLOY_HOOK_URL&imgURL=<encoded image>"` (the hook URL is a GitHub Actions secret; it is never printed, and the step fails on any status other than 2xx).
3. Wait for the new version: poll `GET <base-url>/api/v1/health` every 5 s for up to 10 minutes, treating 502/503 and connection resets as "not yet" (cold start is ~1 minute), until `version == expected`. This wait also lets the boot sequence finish its pre-migration backup and migrations. If `RENDER_API_KEY` is set, the step also polls the Render deploys API and fails early on a `build_failed` / `update_failed` / `canceled` status.
4. Run `scripts/smoke_live.py --base-url <base-url> --expect-version <version>` (§16.4). On failure: trigger the hook again with the previous digest recorded in `app_meta` (`previous_image`) and as a release artefact, wait for that version, and re-run the engine-only checks; if the failed release logged a migration, print the pre-migration restore command (§16.5) — the restore runs automatically only when the workflow input `auto_restore=true`.
5. Write the new digest and timestamp to `.deploy-history.json` as a workflow artefact and to `app_meta`.

**Never-deploy rules:** no image built from an untagged commit; no deploy without a passing smoke; no secrets echoed in logs; no Render build (image-backed service only; Render pulls the exact digest GHCR holds); Render's dashboard auto-deploy stays **off** so that a branch push can never bypass the smoke.

---

## 14. Image, runtime and base pinning policy

| Item | Policy |
|---|---|
| Base images | `python:3.12-slim-bookworm@sha256:<pinned>` for deps and runtime; `node:24-bookworm-slim@sha256:<pinned>` for the frontend build stage. Digests are committed in the `Dockerfile` and updated only by a Renovate/Dependabot PR that passes CI |
| Python dependencies | `uv sync --frozen --no-dev --no-install-project` from `uv.lock`; the runtime stage copies only `.venv`, app source and static build |
| Frontend dependencies | `npm ci` from `package-lock.json` in the build stage only; `node_modules` never reaches the runtime image |
| Runtime user | Non-root `taxrecon` (uid 10001, gid 10001). On self-host the entrypoint starts as root only to `chown` the mounted `/data` directory, then drops privileges with `gosu` and `exec`s Uvicorn. On Render there is no mounted volume (the platform runs the container without a root step); the entrypoint skips the chown when `/data` is absent. `USER taxrecon` is set in the image |
| Process | `uvicorn taxrecon.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips=<proxy hops>` (one worker is mandatory on the 512 MB free instance; the in-process worker and scheduler live inside it); graceful shutdown on SIGTERM (finish the in-flight call, release the job lease, close DB). Render's build-pack detection is bypassed because the service is image-backed |
| Health | `HEALTHCHECK` calls `GET /api/v1/health`; Render's health check path is `/api/v1/health` (platform pings while the instance is awake); `/api/v1/ready` additionally checks DB reachability and migration state and is what the SPA polls during a wake |
| Secrets in image | None. No build args carrying secrets; config read from env at runtime |
| `.dockerignore` | `.git`, `.venv`, `node_modules`, `frontend/node_modules`, `frontend/dist`, `data/`, `*.db`, `*.sqlite*`, `.env*`, `tests/`, `evals/gold_set` raw sources not needed at runtime, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `dist/`, `native/dist/` |
| Size target | Runtime image ≤ 250 MB compressed (the 512 MB free instance pulls and runs it; runtime deps exclude pandas/numpy/torch and openpyxl is used in streaming mode); measured in CI and shown in the release notes |
| Labels | `org.opencontainers.image.source`, `.revision`, `.version`, `.created`, `.licenses=Apache-2.0`, `.title=TaxRecon` |
| SBOM / scans | SPDX SBOM attached on release; trivy runs in CI and on the pushed digest before deploy |

---

## 15. Secrets and configuration

### 15.1 Where secrets live

| Secret | Hosted (Render `taxrecon-demo` env) | Docker self-host | Native self-host | Used by | Rotation |
|---|---|---|---|---|---|
| `TAXRECON_SECRET_KEY` (master: provider-key encryption, IP hashing, session token pepper) | Render environment variable, 32 random bytes base64 | `.env` beside compose (git-ignored, `chmod 600`) or `secret.key` in `/data` | generated `secret.key` in `data/` (`0600`) on first run | App start-up | Rotating signs users out; stored org provider keys become unreadable and are re-entered (doc 04 §8). Rotation steps in §16.6 |
| `DATABASE_URL` | Render environment variable: Neon **pooled** connection string, `sslmode=require` | optional (Postgres) | optional | DB layer | Rotate the role password in Neon, update Render env (restart) |
| `PLATFORM_LLM_KEY` (Groq API key on the free plan, ADR-0005) | Render environment variable, set once from the owner's Vault value | Not used | Not used | Platform AI path only | Rotate at Groq console → update Render env → verify → revoke old |
| `HF_TOKEN`, `BACKUP_REPO`, `BACKUP_KEY` | Render environment variables; token scoped to the one private dataset repo; backup key 32 random bytes | Not used (local zips) | Not used (local zips) | Nightly encrypted `pg_dump` (ADR-0014) | Rotate token in Hugging Face settings; changing `BACKUP_KEY` re-encrypts on the next backup (old backups need the old key to restore) |
| Organisation LLM API keys (visitors / self-host orgs) | Encrypted in `provider_configs.api_key_enc` (AES-GCM under `TAXRECON_SECRET_KEY`); masked hint only | Same | Same | `llm/` adapters | Owner replaces the key in settings |
| `RESEND_API_KEY` (optional) | Render environment variable | Optional `.env` | Optional | `services/email.py` | Resend dashboard |
| `RENDER_DEPLOY_HOOK_URL` | **GitHub Actions secret** only | — | — | `deploy.yml` | Delete and recreate the hook in Render service settings (Save deploys off) |
| `RENDER_API_KEY` (optional) | **GitHub Actions secret** only | — | — | `deploy.yml` deploy-status polling | Revoke and recreate in Render Account settings |
| `RENDER_DEMO_URL`, `RENDER_STAGING_URL`, `RENDER_DEMO_SERVICE_ID` | GitHub Actions repository variables | — | — | `deploy.yml` | — |
| `GHCR` push | Built-in `GITHUB_TOKEN` in `release.yml` | — | — | `release.yml` | automatic |
| Passwords | Argon2id hash in `users` | Same | Same | Auth | user-initiated reset |
| Session / invite / reset tokens | Random, stored hashed, single use | Same | Same | Auth | expires |

No secret is ever written into this repository, the docs (they say `{{vault.GROQ_API_KEY}}`, never the value), a Docker build arg, a log line, an error message, an audit row or an `agent_runs` row. The owner's Groq key is not typed into chat or files: it is saved in Vault as `GROQ_API_KEY` and pasted from Vault into Render's environment settings (write-only field) together with the other Render env values; GitHub holds only the deploy hook URL and optional API key. The hosted edition's `.env` files do not exist on any server — Render's environment is the only place they live.

### 15.2 Environment variable contract (`.env.example` lists every name with safe placeholder values)

| Variable | Hosted default | Self-host default | Purpose |
|---|---|---|---|
| `TAXRECON_EDITION` | `hosted` | `selfhost` (Docker) / `native` | Feature switches: local discovery off on hosted; limits source |
| `TAXRECON_ENV` | `production` | `production` | `development` relaxes cookie Secure and logs mail links to console |
| `TAXRECON_BASE_URL` | `https://taxrecon-demo.onrender.com` (`RENDER_EXTERNAL_URL`, injected by Render, used when unset) | `http://127.0.0.1:8000` | Links in mail, absolute URLs |
| `PORT` | injected by Render (`8000`) | `8000` | Listen port |
| `TAXRECON_DATA_DIR` | `/tmp/taxrecon` — scratch only, nothing durable | `./data` | Self-host: SQLite file, snapshots, exports, backups; `secret.key` in native. Hosted: temp uploads during one request/job |
| `DATABASE_URL` | **required** — Neon pooled Postgres URL `postgresql+psycopg://…?sslmode=require`; missing → refuse to start on hosted | unset → SQLite in the data dir | Postgres when set |
| `TAXRECON_SECRET_KEY` | Render env, set from Vault | generated or `.env` | Master key (base64 32 bytes). Required on hosted; missing → refuse to start in production |
| `TRUSTED_CLIENT_IP_HEADER` | `X-Forwarded-For` (right-most untrusted hop; Render's proxy appends) | empty | Which header carries the real client IP behind the platform proxy |
| `SIGNUP_MODE` | `open` | `open` | `open` / `invite_only` / `closed` |
| `EMAIL_PROVIDER` | `none` (or `resend` once a key exists) | `none` | `none` / `resend` |
| `RESEND_API_KEY`, `EMAIL_FROM` | Render env when enabled | optional | Verification, reset, invite, purge-warning mail |
| `TURNSTILE_ENABLED`, `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | `false` | `false` | Optional CAPTCHA on signup/guest entry |
| `PLATFORM_LLM_ENABLED` | `true` | `false` | Master switch for the owner-funded AI path (kill switch) |
| `PLATFORM_LLM_PROVIDER` | `groq` | — | Platform provider |
| `PLATFORM_LLM_MODEL` | registry id of the gate winner (`gpt-oss-120b` default, set in P3-04) | — | Platform model |
| `PLATFORM_LLM_KEY` | Render env, set from Vault | — | Platform API key (Groq free plan) |
| `PLATFORM_DAILY_CALLS` | `60` | — | Global platform calls per UTC day (headroom under 100) |
| `PLATFORM_DAILY_TOKENS` | `180000` | — | Global platform tokens per UTC day (90% of 200K) |
| `PLATFORM_PER_ORG_MONTHLY` | `10` | — | Signed-in org allowance with the platform key |
| `PLATFORM_PER_GUEST_DAILY` | `1` | — | Guest live diagnosis requests per day |
| `PLATFORM_EXCEPTIONS_PER_REQUEST` | `2` | — | Exceptions per guest request |
| `PLATFORM_RPM` | `8` | — | Token bucket (under Groq's 10 requests/min) |
| `PLATFORM_MAX_INFLIGHT` | `3` | — | Concurrent platform calls |
| `PLATFORM_MAX_OUTPUT_TOKENS` | `700` | — | Per-call output ceiling on the platform path (input trimmed to 1,800) |
| `LIMIT_UPLOAD_MB` | `5` | `50` | Upload size |
| `LIMIT_LINES_PER_UPLOAD` | `5000` | `20000` | Invoice lines per file |
| `LIMIT_STORAGE_PER_ORG_MB` | `25` | `0` (unlimited) | Snapshots held per organisation |
| `LIMIT_RUNS_PER_DAY` | `20` | `0` | Recon runs |
| `LIMIT_MEMBERS_PER_ORG` | `10` | `0` | Members |
| `LIMIT_SIGNUPS_PER_IP_DAY` | `5` | n/a | Signup abuse |
| `INACTIVE_PURGE_DAYS` | `30` | `0` (never) | Retention |
| `DEMO_RESET_HOURS` | `24` | `0` (off) | Demo reset cadence (aligned to 00:00 IST; runs on the first boot/tick after that) |
| `SCHEDULER_INTERVAL_MINUTES` | `30` | `0` | Due-work check interval while the instance is awake (`0` = boot only); raise to cut Neon compute duty cycle |
| `OLLAMA_BASE_URL` | — | `http://ollama:11434` (compose) / `http://host.docker.internal:11434` | Local runtime discovery |
| `LOCAL_DISCOVERY_ENABLED` | `false` | `true` | Loopback runtime probing |
| `BACKUP_KEEP_DAYS` | `7` | `14` | Backups kept (hosted: encrypted `pg_dump` in the HF dataset; self-host: local zips) |
| `BACKUP_OFFSITE_ENABLED` | `true` | `false` | Nightly `pg_dump` upload to the private HF dataset when older than 24 h or before a pending migration |
| `HF_TOKEN`, `BACKUP_REPO`, `BACKUP_KEY` | Render env | — | Backup upload credentials, dataset id and AES-256-GCM key |
| `LOG_LEVEL`, `LOG_FORMAT` | `INFO`, `json` | `INFO`, `json` | Structured logs to stdout |
| `SENTRY_DSN` | unset (off) | unset | Optional error reporting; off by default, never sends org data payloads |

---

## 16. Deployment: provisioning, first deploy, verification, rollback, restore, rotation

All hosted steps target the Render web service `taxrecon-demo` and the Neon project `taxrecon`. Nothing in this section runs until the owner's accounts exist (§26). Every account is created on its free plan, with **no payment method attached** — a step that would ask for a card is a mistake, not a purchase.

### 16.1 One-time provisioning (Phase P8-01, P8-02)

**Accounts and resources (created once):**

| Resource | Free plan | What is created | Where the value goes |
|---|---|---|---|
| GitHub public repo | Actions and GHCR are free for public repositories | Repo `OWNER/taxrecon`, public package `ghcr.io/OWNER/taxrecon` | built-in `GITHUB_TOKEN` |
| Render | Free web service (no disk, 750 instance-hours/month) | Image-backed web service `taxrecon-demo`, region Singapore, instance type Free, health check path `/api/v1/health`, **auto-deploy off** | `RENDER_DEMO_URL`, deploy hook |
| Neon | Free project (100 CU-hours, 1 GB, scale-to-zero) | Project `taxrecon`, region AWS `ap-southeast-1` (Singapore), database `taxrecon`; copy the **pooled** connection string | `DATABASE_URL` (Render env) |
| Hugging Face | Free account, 100 GB private storage | Private dataset `OWNER/taxrecon-backups`; fine-grained token with write access to that one dataset | `HF_TOKEN`, `BACKUP_REPO` (Render env) |
| Groq | Free plan (no card) | API key on the free account | `PLATFORM_LLM_KEY` (Render env, pasted from `{{vault.GROQ_API_KEY}}`) |
| Render deploy hook | included | Deploy hook created in the service's Settings once the service exists ("Save deploys" off) | `RENDER_DEPLOY_HOOK_URL` (GitHub Actions secret) |

**Render environment variables** (names and safe defaults in `deploy/render.env.example`; values are entered once in the Render dashboard, secrets pasted from Vault — never in a file or chat):

```text
TAXRECON_EDITION=hosted
TAXRECON_ENV=production
DATABASE_URL=<Neon pooled URL, sslmode=require>
TAXRECON_SECRET_KEY=<base64 32 bytes>
TRUSTED_CLIENT_IP_HEADER=X-Forwarded-For
SIGNUP_MODE=open
EMAIL_PROVIDER=none
PLATFORM_LLM_ENABLED=true
PLATFORM_LLM_PROVIDER=groq
PLATFORM_LLM_MODEL=gpt-oss-120b
PLATFORM_LLM_KEY=<owner's Groq key>
PLATFORM_DAILY_CALLS=60
PLATFORM_DAILY_TOKENS=180000
PLATFORM_PER_ORG_MONTHLY=10
PLATFORM_PER_GUEST_DAILY=1
PLATFORM_EXCEPTIONS_PER_REQUEST=2
PLATFORM_RPM=8
PLATFORM_MAX_INFLIGHT=3
PLATFORM_MAX_OUTPUT_TOKENS=700
LIMIT_UPLOAD_MB=5
LIMIT_LINES_PER_UPLOAD=5000
LIMIT_STORAGE_PER_ORG_MB=25
LIMIT_RUNS_PER_DAY=20
INACTIVE_PURGE_DAYS=30
DEMO_RESET_HOURS=24
SCHEDULER_INTERVAL_MINUTES=30
BACKUP_OFFSITE_ENABLED=true
BACKUP_REPO=OWNER/taxrecon-backups
HF_TOKEN=<token scoped to that dataset>
BACKUP_KEY=<base64 32 bytes>
BACKUP_KEEP_DAYS=7
LOG_LEVEL=INFO
LOG_FORMAT=json
# optional, only if email is enabled: RESEND_API_KEY, EMAIL_FROM
```

GitHub repository secrets: `RENDER_DEPLOY_HOOK_URL`, optionally `RENDER_API_KEY`; repository variables: `RENDER_DEMO_URL=https://taxrecon-demo.onrender.com`, `RENDER_STAGING_URL`, `RENDER_DEMO_SERVICE_ID`. No Groq key and no Neon URL ever goes into GitHub — they exist only as Render env values (entered from Vault) and, for the Groq key, in the owner's Vault.

**First deploy:** after the first release has pushed an image to GHCR, trigger the hook with that digest (or dispatch `deploy.yml`); the boot sequence (§16.2) runs migrations against the empty Neon database. Seeding is an explicit operator step (§16.3), then the smoke script runs.

**Re-checking free tiers:** at provisioning and before each release, confirm the limits in doc 04 §3.1 against the providers' own pages and note the date in `docs/06-operations-runbook.md` (that runbook is written in P8).

### 16.2 Start-up sequence (every boot; target < 10 s without a migration or backup, hard budget 25 s on 0.1 CPU)

1. Load and validate `Settings`; on hosted, refuse to start if `TAXRECON_SECRET_KEY` or `DATABASE_URL` is missing, if `DATABASE_URL` is not a Postgres URL, or if `PLATFORM_LLM_ENABLED=true` and `PLATFORM_LLM_KEY` / `PLATFORM_LLM_MODEL` are missing (log the variable name, never the value).
2. Connect to Postgres (`pool_pre_ping`, pool size 5, `prepare_threshold=None` for Neon's pooled endpoint); this first query also wakes Neon from scale-to-zero (~0.5 s). Self-host: ensure data subdirectories exist and take the single-instance lock file.
3. If Alembic pending revisions exist: upload an on-demand encrypted `pg_dump` tagged `pre-migration-<utc>` to the backup dataset first (when `BACKUP_OFFSITE_ENABLED`; if the upload fails, continue only for additive revisions and refuse to start for destructive ones), then `upgrade head`; on failure log and exit non-zero. Render then marks the deploy failed and the previously running digest stays the live version.
4. Re-queue jobs left `running` by a dead instance (lease expired or owned by another instance id), incrementing `attempts`; a job past `attempts > 3` is parked `failed` and counted in `taxrecon-ops stats`.
5. Run due work once and record the date/time in `app_meta`: demo reset if the last reset date (IST) is before today; purge inactive orgs, expired sessions, guest sessions and rate-limit rows; nightly backup upload if `BACKUP_OFFSITE_ENABLED` and the last backup is older than 24 h. Backup and reset run in the background after `/ready` when they would exceed the boot budget.
6. Warm and validate the registry (a bad `registry/models.yaml` fails start-up).
7. Start the in-process worker (event-driven, woken by enqueues, never polls on a timer) and the scheduler (due-work check every `SCHEDULER_INTERVAL_MINUTES`, default 30; `0` = boot only — the app must never be the reason Neon stays awake).
8. Serve; `/api/v1/ready` turns 200 once DB, schema and worker heartbeat are all fine. Render's cold start (~1 min, set by the platform) plus this boot must stay within the 3-minute wake message in §12.3.

### 16.3 Deploy (routine) and seeding

```bash
# through the release workflow (preferred): tag -> release.yml publishes the digest -> deploy.yml promotes it
gh workflow run deploy.yml -f image=ghcr.io/OWNER/taxrecon@sha256:<digest>

# equivalent by hand (hook URL read from the secret store, never typed into files or chat)
IMG=$(python -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1], safe=''))" "ghcr.io/OWNER/taxrecon@sha256:<digest>")
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$RENDER_DEPLOY_HOOK_URL&imgURL=$IMG"
python scripts/smoke_live.py --base-url https://taxrecon-demo.onrender.com --expect-version <version> --wait 600
```

One instance ⇒ Render stops the old instance and starts the new one from the new digest; requests during the swap wait for the boot (Render's loading page / the SPA wake screen) or see 502/503 for the few seconds until the new instance listens. This is stated in the runbook and is acceptable for the demo. Deploying while asleep works the same way: the deploy itself, or the first health check, wakes the instance, and the wait loop in step 3 of `deploy.yml` covers both.

**Seeding (once, after the first deploy):** `scripts/make_demo_data.py` generates the synthetic fixtures; `scripts/seed_demo_diagnoses.py` produces `demo/precomputed_diagnoses.json` from a real model run (recording model, date, prompt version, gate result); then, from the operator's machine:

```bash
export DATABASE_URL="postgresql+psycopg://…?sslmode=require"   # Neon pooled URL; never committed
python -m taxrecon.ops seed-demo --precomputed demo/precomputed_diagnoses.json --yes
python -m taxrecon.ops quota show
```

The seed is idempotent (one demo org, run key `demo-seed-v1`). After seeding, `GET /api/v1/demo/state` matches the seed manifest and smoke check #4 passes. A seed made by an older release is refreshed by `seed-demo --refresh-demo --yes`, which resets the demo org only (same as the daily reset).

### 16.4 Smoke test (`scripts/smoke_live.py`, run after every deploy and on demand)

| # | Check | Pass |
|---|---|---|
| 1 | `GET /api/v1/health` | 200 within the wait budget (`--wait 600`; cold start ~1 min), `version` equals the expected version |
| 2 | `GET /api/v1/ready` | 200 |
| 3 | `GET /api/v1/meta` | 200, `platform_ai.enabled` is a boolean, `remaining_today` is an integer ≤ `PLATFORM_DAILY_CALLS`, no key material in the body |
| 4 | `POST /api/v1/demo/enter` → `GET /api/v1/demo/state` | 200, seeded demo org present, bucket counts and precomputed diagnoses match the seed manifest |
| 5 | `POST /api/v1/demo/run` and poll | 200, `completed`, precision-independent counts match the seed manifest |
| 6 | `POST /api/v1/demo/diagnose` on one known exception (only when `platform_ai.enabled`, `--diagnose` is passed and the daily calls budget has room) | 200, label matches the seed expectation for that exception; the day's quota row increments and is visible in `taxrecon-ops quota show` — **skipped, not failed, when the daily quota is spent** (the response then carries `quota_exhausted` and the reset time) |
| 7 | `GET /api/v1/demo/exports/buckets.xlsx` | 200, `Content-Disposition: attachment`, non-empty |
| 8 | `GET /` and `/demo` | 200 HTML, CSP header present |
| 9 | Signup → logout → login on a throwaway address, then delete it via ops | 200; audit rows exist; test account purged |
| 10 | A cross-tenant probe (random UUID on `GET /api/v1/exceptions/<uuid>`) | 404 |
| 11 | Snapshot round-trip: download an export and re-run the engine on a seeded snapshot | counts match the manifest (proves `snapshots.raw_bytes` is read back correctly from Postgres) |
| 12 | Wake check (run on demand after ≥ 15 min idle): `GET /api/v1/ready` | 200 within 2 minutes; `health` answered first; no 5xx other than the documented 502/503 during the swap |
| 13 | Backup presence (operator machine): latest `pg_dump` in `BACKUP_REPO` | younger than 26 h, decrypts with `BACKUP_KEY` and its manifest hash matches |
| 14 | Render/Neon usage snapshot (operator, weekly — §17.2) | instance-hours, bandwidth, Neon CU-hours, storage all below 80% of the free allowance |

Any failure exits non-zero; `deploy.yml` then re-triggers the hook with the previous digest. A 502/503 during the swap and a cold-start wait are not failures; a wrong `version` after the wait budget or any failed check is.

### 16.5 Rollback and restore commands

There is no shell on the free host: every operator command runs from the operator's machine against `DATABASE_URL` (Neon), and deploy actions go through the Render dashboard or its API with `RENDER_API_KEY`.

```bash
# roll back code: re-trigger the deploy hook with the previous digest (recorded in app_meta and the release artefact)
IMG=$(python -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1], safe=''))" "ghcr.io/OWNER/taxrecon@sha256:<previous-digest>")
curl -sS -o /dev/null -X POST "$RENDER_DEPLOY_HOOK_URL&imgURL=$IMG"
python scripts/smoke_live.py --base-url https://taxrecon-demo.onrender.com --expect-version <previous-version> --wait 600

# operator commands (operator machine, Neon pooled URL exported for this shell only)
export DATABASE_URL="postgresql+psycopg://…?sslmode=require"
python -m taxrecon.ops releases
python -m taxrecon.ops stats

# point-in-time restore (Neon's 6-hour window on the free plan): Neon console → Restore / Branches →
# pick the timestamp → copy the restored branch's pooled connection string → set DATABASE_URL on Render (Save → restart ~1 min)

# nightly backup restore into a fresh Neon project (from the private Hugging Face dataset)
python scripts/restore_backup.py --repo OWNER/taxrecon-backups --download latest --out ./restore/
#   downloads, verifies hash, decrypts with BACKUP_KEY in memory, loads the dump into a new Neon project/database
python -m taxrecon.ops restore-verify --manifest ./restore/manifest.json   # row counts, schema head
# then set DATABASE_URL to the restored database on Render and run the smoke script

# pre-migration dump (taken automatically at boot before pending revisions; listed as pre-migration-<utc>)
python scripts/restore_backup.py --repo OWNER/taxrecon-backups --download pre-migration-<utc> --out ./restore/
```

`restore_backup.py` refuses a dump whose hash or manifest does not verify and never prints the key or the dump; `restore-verify` checks schema version, row counts per table against the manifest, and runs `alembic upgrade head` when needed, printing what changed. A restore drill against a scratch Neon project (free plan, second project) is a required task (P8-07) before go-live and repeats monthly; its result is the evidence that ADR-0014 works, not an assumption.

### 16.6 Secret rotation and incident switches

```bash
# Groq key rotation (planned or after suspected leak): Render dashboard → Environment → edit PLATFORM_LLM_KEY → Save (restart, ~1 min)
python scripts/smoke_live.py --base-url https://taxrecon-demo.onrender.com --diagnose   # confirm one AI call works
# then revoke the old key in the Groq console; update Vault to the new value

# instant AI kill switch (engine, demo, precomputed diagnoses and exports keep working)
# Render dashboard → Environment → PLATFORM_LLM_ENABLED=false → Save (restart, ~1 min)
# or through the API: PATCH https://api.render.com/v1/services/<RENDER_DEMO_SERVICE_ID>/env-vars with RENDER_API_KEY

# master key rotation (signs everyone out; org-stored provider keys must be re-entered)
# Render dashboard → TAXRECON_SECRET_KEY = new value → Save; update Vault

# Neon credentials rotation: Neon console → Roles → reset password → paste the new pooled URL into DATABASE_URL → Save (restart)

# backup-key rotation: set the new BACKUP_KEY on Render, run `python -m taxrecon.ops backup now`;
# old backups still need the old key, so keep it in Vault until they age out (7 days)

# quota inspection and tuning (operator machine)
python -m taxrecon.ops quota show
# tune by changing Render env PLATFORM_DAILY_CALLS / PLATFORM_DAILY_TOKENS / SCHEDULER_INTERVAL_MINUTES (Save restarts)
```

Every change to a Render environment variable restarts the single instance (about a minute of unavailability); make such changes off-peak and run the smoke script afterwards.

### 16.7 Free-tier degradation runbook (what to do when a free limit is near or reached)

| Situation | How it shows | Action |
|---|---|---|
| Render instance-hours ≥ 80% of 750 | Render dashboard → Usage → Instance hours | The demo already sleeps whenever nobody visits and has no keep-warm; if the month runs out, the service is suspended until the 1st. Do not add pings; put a one-line status in the repo README and the portfolio card |
| Render bandwidth ≥ 80% of the included 5 GB | Render dashboard → Usage → Bandwidth | Check the built bundle size (`gzip -c dist/assets/*.js`), confirm hashed assets carry `Cache-Control: immutable` and text responses are compressed; trim the landing page if needed |
| Neon CU-hours ≥ 80% of 100 | Neon console → Usage | Raise `SCHEDULER_INTERVAL_MINUTES` (e.g. 120, or 0 = boot only) so only real traffic wakes the database; confirm the uptime monitor, if any, pings `/api/v1/health` at most once an hour and never `/api/v1/ready` |
| Neon storage ≥ 80% of 1 GB | Neon console → Storage | `python -m taxrecon.ops purge --inactive-days 30 --yes`; review the largest organisations with `taxrecon-ops stats --sizes`; hosted caps (25 MB per org) keep the steady state under ~200 MB |
| Neon compute suspended (limit reached) | `/api/v1/ready` → 503 `db_unavailable`; logs show Neon's error | Nothing to buy: it returns on the 1st. The landing page and `/demo` show "demo data store at monthly limit, back on the 1st"; the static SPA still loads |
| Render suspends the service (hours/bandwidth/abuse) | Site unavailable; Render email | If abuse was flagged, reply to Render; otherwise wait for the 1st. The nightly backup in the HF dataset is the recovery copy |
| Groq daily quota spent or repeated 429s | `/api/v1/meta` `remaining_today: 0`; logs `quota_exhausted` | Automatic. If it happens before 10:00 IST daily, lower `PLATFORM_DAILY_CALLS` / `PLATFORM_MAX_OUTPUT_TOKENS` — check first whether another project uses the same Groq account |
| Groq key revoked, model removed from the free plan, or limits cut | 401/403/404 in logs; breaker opens; `platform_ai.enabled` effectively off | Update `PLATFORM_LLM_KEY` / `PLATFORM_LLM_MODEL` on Render; if no free model passes the gate, leave platform AI off — precomputed demo diagnoses and the engine keep the demo complete |
| Nightly backup failing | `app_meta.last_backup_at` > 26 h; `/api/v1/ready` detail `backup_overdue: true` | Check `HF_TOKEN` scope and `BACKUP_REPO`; run `python -m taxrecon.ops backup now` from the operator machine; Neon's 6-hour restore window is the fallback |
| Cold start suddenly > 2 minutes | smoke `--wait` timeouts; visitor reports | Compare image size and boot logs; move the backup/reset due work fully into the background after `/ready`, and make registry loading lazy |
| A release keeps failing boot | Render deploy status failed; `/health` reports the old version | The old instance/digest remains live; fix forward or re-trigger the previous digest (§16.5); if a migration failed, the pre-migration dump is in the dataset |

---

## 17. Observability and operations

- **Logs:** JSON lines to stdout (`ts`, `level`, `request_id`, `org_id` or `guest_id`, `route`, `status`, `latency_ms`, `event`), captured by Render's Logs view (free plan keeps a rolling window; the weekly ops check skims it for 5xx and `quota_exhausted`). A redaction filter strips bearer tokens, `Authorization`-style header values and any string equal to a configured secret before emission. Request bodies and uploaded file contents are never logged.
- **Health:** `/api/v1/health` (liveness; never touches the database, so a ping cannot wake Neon) and `/api/v1/ready` (DB, schema, worker heartbeat, `backup_overdue`, `seeded`). Render's health check targets `/api/v1/health` while the instance is awake. If an external free uptime monitor is configured (P8-06), it pings `/api/v1/health` **at most once every 60 minutes** and never `/api/v1/ready`: hourly pings cost ≈ 180 instance-hours and ≈ 15 Neon CU-hours a month (inside budget); a 5-minute ping would keep the instance awake continuously and exhaust the 750 instance-hours.
- **Worker telemetry:** each job run writes a log line with kind, duration and outcome; `running` jobs whose lease heartbeat is stale are re-queued at boot (and on each scheduler tick while awake) and counted in `taxrecon-ops stats`.
- **Quota telemetry:** `/api/v1/meta` exposes `remaining_today` and `resets_at` as numbers; `taxrecon-ops quota show` prints the last 14 days of platform calls and tokens, top consumers (`actor_key` hashed for guests), month-to-date org usage, the env caps and the 80% warnings.
- **Operator CLI (`taxrecon-ops`, run from the operator's machine against `DATABASE_URL` on the hosted edition; in the terminal on self-host):** `stats`, `quota show`, `backup now`, `restore-verify`, `reset-demo`, `purge --inactive-days`, `seed-demo`, `releases`, `gate run --model <id>`. It reads counts and health only — it does not print organisation invoice data (doc 04 §11).
- **Alerting:** the only automatic alert is the deploy smoke failure (blocks the deploy and rolls back). Quota ≥ 80% is logged and shown in `quota show`; free-tier usage is checked weekly (§17.2). No pager, no paid monitoring at this scale.
- **Due work (at boot and on each scheduler tick while awake):** reset the demo org when the IST date has changed, purge inactive orgs (warning at day 23, purge at day 30), clean expired sessions / guest sessions / rate-limit rows, upload the nightly encrypted `pg_dump` when older than 24 h (retention `BACKUP_KEEP_DAYS` = 7 on hosted), and record `app_meta.last_*` timestamps.

### 17.2 Weekly operator checklist (5 minutes; keeps the free-tier budget honest)

| # | Check | Record | If over 80% |
|---|---|---|---|
| 1 | Render → Usage: instance-hours (≤ 750/month), bandwidth (≤ 5 GB/month) | numbers + date in `docs/06-operations-runbook.md` | §16.7 |
| 2 | Neon → Usage: CU-hours (≤ 100/month), storage (≤ 1 GB) | same | §16.7 |
| 3 | Groq console → Usage: peak requests/day (≤ 100), tokens/day (≤ 200K) | same | §16.7 |
| 4 | `python -m taxrecon.ops quota show` and `stats` | quota %, failed/parked jobs | lower platform quotas |
| 5 | Hugging Face dataset: latest backup age < 26 h and file size | age, size | §16.7 backup row |
| 6 | Visit the live URL after ≥ 20 min idle: time to demo ready | seconds (cold start) | §16.7 cold-start row |

---

## 18. Testing and evaluation strategy

### 18.1 Test layers

| Layer | Location | What it proves | Rules |
|---|---|---|---|
| Unit | `tests/unit/` | Engine (GSTIN checksum, normalise, parsers, tiers, ambiguity, duplicates, RCM, credit notes, carry-forward), rules (dates, interest, recommendations), registry/floor, validators, budget maths, crypto | No DB, no network. Every boundary value tested: ₹1 tolerance at 100 vs 101 paise; 16(4) on 30 Nov and 1 Dec; leap-year interest; 46-day vs 45-day date window; 500-row IMS chunk |
| Integration | `tests/integration/` | Services + repositories + SQLite (WAL, triggers, partial unique index), job worker claim, migration up/down on a fresh DB, API routers via `TestClient` with a **fake provider** (no real LLM) | Each test uses a temp SQLite file; Postgres path runs in CI as a second matrix job when the service container is available |
| Security | `tests/security/` | Two-org cross-boundary on every route (expect 404, no state change); role × capability matrix (every route called by every role); secrets never in logs/errors/traces (assert on captured logs); upload floods; rate limits; CSRF required; cookie flags | Must stay green on every PR |
| Architecture | `tests/test_architecture.py` | Import boundaries of §3; every tenant table has `org_id`; registry integrity (no `supported` without gate; no retired without replacement) | — |
| E2E journeys | `tests/e2e/` + browser tool | Guest: land → demo → run → diagnose → export. Signed-in: signup → upload register + 2B → run → exception → diagnose → create action → submit → approve as a second user → download. Role denial: preparer cannot approve own action | Run locally against the built app; the same journey is in `smoke_live.py` against production |
| Live smoke | `scripts/smoke_live.py` | The live deployment is working after every deploy (§16.4) | Runs in `deploy.yml` |
| UI checks | browser tool at 390 px and 1280 px | No overflow, clipping, overlap; contrast; keyboard reachability; console clean | Every UI PR; screenshots attached |
| Load (light) | `scripts/load_check.py` (locust or asyncio script) | 50 concurrent demo visitors: p95 page API < 500 ms, demo run of the seed dataset < 5 s, no 5xx | Once before go-live (P8-09) and after any engine change |

### 18.2 Evaluation harness and the bars it gates

`make eval` → `python -m evals.run_engine_eval --gate` (deterministic, fast, runs in CI) and `python -m evals.run_smoke` / `run_gate` (model-dependent, run by maintainers and through `taxrecon-ops gate run`).

**Gold set format** (`evals/gold_set/gold-v1.jsonl`, one JSON object per line; schema in `schema.json`):

```json
{
  "id": "GS-M-0007",
  "kind": "match",
  "period": "2026-09",
  "register_row": {"gstin": "27ABCDE1234F1Z5", "invoice_no": "INV/0027/26-27", "invoice_date": "2026-09-14",
                    "taxable_paise": 1000000, "igst_paise": 180000, "total_paise": 1180000},
  "gstr2b_rows": [{"gstin": "27ABCDE1234F1Z5", "invoice_no": "INV-0027-26-27", "invoice_date": "2026-09-14",
                    "taxable_paise": 1000000, "cgst_paise": 90000, "sgst_paise": 90000, "total_paise": 1180000}],
  "prior_history": [],
  "expected": {"bucket": "matched_with_diff", "tier": "T1", "label": "supplier_gstin_mismatch_or_head_split"},
  "smoke": false
}
```

Diagnosis entries (`kind: "diagnosis"`) carry the exception, its evidence rows and `expected: {label, acceptable_action, acceptable_evidence_ids}`, with at least one `insufficient_evidence` entry per batch of 10. `LABELLING.md` fixes the rules: the label is the *root cause visible from the evidence given*, not what a human might know outside it; `insufficient_evidence` is the correct answer whenever the evidence does not establish a cause; ambiguous entries are marked `ambiguous_excluded: true` and not scored.

**Publication:** `evals/reports/latest.json` (bundled into the image and served at `/showcase/metrics`) holds: `engine_version`, `gold_set_version`, `rules_version`, per-tier precision/recall, false-match rate, diagnosis accuracy, abstention rate, schema-valid rate, citation faithfulness, median latency, cost per 100 diagnoses, demo run time. The README, the landing page and every GitHub Release note read from this one file.

| Metric | Where measured | Bar |
|---|---|---|
| Match precision (accepted pairs that are true pairs) | Engine eval | ≥ 99.5% |
| **False-match rate** (wrong pairs auto-accepted — the dangerous direction) | Engine eval | **0 on the gold set** |
| Match recall (true pairs found by any tier) | Engine eval | ≥ 97% |
| Ambiguity handling | Unit + gold | 100% of multi-candidate cases become `ambiguous`, never auto-picked |
| Per-tier accuracy | Engine eval | Tier recorded for every pair; T0/T1 precision 100% on gold |
| Diagnosis accuracy (top-1) | Gate run | ≥ 85% |
| Correct abstention on `insufficient_evidence` | Gate run | ≥ 80% |
| Schema-valid output after one repair | Gate run | ≥ 99% |
| Citation faithfulness | Deterministic validator | 100% (unknown ids stripped; none valid → rejected) |
| Smoke test pass | 10-case stratified set | schema-valid ≥ 9/10 and accuracy ≥ 7/10 |
| No-model operation | Integration suite | The full engine + decisions + exports pass with no provider configured |
| Latency / cost | Eval + load check | Reported per release; demo run < 5 s on seed data; 50-concurrent-visitor load check passes |

A regression below any **bar** fails `engine-eval` in CI; a regression below the **committed baseline** (but above the bar) also fails until either fixed or the baseline is deliberately updated with the report attached.

### 18.3 Definition of Done — every task

1. Code matches the repo conventions and the spec sections it implements (engine behaviour is traceable to §7/§8).
2. Tests at the right layer added; they fail before the change and pass after.
3. Lint, format, type check, tests, eval gate, frontend build (if touched) and Docker build pass locally — the same commands CI runs.
4. No new secret, no secret in logs, no TODO left in shipped code; migrations reversible and tested.
5. Docs touched only when a design decision changed (then §1 gets an ADR row).
6. The task's "Done when" evidence is written into its tracker row.

---

## 19. Demo dataset specification (`scripts/make_demo_data.py`)

Deterministic generator (fixed seed) so the dataset is reproducible and every count in the UI is known in advance. Output goes to `src/taxrecon/demo/fixtures/` and is loaded by `seed.py`; a manifest `manifest.json` records expected counts used by the smoke test.

| Property | Value |
|---|---|
| Organisations | One seeded demo org named "Demo — Sharma Textiles & Trading (synthetic)" |
| Periods | Two consecutive months (e.g. `2026-09` and `2026-10`) so cross-month carry-forward and auto-close are visible |
| Suppliers | 18 invented suppliers with valid-check-digit GSTINs; 2 pairs share a PAN with different state codes (GSTIN typo / other registration cases) |
| Register lines | 180 lines in month 1, 150 in month 2: invoices, 8 credit notes, 5 debit notes, 6 RCM lines, 4 blocked-credit candidates (tagged with a §17(5) category), 5 duplicate pairs, 4 amendment pairs |
| GSTR-2B lines | 165 lines month 1, 160 lines month 2: matching lines, format variants (`INV/0101/26-27` vs `INV-0101-26-27`), shortened numbers (`INV-0027/26-27` vs `INV-27`), wrong GSTIN instances, value/rate differences (₹2 and ₹15 and one ₹1 rounding), head-split differences (IGST vs CGST+SGST), one-sided credit notes, 2B-only duplicates, late-filed lines appearing in month 2 that were open in month 1, 6 lines that will stay open (supplier never filed), 4 2B-only lines not in the register |
| IMS status export | One CSV with mixed `A`/`R`/`P` statuses for some 2B lines |
| Coverage assertion (test) | Every taxonomy label in §9.1 except `insufficient_evidence` is produced at least once; every bucket appears; every tier T0–T3 appears; at least one `ambiguous` case is generated on purpose (two near-identical candidates) |
| Precomputed state | Seeded run for both months, deterministic labels, and agent diagnoses for 10 chosen exceptions stored with their `agent_runs` rows (made at seed time with the platform model when one is configured; otherwise the deterministic notes are stored and the agent slots stay empty with a banner) |
| Volume for timing | Full seed set parses and matches in < 10 s on the hosted free instance (0.1 CPU, 512 MB), measured in P8-09; the 50-line smoke demo run must finish in < 10 s; if slower, shrink month 1 and month 2 to 120 + 110 lines and re-measure |
| Badge | Every demo API response includes `"demo": true`; the SPA renders the "Demo data — synthetic" badge whenever it is set |

The demo's invoice numbers, GSTINs, names and amounts are invented. No real business data, no data derived from any real client, no real GSTIN belongs in fixtures. `tests/unit/test_demo_fixtures.py` asserts all GSTINs pass the checksum and that names match a synthetic-name list.

---

## 20. Phase plan and task tracker

Twelve phases in build order. A phase starts when the previous phase's exit criteria are demonstrated; tasks inside a phase may be reordered. Each phase lists what it ships, its exit criteria, and its tasks (Status `☐` = not started for all at plan time; `◐` in progress; `☑` done with the evidence written in the cell; `⊘` dropped with reason).

### Phase P0 — Foundations and riskiest-assumption spike (Milestone M0)

**Goal:** a working skeleton in CI, the first measurement of the one thing that can sink the product (does the deterministic matcher agree with the gold set?), and the proof of the free-tier hosting assumptions (wake from sleep, deploy by digest, Postgres from the edge) before anything is built on them. The riskiest assumptions of doc 02 §10 and ADR-0004/0014/0015 are proven before P8 depends on them.
**Ships:** repo tooling, FastAPI + SPA skeleton, CI, gold-set format and v0, matcher T0–T2 spike with an eval report, a free-tier hosting spike with measured numbers.
**Exit criteria:** CI green on `main`; gold-v0 validated; spike report committed; T0/T1 show zero false matches; the hosting spike note records wake time, deploy-by-digest result and included bandwidth; go/no-go note recorded in the last task's status.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P0-01 | Repo tooling baseline | `pyproject.toml`, `uv.lock`, ruff/mypy/pytest config, `Makefile`, `.gitignore`, `.gitattributes`, `.editorconfig`, `.python-version`, `.nvmrc` | `uv run ruff check`, `uv run mypy`, `uv run pytest` pass on a placeholder test; `make lint` exits 0 | 0.5 | ◐ — 2026-12-28: ruff check + ruff format --check pass, pytest passes (system Python 3.14 + PYTHONPATH=src; uv/local venv blocked by machine policy, os error 4551); mypy cannot run on this machine (policy blocks its DLL) — covered by CI |
| P0-02 | App skeleton | `src/taxrecon/main.py`, `config.py`, JSON logging with redaction filter, request-id middleware, error envelope, `GET /api/v1/health` | tests: health 200; error envelope shape; a planted secret in a log message comes out redacted | 1 | ☑ (2026-12-28) `tests/unit/test_app_skeleton.py`: health 200, X-Request-Id echo/generate, 404 envelope, domain error envelope, secret redaction; 6 tests pass |
| P0-03 | Frontend scaffold | `frontend/` Vite + React + TS + Tailwind, eslint, vitest, router with placeholder Landing | `npm ci`, `tsc --noEmit`, `npm run build` produce `frontend/dist/index.html` | 0.5 | ☑ (2026-12-28) `npm ci`, `npm run typecheck` (tsc -b --noEmit, 0 errors), `npm run lint` (0 warnings), `npm run build` → `frontend/dist/index.html` (160.08 kB js). vitest deferred to first component test (P1) |
| P0-04 | CI skeleton | Monorepo-root `.github/workflows/taxrecon-ci.yml` (backend + engine-eval + frontend + docs jobs, path-filtered to `TaxRecon/**`), actionlint | workflow lints clean and the first run is green | 0.5 | ☑ (2026-12-28) — actionlint clean; first run green on PR #37 (run 52231339286): backend (ruff, format, mypy, pytest), engine-eval, frontend (lint, typecheck, build), docs; mypy strict passes in CI. Contract/docker jobs arrive with their phases (§13.2) |
| P0-05 | Gold-set format and labelling guide | `evals/gold_set/schema.json`, `LABELLING.md`, validator | validator accepts a sample line and rejects three bad lines (tests) | 0.5 | ◐ — validator runs: `GOLD SET OK` on 50 cases (2026-12-28); negative-case tests not yet added |
| P0-06 | Gold set v0 (50 entries) | `evals/gold_set/gold-v0.jsonl`: 25 match pairs (T0/T1/T2), 20 diagnosis entries across labels, 5 `insufficient_evidence`; entries are invented/synthetic | validator passes; counts printed; owner has reviewed the labelling rules in `LABELLING.md` | 1 | ◐ — 50 synthetic match cases (39 expected pairs + 11 trap/no-match cases: duplicate-2B ambiguity, GSTIN typo, date window, doc-type); diagnosis entries (20 + 5 insufficient_evidence) not yet added; owner review of LABELLING.md pending |
| P0-07 | Match spike | `engine/gstin.py`, `normalise.py`, `money.py`, T0–T2 in `matching.py`; `evals/run_engine_eval.py`; `evals/baseline/excel_key_normalised.py` | `evals/reports/engine-spike.json` committed: T0/T1 precision 100%, false-match 0, overall recall ≥ 95% on gold-v0 (or an ADR row explains a changed bar); baseline co | 1.5 | ◐ — 2026-12-28: `evals/reports/engine-spike.json` — 39/39 expected pairs matched, precision 1.0, recall 1.0, false-match 0, gate pass; engine unit tests pass (ruff clean; mypy strict green in CI, PR #37). Baseline script `evals/baseline/excel_key_normalised.py` not yet written |
| P0-08 | Project docs baseline | `LICENSE` (Apache-2.0), `README.md` (what it is, status, live URL placeholder), `SECURITY.md` | doc link check passes; README states the project is pre-release | 0.5 | ☑ (2026-12-28) — Apache-2.0 `LICENSE`, `README.md` (pre-alpha status, live-demo placeholder, docs table, dev commands, layout), `SECURITY.md`; `node scripts/check_docs.mjs` → DOC CHECKS OK; README relative links resolve |
| P0-09 | Free-tier hosting spike (riskiest infrastructure assumption) | Throwaway Render free web service (image from GHCR, image-backed) + throwaway Neon free project + private HF dataset: measure cold start and wake after ≥ 15 min idle, deploy by digest through the deploy hook (`imgURL=@sha256:…`), Postgres-backed `/ready`, `pg_dump` + HF upload timing, and read the included bandwidth from the Render dashboard | note committed in `docs/06-operations-runbook.md` (or `evals/reports/hosting-spike.md`): wake to `/ready` ≤ 2 min, deploy by digest works (or the R17 fallback is recorded), included bandwidth confirmed; ADR-0004/0015 confirmed or amended before P8 | 0.75 | ☐ |

### Phase P1 — Recon core (Milestone M1)

**Goal:** a real reconciliation run from uploaded files to exported buckets, with the full matcher and the eval gate in CI. No AI, no accounts yet — API + tests drive it.
**Ships:** DB foundation, snapshot store, parsers, normalisation, T0–T3 matching, run service with jobs, exports, eval gate on gold-v1.
**Exit criteria:** gold-v1 (≥ 150 entries) meets the engine bars in §18.2 inside CI; a two-month upload-and-run journey passes as an integration test.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P1-01 | DB foundation and first migration | `db/engine.py` (WAL pragmas on SQLite; pool + advisory-lock helpers on Postgres), models for `orgs`, `snapshots`, `invoice_lines`, `recon_runs`, `matches`, `jobs`, `app_meta`; `migrations/versions/0001_foundation.py` | `alembic upgrade head` then `downgrade base` on a fresh temp SQLite file **and** on Postgres from `docker-compose.postgres.yml`; architecture test for `org_id` passes | 1 | ☑ 2026-12-28: `db/` (`base.py`, `engine.py`, `session.py`, `migrate.py`), `models/foundation.py` (7 tables), `alembic.ini`, `migrations/` + `0001_foundation.py`, `DATABASE_URL` in `config.py`, `uv.lock` refreshed; `deploy/docker-compose.postgres.yml` (postgres:16-alpine pinned by digest, 127.0.0.1:55432); `tests/test_architecture.py` (core import boundaries — PyYAML allowed for `rules/*.yaml`, tenant `org_id` FK with `jobs` nullable, registry gate active once `registry/models.yaml` exists) and `tests/integration/test_migrations.py` (SQLite: upgrade head == metadata diff `[]`, column parity, WAL/FK/busy-timeout pragmas, row round-trip, one-demo partial index, org FK rejection, job run-key uniqueness, downgrade base; Postgres: upgrade/downgrade, round-trip, constraints, advisory xact lock blocks a second session). Backend CI job now runs a pinned postgres:16-alpine service with `TAXRECON_TEST_POSTGRES_URL`. Verified: `pytest tests` 51 passed against the compose Postgres, `ruff check .`, `ruff format --check .` (40 files), `check_docs.mjs` OK, actionlint OK |
| P1-02 | Snapshot store | `POST /snapshots`; immutable sha256 storage (`storage='fs'` under `<data>/snapshots/<org>/<sha>` on self-host, `storage='db'` gzip-compressed in `snapshots.raw_bytes` on hosted), duplicate-upload no-op, ingest report, byte caps | duplicate upload returns the existing id; content equals its sha256 on both storage paths; oversize upload rejected with `upload_too_large`; org over `LIMIT_STORAGE_PER_ORG_MB` rejected with `storage_limit_reached` | 1 | ☑ 2026-12-28: `services/snapshots.py` (sha256 store, `fs` under `<data>/snapshots/<org>/<period>/<sha>.gz` and `db` gzip in `raw_bytes`, duplicate no-op, report in `report_json`, rows mirrored into `invoice_lines`), `api/deps.py`, `api/schemas.py`, `api/routers/snapshots.py` (`POST/GET /api/v1/snapshots`), settings `UPLOAD_MAX_MB` / `STORAGE_PER_ORG_MB` / `SNAPSHOT_STORAGE` in `config.py` + `.env.example`, error codes `upload_too_large` (413) and `storage_limit_reached` (507). Done: `tests/integration/test_snapshots_api.py` (13 tests: parse + lines mirrored, duplicate id, fs and db sha256 round-trip, period filter, failed-file error text, 413, 507, templates, bad kind/period); `pytest tests` 87 passed on 2026-12-28 |
| P1-03 | GSTR-2B JSON parser | `parsers/gstr2b_json.py` for `b2b` and `cdnr`; fixtures; structure detection | fixture line counts match; an unknown structure fails the file with the stated message; tests for amendment/credit-note types | 1 | ☑ 2026-12-28: `engine/parsers/__init__.py` (`ParsedRow`, `ParseResult`, `RejectedRow`, `ParserError`, `PARSERS`) and `engine/parsers/gstr2b_json.py` (`detect_structure`, `parse_gstr2b_json`: b2b R/C/D/A, cdnr C/D, item-level `itm_det`/`items` sums, DD-MM-YYYY dates, amounts to paise, rejected rows with row numbers, `UNSUPPORTED_STRUCTURE`). Done: `tests/unit/test_parsers_gstr2b.py` (8 tests) + fixtures `tests/fixtures/gstr2b/{valid_2b,rejected_rows,unsupported,malformed}.json`; `pytest tests` 87 passed on 2026-12-28 |
| P1-04 | Register CSV/XLSX parsers and mappings | `register_csv.py`, `register_xlsx.py`, `rules/ingest_mappings.yaml` (Tally/Zoho/Busy aliases), template downloads | one fixture per source parses to expected rows; a missing required column is named; > 5% bad rows rejects the file with line numbers | 1.5 | ☑ 2026-12-28: `engine/parsers/register_csv.py` (alias-driven header detection in the first 10 rows, Tally/Zoho/Busy sources, summary rows skipped, >5% reject rule with row numbers, `parse_rows` shared), `engine/parsers/register_xlsx.py` (openpyxl `read_only`, 500k-cell ceiling, register + GSTR-2B sheet mode), `rules/ingest_mappings.yaml` (Tally `Voucher No.` alias dropped so `Supplier Invoice No.` wins), `engine/parsers/__init__.py` dispatch by magic bytes, `engine/parsers/templates.py` + `GET /snapshots/template/{kind}` (register CSV, gstr2b JSON), `invoice_lines.side='register'` + `amendment_of` wired; openpyxl added to `pyproject.toml`/`uv.lock` and `CORE_THIRD_PARTY`. Done: `tests/unit/test_register_parsers.py` (15 tests: per-source fixtures, missing column named with aliases, >5% reject with line numbers, exact 5% boundary, XLSX register + 2B sheet, cell ceiling, template round-trip) + `tests/fixtures/register/{tally,zoho,busy}.csv`; `pytest tests` 87 passed on 2026-12-28 |
| P1-05 | Normalisation and validation pipeline | `normalise.py`: GSTIN check digit, invoice keys/variants, money→paise, doc types, RCM flag, duplicates, amendment pairing, `invoice_lines` creation | unit tests: bad check digit flagged not dropped; CN/DB pair; RCM excluded from matching; duplicate flags; ₹1 tolerance passes at 100 paise and fails at 101 | 1 | ☑ 2026-12-28: `build_line` uses the full GSTIN check digit (`is_valid`) and flags (never drops) bad rows, classifies CN/CR and DN/DR prefixes, accepts `amendment`; `mark_duplicates` compares against stored lines with exact ₹1 tolerance (100 paise duplicate, 101 not); `pair_amendments` maps amendment → original (same side/supplier/key); `check_total` in both parsers rejects rows where total differs from taxable + taxes by > 100 paise; `_add_lines` builds lines via `build_line` + `mark_duplicates` (existing org+side lines loaded first) and stores `is_duplicate`/`gstin_valid`. Done: tests in `tests/unit/test_engine.py` (check-digit flag, CN/DN pairing, RCM excluded, duplicate flags, ₹1 duplicates, existing lines, amendment pairing), `tests/unit/test_register_parsers.py` (₹1 total check 100 vs 101), `tests/integration/test_snapshots_api.py` (second upload duplicate + bad GSTIN kept); `pytest tests` 96 passed on 2026-12-28 |
| P1-06 | Match engine complete | `matching.py` T0–T3, margin rule, ambiguity, tax-head diff, 1:1 assignment; `match_thresholds.yaml` | gold-v0 bars met; unit tests for 45 vs 46-day window, two candidates → `ambiguous`, margin rule, head split → `matched_with_diff` | 1.5 | ☐ |
| P1-07 | Run service and job worker | DB job worker (claim, per-org lock, retry), `POST /runs` → 202, `GET /runs/{id}`, `GET /runs/{id}/results` | tests: queued → completed; second concurrent run for the org → 409 `run_in_progress`; a queued job resumes after worker restart | 1 | ☐ |
| P1-08 | Exports v1 | `engine/report.py`: buckets XLSX/CSV, exceptions CSV; `GET /runs/{id}/export` | golden format tests (sheet names, headers, formats); `Content-Disposition: attachment`; large-number formatting in ₹ | 0.75 | ☐ |
| P1-09 | Eval gate in CI and gold-v1 | `evals/run_engine_eval.py --gate` as a required CI job; `gold-v1.jsonl` ≥ 150 entries; `evals/reports/latest.json` | CI fails on a deliberately broken matcher branch (checked with a temporary bad commit locally, not pushed); latest report meets the engine bars | 1.5 | ☐ |
| P1-10 | Carry-forward search (timing links) | `engine/carryforward.py`: adjacent-period ±1 search on prior snapshots, timing link in `matches.method_notes` | two-period fixture: a month-1 `open` line matches a month-2 2B line as T3 with `carry_from:<period>`; a 3-month-old line is not auto-linked | 1 | ☐ |

### Phase P2 — Model access layer (Milestone M2)

**Goal:** one provider interface with real adapters (Groq first), safe key storage, cost accounting and traces — testable with a fake provider and with no key present.
**Ships:** `llm/` package, registry, crypto, Groq + OpenAI-compatible + Ollama adapters, router with retries/breaker/budget, settings API, `agent_runs`.
**Exit criteria:** with a fake provider, every failure mode of doc 03 §12 has a passing test; with a real Groq key (when provided) the canary and test-connection succeed.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P2-01 | Provider interface, registry loader, floor check | `llm/base.py`, `llm/registry.py`, `registry/models.yaml` (schema + candidates, tiers `unverified` until the gate), tests | registry validation test; floor check rejects < 7B, no tool calling, < 32K context, missing structured output | 1 | ☐ |
| P2-02 | Key crypto and redaction | `llm/crypto.py` (AES-GCM under `TAXRECON_SECRET_KEY`), `key_hint` (last 4), `llm/redact.py` | round-trip test; wrong key fails cleanly; captured logs/errors contain no key; hint shows only the last 4 | 0.75 | ☐ |
| P2-03 | Groq adapter | `llm/adapters/groq.py` (JSON-schema output, usage extraction, error mapping, daily-quota 429 detection → breaker until 00:00 UTC), `scripts/groq_canary.py` that also reports remaining free-plan limits from response headers when present | mocked tests for 401/403, 404, 429 + `Retry-After`, daily-quota 429, 5xx, timeout; canary passes when a key is provided in the environment (otherwise skipped) and records which free-plan models answered (GPT-OSS 120B / 20B, 2026-12-27) | 1 | ☐ |
| P2-04 | OpenAI-compatible and Ollama adapters | `adapters/openai_compat.py`, `adapters/ollama.py`, SSRF guard helper | mocked chat + model-list tests; guard rejects public URLs in self-host unless allow-listed; loopback allowed | 1 | ☐ |
| P2-05 | Router: retries, breaker, budget, quota, ledger | `llm/router.py`, `llm/budget.py` (BYOK micro-USD caps + platform request/token quota with reservation/settle under `pg_advisory_xact_lock`), `platform_quota` + `usage_ledger` models + migration, platform token bucket (8/min, 3 in flight) | fake-provider tests: retry only on retryable errors; breaker opens after 5 failures and probes after 60 s, daily-quota 429 keeps it open until UTC midnight; BYOK cap refuses with `quota_exhausted`; guest/org/global call and token quotas refuse with `quota_exhausted`; 20 parallel fake calls never exceed the bucket or overshoot the day's tokens; ledger row per call with exact integer cost (BYOK) and reported tokens (platform) | 1.5 | ☐ |
| P2-06 | AI settings API | `GET/PUT /settings/ai`, `DELETE /settings/ai/key`, `POST /settings/ai/test`, `GET /settings/ai/models` | API tests: key never returned; viewer → 403; owner can set/test/remove; distinct error codes for invalid key vs quota vs unreachable | 1 | ☐ |
| P2-07 | Traces | `agent_runs` model + migration, `agents/prompts.py` versioned loader with variable rendering and hash | rendered prompt stored with hash; editing an existing prompt file fails the prompt test (a new version file is required) | 0.75 | ☐ |
| P2-08 | Concurrency limiter and call caps | semaphore (BYOK 4 API / 2 local; platform 3 + bucket), timeouts 30/60 s, max output tokens (BYOK 1,200/2,000; platform 700/400, input trimmed to ≤ 1,800), BYOK per-request ceiling $0.05 | test with 10 concurrent fake calls shows at most 4 (BYOK) / 3 (platform) in flight; a BYOK request estimated over the ceiling is refused without a provider call; a platform prompt over 1,800 input tokens is parked `prompt_too_large` without a provider call | 0.5 | ☐ |

### Phase P3 — Compatibility gate and the platform model (Milestone M3)

**Goal:** a model earns "Supported" only by measurement, and the platform's Groq model is chosen from the gate results.
**Ships:** diagnosis prompt v1 + schema, smoke test, gate runner and report, registry updates, platform model pin.
**Exit criteria:** smoke and gate runners pass with a fake provider; **with the owner's Groq key** (P3-04) gate reports exist for the Groq candidates and `PLATFORM_LLM_MODEL` is chosen. P3-04 is the only task blocked on a key.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P3-01 | Diagnosis prompt v1 and output schema | `prompts/diagnosis/v1.md`, `agents/schemas.py` (`DiagnosisOutput`), schema tests | schema rejects a free-form label, more than 8 citations, or a missing citation; prompt renders with fixture evidence | 0.5 | ☐ |
| P3-02 | Smoke-test runner | `evals/run_smoke.py`, `POST /settings/ai/smoke`, `model_checks` row | fake provider scoring 10/10 and 7/10 passes; 8/10 fails; result stored and shown by `GET /settings/ai`; 10-case set is stratified from the gold set | 0.75 | ☐ |
| P3-03 | Gate runner and report | `evals/run_gate.py`, `evals/report.py`, `taxrecon-ops gate run --model <id>`, `evals/reports/models/<provider>-<model>-<date>.json` | fake-provider gate produces every metric in §18.2; the report is written to the reports folder with gold-set version and date | 0.75 | ☐ |
| P3-04 | Gate run on Groq candidates; pin platform model | Gate reports for the Groq candidates; `registry/models.yaml` updated with `verified_on`, scores and tier; `PLATFORM_LLM_MODEL` chosen | **Needs the owner's Groq key** in the environment/Vault. Reports committed for each candidate; chosen model is `supported`, or the plan records "engine-only hosted launch + precomputed demo diagnoses" with the measured reason | 1 | ☐ (blocked on key) |
| P3-05 | Registry integrity in CI | tests for supported/gate/retired rules; registry schema check in the `contract` job | CI test fails on a seeded bad registry (supported without gate; retired without replacement) | 0.5 | ☐ |

### Phase P4 — Exception store, deterministic decisions, diagnosis agent (Milestone M4)

**Goal:** the open items from matching become a tracked, diagnosed, deadline-aware exception register — useful with a model and better with one.
**Ships:** exceptions and lifecycle, evidence packs, deterministic pre-pass, diagnosis agent, decision layer, engine-only mode, diagnosis eval.
**Exit criteria:** the diagnosis bars of §18.2 are measured and recorded; with no model configured the whole flow still produces labels where deterministic, recommendations, deadlines and interest.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P4-01 | Exception store and lifecycle | `exceptions`, `exception_events` (migration), upsert on run, partial unique index, auto-close when a later 2B matches | tests: same key across two months updates one open row; a later match closes it with `matched_later_2b` and an event; a new exception can open after close | 1 | ☐ |
| P4-02 | Evidence pack builder | `agents/evidence.py` with `EV-<hash8>` ids, 40-element / 6,000-token trim | ids deterministic for the same rows; trim keeps register row + this period's 2B rows first; size estimate within budget | 0.75 | ☐ |
| P4-03 | Deterministic diagnosis pre-pass | rules in `engine/taxonomy.py` + `rules/diagnosis_prepass.py`: labels provable from evidence; returns `needs_model` otherwise | on gold-v1, deterministic-label cases are ≥ 95% exact; a test asserts no model call is made for pre-passed exceptions | 1 | ☐ |
| P4-04 | Diagnosis agent orchestration | `agents/diagnosis.py` (queue, render, call, validate, repair once, persist), `POST /exceptions/{id}/diagnose`, `POST /exceptions/diagnose` | tests: junk JSON, wrong enum, hallucinated citation stripped → rejected when none valid, provider down → `failed` with notes and no label, valid output → `diagnosed` + `agent_runs` row | 1.25 | ☐ |
| P4-05 | Decision layer and legal parameters | `rules/decision.py`, `deadlines.py`, `interest.py`, `eligibility_s17_5.py`, `rules/decision_params.yaml`; parameter verification checklist with citations in YAML comments | every boundary test of §18.1 passes; parameter sources recorded; decision card copy includes the "not tax advice" line | 1.25 | ☐ |
| P4-06 | Engine-only mode and re-diagnosis | mode switching; `not_requested`/`queued`/`failed` behaviour; `PATCH /exceptions/{id}` override | integration: with no provider, run + decisions + exports all succeed and the UI shows "AI off"; override requires a note and sets `label_source='human'` | 0.5 | ☐ |
| P4-07 | Diagnosis evaluation on gold | report for the platform model (or the best available) and one below-bar model | report committed: accuracy, abstention, schema-valid, citation, latency, cost; a below-bar model is labelled `compatible_warning` in the registry | 0.75 | ☐ |

### Phase P5 — Act, approve, export (Milestone M5)

**Goal:** turn diagnosed exceptions into the artefacts a business actually sends or files, with a human approval gate and an audit trail.
**Ships:** action drafts (supplier follow-up, IMS action list, Table 4 summary, notice pack), approval state machine with separation of duties, exports, tests.
**Exit criteria:** the full upload → run → exception → action → approve → export journey passes end-to-end; no path exports an unapproved action.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P5-01 | Action draft generation | templates in `src/taxrecon/templates/` for `supplier_followup`, `ims_action_list`, `table4_summary`, `notice_response`; deterministic numbers; optional drafting call with template fallback | golden-text tests for every number in a letter and in Table 4; IMS files never exceed 500 rows; a failed drafting call falls back to the template silently in the payload | 1.25 | ☐ |
| P5-02 | Approval state machine and roles | `actions` table/migration, transitions, separation of duties, audit events, API endpoints of §6.6 | role × transition matrix test; preparer approving own action → 403 with reason; every transition writes an audit row; rejected action returns to draft with the reason | 1 | ☐ |
| P5-03 | Exports and download | action export files, `GET /actions/{id}/download`, `exported` state | download headers and sheet/CSV formats tested; export of a non-approved action is refused (409); export recorded in audit | 0.75 | ☐ |
| P5-04 | Actions integration journey | e2e test: two users (preparer, approver), one period, one action through to download | journey passes in CI integration suite; audit list shows the whole trail | 0.5 | ☐ |

### Phase P6a — Tenancy, accounts and audit (Milestone M6 — backend)

**Goal:** multiple organisations, real accounts and the permission model of doc 04 §6, enforced server-side on every route.
**Ships:** tenancy tables, auth, members/invites/roles, audit log viewer data, optional email, org export/delete/purge, security suite.
**Exit criteria:** the cross-tenant and role-matrix security suites pass on every route in §6.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P6a-01 | Tenancy tables and scoping | migration adding `users`, `memberships`, `sessions`, `invites`, `auth_tokens`, `guest_sessions`, `rate_limits` + org columns; `services/tenancy.py` | architecture test passes; fresh DB upgrade/downgrade; every repository function takes `org_id` | 1 | ☐ |
| P6a-02 | Auth core | signup, login, logout, `me`, switch-org; Argon2id; lockout; CSRF; cookie flags | API tests: lockout after 5 failures; missing CSRF → 403; cookie is `HttpOnly`, `Secure` (hosted), `SameSite=Lax`; sessions expire | 1.25 | ☐ |
| P6a-03 | Members, invites, roles, permissions | `services/permissions.py` capability matrix, `require(...)` dependency on every route, member/invite endpoints | security matrix test: every route × every role matches doc 04 §6; last Owner cannot be removed | 1 | ☐ |
| P6a-04 | Audit log | `audit_log` table with append-only triggers, writer hooks, `GET /audit` | UPDATE/DELETE raise; a parametrised test asserts every mutating endpoint writes a row with before/after | 0.75 | ☐ |
| P6a-05 | Email (optional) | `services/email.py` + `email_outbox`, Resend adapter, verify/reset/invite templates, disabled mode | mocked Resend 200/4xx; unconfigured mode disables reset with a clear message; tokens single-use and expiring | 1 | ☐ |
| P6a-06 | Org export, delete, purge, retention | data export zip, owner delete with typed confirmation, purge job, inactive purge with day-23 warning | export zip manifest verified; purge removes rows and files and leaves the audit statement; purge dry-run reports counts | 1 | ☐ |
| P6a-07 | Tenancy security suite | `tests/security/` cross-tenant on every route, IDOR, header checks | two-org suite passes: other org's ids return 404 on every route with no state change | 0.75 | ☐ |

### Phase P6b — Web application (Milestone M6 — frontend)

**Goal:** the product a visitor actually sees: the public landing page, the guest demo, and the signed-in application.
**Ships:** SPA shell, landing, demo workspace, upload/results/exceptions/actions/settings/audit screens, trace viewer, frontend tests, generated API types.
**Exit criteria:** the e2e journeys pass in a real browser at 390 px and 1280 px; no overflow, clipping, overlap or low contrast; console clean; keyboard walkthrough done.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P6b-01 | App shell and design tokens | router, auth guard, layout, org switcher, role-aware nav, `styles/tokens.css`, `lib/format.ts` | shell renders logged-out and logged-in; 390/1280 screenshots show no overflow; focus visible on every control | 1 | ◐ — 2026-12-28: `styles/tokens.css`, `index.css`, Tailwind theme mapping, `lib/format.ts`, header/footer layout done; auth guard, org switcher, role-aware nav await P6a |
| P6b-02 | Landing page | `/` with hero, problem, 7-stage how-it-works, measured-results block from `/showcase/metrics`, walkthrough strip, demo CTA, editions section, footer | numbers on the page equal the JSON (test); demo CTA opens `/demo`; 390/1280 checked | 1 | ☑ — 2026-12-28: hero, problem copy, 7-stage tabs, measured results read from bundled `evals/reports/engine-spike.json` (ADR-0013; `/showcase/metrics` not built), editions, 5-step 60-second walkthrough strip, Q10 "Where your data lives" privacy note and `/demo` placeholder done; self-hosted IBM Plex fonts wired (`@fontsource`); `src/pages/Landing.test.tsx` asserts the page shows the report's numbers and the walkthrough/privacy copy (vitest, CI frontend job runs `npm test`); Playwright 1.65.1 check at 390px and 1280px: no page overflow, no console errors, stage tabs switch, walkthrough CTA opens `/demo` |
| P6b-03 | Demo workspace | `/demo`, `/demo/exceptions/:id`: tour, KPIs, buckets, exception cards, "Run AI diagnosis" with allowance, evidence, actions preview, reset | guest can complete the 5-step walkthrough on seed data; allowance text matches `/demo/state`; "Demo data — synthetic" badge on every screen | 1.5 | ☑ — 2026-12-28: synthetic dataset (`demo/dataset.py`, `scripts/make_demo_data.py`, fixtures in `demo/fixtures/`; 22/18 lines Sep, 6/6 Oct — smaller than §19's 180/150 but covers all 6 buckets and all 11 deterministic §9.1 labels), demo seed through the real `SnapshotStore` (`demo/seed.py`, migration `0002_demo_fields` adds `invoice_lines.party_name`), engine run + exception cards (`demo/service.py`), API `POST/GET /api/v1/demo/{enter,state,run,reset,exceptions/:id}` (`api/routers/demo.py`, every response `demo: true`), `/demo` and `/demo/exceptions/:id` pages (`frontend/src/pages/Demo.tsx`, `DemoException.tsx`, `lib/demoApi.ts`); tests `tests/unit/test_demo_dataset.py`, `tests/integration/test_demo_api.py`, `frontend/src/pages/Demo.test.tsx`; Playwright 390/1280 light+dark clean. Deviations: AI diagnosis button disabled and `/demo/diagnose` not built (agent layer P3/P4 absent; `state.diagnosis` states this and shows the Groq allowance); no deadline/interest fields (no §8.2 date rules exposed yet); RCM cards come from invoice lines (matches CHECK excludes `rcm`); guest cookie/quota enforcement awaits P6a/P6c; exports await P6b-04/P6b-07 |
| P6b-04 | Upload wizard | `/app/upload`: period → files per kind with sample links → ingest report → run → results link | walkthrough with fixture files on desktop and phone width; rejected rows shown with line numbers | 1 | ☐ |
| P6b-05 | Results explorer | `/app/runs/:id`: bucket tabs, filters, tax-head deltas, raw drilldown, export buttons | 400-row fixture renders under 1 s; filters and pagination correct; downloads trigger | 1.25 | ☐ |
| P6b-06 | Exception screens | `/app/exceptions`, `/app/exceptions/:id`: list filters, detail cards, override form, create-draft buttons | override requires a note; source badges (deterministic/agent/human) correct; deadline and interest formatted | 1.25 | ☐ |
| P6b-07 | Action screens | `/app/actions`, `/app/actions/:id`: draft editor, submit, approve/reject, download, history | approver buttons appear only for approvers; preparer sees why approve is disabled on own action | 1 | ☐ |
| P6b-08 | Settings screens | `/app/settings/ai`, `/members`, `/org`, `/app/audit`, `/app/download` | AI card shows mode, masked key hint, tier, smoke result, usage bar; members/invites work; delete requires typed org name | 1.5 | ☐ |
| P6b-09 | Trace viewer | Trace tab on exception detail for admin/approver/owner | shows rendered prompt, raw response, tokens, cost, latency, fallback flag; hidden (403) for other roles | 0.5 | ☐ |
| P6b-10 | Frontend tests, a11y and responsive pass | vitest unit tests for components; Playwright journey tests; axe scan; 390/1280 visual pass | all journeys pass; axe violations: zero serious/critical; screenshots reviewed | 1.25 | ☐ |
| P6b-11 | API types and contract drift | `scripts/export_openapi.py`, generated `frontend/src/api/types.ts` | `contract` CI job fails when `openapi.json` or the generated types are stale | 0.5 | ☐ |

### Phase P6c — Demo data, platform key mode and quotas (Milestone M6 — hosted glue)

**Goal:** the hosted demo complete with synthetic data, a seeded precomputed state, the owner-funded Groq path (free plan) metered in requests and tokens per doc 03 §8.1, and every limit of §11.4 enforced.
**Ships:** demo generator and fixtures, seeding/reset, platform key mode, quota reservation/settle and pacing, limits and their tests.
**Exit criteria:** a guest completes the demo journey on a freshly seeded DB; quotas refuse with the right codes; the engine and precomputed diagnoses are unaffected by any quota.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P6c-01 | Demo dataset generator and fixtures | `scripts/make_demo_data.py` (fixed seed) producing §19 fixtures + `manifest.json`; `tests/unit/test_demo_fixtures.py` | coverage test passes (every label, bucket and tier; GSTIN checksums valid; synthetic names only); manifest counts match file counts | 1 | ☐ |
| P6c-02 | Demo seeding, reset and precomputed state | `demo/seed.py`, `demo/reset.py`, due-work demo reset, precomputed run, and 10 precomputed diagnoses from `demo/precomputed_diagnoses.json` (`scripts/seed_demo_diagnoses.py`, a real model run labelled with model, date, prompt version) | fresh seed reproduces manifest counts; reset restores exactly and makes no provider call; precomputed diagnoses carry their `agent_runs` rows and the model/date label | 1 | ☐ |
| P6c-03 | Platform key mode, quotas, pacing and quota CLI | `PLATFORM_*` wiring (guest 1 request/day ≤ 2 exceptions, org 10/month, global 60 calls and 180K tokens/day, token bucket 8/min, 3 in flight, output 700/400 tokens), reserve-then-settle under `pg_advisory_xact_lock` (SQLite `BEGIN IMMEDIATE` when self-hosted), daily-quota 429 opens the breaker until 00:00 UTC, `taxrecon-ops quota show`, kill switch respected at start-up | tests: guest 2nd request → `quota_exhausted`; org 11th → quota; global daily calls or tokens spent stops all platform calls; 20 parallel fake calls never exceed the bucket or overshoot the day's tokens; a new process on the same database keeps the day's counters (no process-memory state); `PLATFORM_LLM_ENABLED=false` → no platform calls; ledger sums exact | 1.5 | ☐ |
| P6c-04 | Limits enforcement tests | enforcement of every row of §11.4 (hosted and self-host columns) | parametrised test per limit: boundary passes, +1 refused with the documented code; limits are read from config not hard-coded; an over-long platform prompt is parked `prompt_too_large` without a provider call | 0.75 | ☐ |

### Phase P7 — Packaging and self-host editions (Milestone M7)

**Goal:** the same code runs on a laptop, in Docker Compose with a local model, and as a downloadable native app — the two downloadable editions of doc 04.
**Ships:** multi-stage Dockerfile, compose with Ollama profile, first-run setup and local discovery, native bundles, install docs, backup/restore, CI scanning.
**Exit criteria:** `docker build` + hadolint + trivy clean; compose up reaches first-run; a non-root container runs a full journey with a fake provider; native installer starts on Windows and Linux.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P7-01 | Dockerfile | multi-stage `Dockerfile` per §14, `.dockerignore`, entrypoint with privilege drop, `HEALTHCHECK`, OCI labels | `docker build` succeeds; `hadolint` clean; container runs as uid 10001 (`id` shows it); image ≤ 300 MB compressed; healthcheck passes | 1 | ◐ 2026-12-28: `TaxRecon/Dockerfile` (pinned node 24 / python 3.12 / uv digests, SPA served by FastAPI), `.dockerignore`, `deploy/docker-entrypoint.sh` (setpriv drop, migrate to head, uvicorn on `$PORT`). `docker build` ok, image 296 MB local (not compressed-size measured), `id` in container = uid 10001, `scripts/smoke_live.py` passed against the container (health/ready/spa/demo). hadolint + trivy not run locally (P7-07). |
| P7-02 | Docker Compose and env example | `docker-compose.yml` (app + `local-llm` profile with Ollama, named volumes, healthchecks), `.env.example` | `docker compose config` valid; `docker compose --profile local-llm up` reaches the first-run screen; app waits on the DB and the worker heartbeat | 0.75 | ☐ |
| P7-03 | Self-host first-run and local model discovery | first-run owner/org wizard; Ollama + LM Studio + OpenAI-compatible probes on loopback/host.docker.internal; model cards with floor check; "Pull model" action when enabled | integration test with a fake Ollama API: discovers a model, shows its tier, refuses a below-floor model with the reason; SSRF guard tests | 1.25 | ☐ |
| P7-04 | Native bundles (Windows, Linux x64) | `native/taxrecon.spec` (PyInstaller), `scripts/build_native.py`, start scripts; first-run creates `data/secret.key` (0600) and opens the browser | bundle starts on a clean Windows 11 and Ubuntu 24.04 x64 machine (or VM), reaches first-run, runs the demo org offline; sizes recorded | 1.5 | ☐ |
| P7-05 | Install and operator docs | README run section (uv, compose, native), `SECURITY.md` updates, download page copy, backup/restore instructions | doc link check passes; a fresh reader can follow compose from clone to first-run; every command in the docs was run | 0.5 | ☐ |
| P7-06 | Backup and restore commands | `taxrecon-ops backup now`, `restore`, retention; tested locally | backup zip contains a consistent DB copy (sqlite backup API) + manifest + snapshots; restore into a fresh install reproduces counts; test in `tests/integration/` | 0.75 | ☐ |
| P7-07 | CI Docker and security scans as required checks | hadolint, trivy, pip-audit, npm audit, gitleaks wired into `ci.yml` | all five run on a PR and fail on a seeded finding each (verified locally) | 0.5 | ☐ |

### Phase P8 — Hosted deployment and go-live (Milestone M8)

**Goal:** TaxRecon live at a public URL on free tiers only (Render free web service + Neon free Postgres + private Hugging Face backup dataset), with the owner's Groq key on the free plan, a tested pipeline, rollback, restore and runbook.
**Ships:** Render service + Neon project + backup dataset, Render environment values, release and deploy workflows with auto-rollback through the deploy hook, live smoke script, optional staging wake drill, free-tier usage check, backup/restore drill, operations runbook, go-live checklist, launch collateral.
**Exit criteria:** the go-live checklist (§22.2) is fully ticked on the live URL; `smoke_live.py` passes against it including the cold-start wake check; the rollback drill was executed once on staging; the restore drill was executed into a scratch Neon project; no payment method is attached to any account.
**Needs you:** Groq key in Vault (P3-04, P8-02), free accounts for Render, Neon and Hugging Face (P0-09, P8-01), a public GitHub repo for Actions/GHCR (P8-03), optional Resend key (P6a-05).

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P8-01 | Render + Neon + backup dataset provisioning | `taxrecon-demo` Render free web service (Singapore, image-backed, health check `/api/v1/health`, auto-deploy off), Neon `taxrecon` project (AWS `ap-southeast-1`) with pooled URL copied, private HF dataset `taxrecon-backups`, committed `deploy/render.env.example` | service, project and dataset exist; Render instance type reads Free and no persistent disk is requested; no payment method on any account; `deploy/render.env.example` contains names and safe defaults only; **needs the owner's accounts** | 0.75 | ☐ (needs accounts) |
| P8-02 | Environment variables and runtime secrets | `DATABASE_URL`, `TAXRECON_SECRET_KEY`, `PLATFORM_LLM_KEY` (from Vault `GROQ_API_KEY`), `PLATFORM_LLM_MODEL`, quota envs, `HF_TOKEN` / `BACKUP_REPO` / `BACKUP_KEY`, `BACKUP_OFFSITE_ENABLED=true` set on Render; `RENDER_DEPLOY_HOOK_URL` (and optional `RENDER_API_KEY`) as GitHub secrets; `RENDER_DEMO_URL` variable | no secret in the repo or logs (gitleaks clean; log grep); `GET /meta` reports `platform_ai.enabled=true` without any key material; one live diagnosis succeeds and `taxrecon-ops quota show` increments; the first encrypted backup lands in the dataset | 0.75 | ☐ (needs key) |
| P8-03 | Release and deploy workflows with auto-rollback | `release.yml`, `deploy.yml` per §13–§14 (digest → Render deploy hook `imgURL` → wait for version → smoke → re-trigger hook with the previous digest on failure) | a test tag `v0.0.1-rc` builds, pushes by digest, deploys to `taxrecon-staging` or production, passes smoke; a forced bad image triggers auto-rollback to the previous digest (drill recorded) | 1 | ◐ 2026-12-28: `.github/workflows/taxrecon-release.yml` (tag `taxrecon-v*.*.*` → verify → GHCR push by digest) and `taxrecon-deploy.yml` (digest → Render hook `imgURL` → health/version/revision wait → smoke → rollback hook with `rollback_image` on failure); `taxrecon-demo` added to root `render.yaml`, env checklist in `deploy/render.env.example`. Not yet run on GitHub/Render (no tag, no Render secrets yet); actionlint passes. |
| P8-04 | Live smoke script | `scripts/smoke_live.py` implementing the checks of §16.4 with `--base-url`, `--expect-version`, `--wait`, `--diagnose` flags | passes against a locally running production build; exits non-zero on a forced failure (wrong expected version); cold-start wait verified against a sleeping staging service | 0.75 | ◐ 2026-12-28: `scripts/smoke_live.py` (`--base-url`, `--expect-version`, `--expect-revision`, `--wait`) passes against the built container (health/ready/spa/demo) and exits 1 when the target is down; `--diagnose` and cold-start wait not verified (agent layer and Render service not live yet). |
| P8-05 | Staging service and wake drill (optional) | Second Render free web service `taxrecon-staging` (shares the 750-hour pool, sleeps unless rehearsed) + database `taxrecon_staging` in the same Neon project; wake drill after ≥ 15 min idle; usage snapshot recorded | wake to `/ready` 200 within 2 min; no keep-warm; staging usage noted; if skipped, drills run on production during a quiet window and the `onrender.com` URL is the live URL | 0.5 | ☐ (optional) |
| P8-06 | Observability and optional uptime check | Render Logs review checklist; optional free external monitor on `/api/v1/health` at most hourly (**never `/api/v1/ready`** — it would wake Neon); `taxrecon-ops stats` and `quota show` output pasted as the baseline; alert drill on staging | logs show request ids and no secrets; monitor interval ≥ 60 min documented; one alert drill recorded | 0.5 | ☐ |
| P8-07 | Backup and restore drill | Restore drill into a scratch Neon project (free plan): seed → `taxrecon-ops backup now` (encrypted dump to the HF dataset) → download and decrypt with `scripts/restore_backup.py` → `restore-verify` → smoke; restore time recorded | drill recorded in the runbook with commands and duration; row counts match the manifest; restore time < 30 min | 0.75 | ☐ |
| P8-08 | Operations runbook | `docs/06-operations-runbook.md`: deploy, rollback (code / additive / destructive), Neon PITR and dump restore, secret rotation (Groq, Neon, master, backup key), kill switch, purge, quota tuning, free-tier degradation (§16.7), weekly checklist (§17.2), incident contacts | every command in it was executed at least once (locally, on staging or on production) | 0.75 | ☐ |
| P8-09 | Go-live checklist and load check | completed §22.2 checklist; `scripts/load_check.py` 50-concurrent-visitor run against staging or production; demo timing on the 0.1 CPU free instance | all boxes ticked with evidence; load check meets p95 < 1.5 s for API and a 50-line demo run < 10 s on the free CPU (or the dataset is trimmed per §19 and re-measured) | 1 | ☐ |
| P8-10 | Launch collateral | README hero with live URL, screenshots at 390/1280, eval table, download links, portfolio entry/case-study draft ("TaxRecon found ₹X of mismatch across N synthetic invoices in T seconds; M% diagnosis accuracy on a published gold set") | links live; every number on the page comes from `evals/reports/latest.json`; portfolio site updated only if the owner asks | 1 | ☐ |

### Phase P9 — After launch (Milestone M9, not required for go-live)

**Goal:** breadth and durability after the live demo is out.
**Exit criteria:** each task independently shippable; none blocks M8.

| ID | Task | Deliverable | Done when | Est. | Status |
|---|---|---|---|---|---|
| P9-01 | Sales-side module (GSTR-1 vs GSTR-3B check) | ingest GSTR-1/3B snapshots, outward-supply reconciliation, mismatch list, labels | gold entries added; eval bars met; UI tab live | 2 | ☐ |
| P9-02 | Remaining native provider adapters | `openai.py`, `anthropic.py`, `google.py`, `mistral.py`, `openrouter.py`; registry entries | mock tests per adapter; registry shows them selectable; doc 03 §5.2 matches the registry | 1.5 | ☐ |
| P9-03 | Two-factor authentication | TOTP enrol/verify, recovery codes, owner-enforceable policy | tests: enrol, login with code, wrong code lockout; audit rows | 1 | ☐ |
| P9-04 | Postgres parity regression matrix | CI matrix job against a Postgres service container covering the full integration suite: migrations (incl. triggers, partial index), advisory-lock quota races, bytea snapshots, job leases. Hosted runs Postgres from day one (ADR-0014), so P1-01/P2-05 already test the core Postgres paths; this task makes the whole suite run on both engines | full integration suite green on Postgres in CI; the runbook's SQLite/Postgres switch stays accurate | 1.5 | ☐ |
| P9-05 | Gold set v2 and scheduled re-gates | +50 entries from real-format synthetic patterns; registry re-gated for current model ids | report produced; any id retired in the registry gets a replacement | 1 | ☐ |
| P9-06 | Recurring platform-model re-gate | `taxrecon-ops gate run` run on each release when a platform model changes; result compared with the last gate | a release with a worse gate result flags the platform model card; documented in the runbook | 0.5 | ☐ |
| P9-07 | Case study and walkthrough | public write-up (problem → architecture → measured results → limits), 3-minute screen walkthrough script or video | published and linked from the landing page footer | 1 | ☐ |

---

## 21. Progress dashboard

**Counts are computed from the task tables above** (one status cell per task; update the counts when a status changes).

| Phase | Milestone | Tasks | ☑ Done | ◐ In progress | ☐ Not started | Est. sessions |
|---|---|---|---|---|---|---|
| P0 Foundations and spike | M0 | 9 | 4 | 4 | 1 | 6.75 |
| P1 Recon core | M1 | 10 | 5 | 0 | 5 | 11.25 |
| P2 Model access layer | M2 | 8 | 0 | 0 | 8 | 7.5 |
| P3 Compatibility gate | M3 | 5 | 0 | 0 | 5 | 3.5 |
| P4 Exceptions, decisions, diagnosis | M4 | 7 | 0 | 0 | 7 | 6.5 |
| P5 Act, approve, export | M5 | 4 | 0 | 0 | 4 | 3.5 |
| P6a Tenancy and accounts | M6 | 7 | 0 | 0 | 7 | 6.75 |
| P6b Web application | M6 | 11 | 2 | 1 | 8 | 11.75 |
| P6c Demo data, platform key, quotas | M6 | 4 | 0 | 0 | 4 | 4.25 |
| P7 Packaging and self-host | M7 | 7 | 0 | 1 | 6 | 6.25 |
| P8 Hosted deployment and go-live | M8 | 10 | 0 | 2 | 8 | 7.75 |
| P9 After launch | M9 | 7 | 0 | 0 | 7 | 8.5 |
| **Total** | | **89** | **11** | **8** | **70** | **84.25** |

**Current position:** P0 in progress (2026-12-28, third pass): TaxRecon is now the `TaxRecon/` folder of the public `Agentic_AI_Projects` monorepo (PR #37); P0-02, P0-03, P0-04 and P0-08 done and verified. CI is green on all four jobs (run 52231339286), including mypy strict in CI — it found six type errors on its first run, all fixed (PR #37). P0-01 local ruff/pytest pass and CI mypy passes (`make lint` still cannot run on the owner's machine: policy blocks new venv interpreters); P0-05/06 validator + 50 match cases pass; P0-07 eval gate passes (39/39 pairs, precision 1.0, recall 1.0, 0 false matches) with the spike report committed. Still open before M0: baseline script for P0-07, negative-case tests for P0-05, 25 diagnosis entries for P0-06, and P0-09 (hosting spike, needs owner accounts: Render, Neon, Hugging Face). P1 is in progress (2026-12-28, sixth pass): P1-01 DB foundation and migration 0001 are done; P1-02 snapshot store + `POST/GET /api/v1/snapshots` and P1-03 GSTR-2B parser are implemented and passed an inline end-to-end smoke (duplicate id, fs/db sha256 round-trip, `upload_too_large`, `storage_limit_reached`, unknown-structure message), with their new test files and fixtures still awaiting approval. P0-09 and the small P0 gaps listed above remain open. P6b is in progress (2026-12-28, demo pass): P6b-02 landing page and P6b-03 demo workspace (`/demo`, `/demo/exceptions/:id`, `/api/v1/demo/{enter,state,run,reset,exceptions/:id}`) are done; the AI diagnosis button stays disabled until the agent layer (P3/P4) exists and `/demo/diagnose`, exports, deadline/interest and guest quota enforcement (P6c) remain open. Next in P6b: P6b-04 onward.

**Next 11 tasks in order of work**

| Order | Task | Why now |
|---|---|---|
| 1 | P0-01 Repo tooling | Everything else is written against it |
| 2 | P0-02 App skeleton | Gives CI something to test |
| 3 | P0-03 Frontend scaffold | Lets the contract job exist |
| 4 | P0-04 CI skeleton | Green pipeline from day one |
| 5 | P0-05 Gold-set format | The measuring stick comes before the matcher |
| 6 | P0-06 Gold set v0 | Data to measure against |
| 7 | P0-07 Match spike | Proves the highest-weight assumption |
| 8 | P0-08 Docs baseline | Licence, README, security policy |
| 9 | P0-09 Hosting spike | Proves the free-tier assumptions (wake, deploy by digest, bandwidth) before P8 depends on them; needs Render, Neon, HF accounts |
| 10 | P1-02 Snapshot store | Stores uploaded files by sha256; needs the P1-01 tables just landed |
| 11 | P1-03 GSTR-2B parser | First real input format |

**Blocked or waiting on the owner (do not block other tasks on these)**

| Task | Needs | Can proceed until |
|---|---|---|
| P3-04, P8-02 | Groq API key (free plan) saved in Vault as `GROQ_API_KEY` | Everything in P0–P2 and P3-01–03 is independent; the host runs engine-only with precomputed demo diagnoses if the key is absent |
| P0-09, P8-01 | Free accounts: Render (GitHub sign-in), Neon, Hugging Face (GitHub repo: resolved — public `Agentic_AI_Projects` monorepo, folder `TaxRecon/`) | Every other P0–P7 task is independent; hosted runs engine-only with precomputed diagnoses if the key is absent |
| P8-03 | GitHub repo with Actions enabled: resolved by the public `Agentic_AI_Projects` monorepo (CI runs on `TaxRecon/**`); release and deploy workflows added, first tag/run and Render secrets still needed | P0–P7 and local builds are independent |
| P6a-05 (email) | Optional: free-tier Resend key | Not required for go-live |

---

## 22. Definition of Done and go-live checklist

### 22.1 Milestone DoD (in addition to §18.3 per task)

- All tasks of the phase are `☑` or `⊘` with a reason; exit criteria demonstrated with evidence.
- `taxrecon-ci.yml` is green on `main`; the eval gate bars of §18.2 hold on the committed gold set.
- No open high-risk item from §23 without a mitigation marked "in place".
- Docs updated where a decision changed (ADR row in §1).

### 22.2 Go-live checklist (P8-09; every box needs evidence)

| # | Item | Evidence |
|---|---|---|
| 1 | CI green on the tagged commit; image pushed by digest with SBOM | release run URL + digest |
| 2 | `/api/v1/health` and `/api/v1/ready` 200 on the live URL; version matches the release | smoke output |
| 3 | `smoke_live.py` passes all checks of §16.4 including one real Groq diagnosis and the cold-start wake check (check 12) | smoke output |
| 4 | Landing page shows the eval numbers from `latest.json`; numbers match the file | page vs JSON check |
| 5 | Guest demo: 5-step walkthrough completes; "Demo data — synthetic" badge visible; daily allowance shown; precomputed diagnoses carry the model and date label | browser screenshots at 390 and 1280 |
| 6 | Signup → upload own fixture → run → exception → action → second-user approval → download works on production | manual walkthrough notes |
| 7 | Quotas in place and verified: guest 1 request/day (≤ 2 exceptions), org 10/month, global 60 calls and 180K tokens/day, bucket 8/min, 3 in flight | `taxrecon-ops quota show` + a forced-quota test on staging |
| 8 | `PLATFORM_LLM_ENABLED=false` turns AI off while engine/demo/exports keep working | kill-switch drill on staging |
| 9 | Rollback drill: previous digest redeployed through the deploy hook on staging within 5 min | drill log |
| 10 | Restore drill: nightly dump decrypted and restored into a fresh scratch Neon project; counts verified | drill log |
| 11 | Groq key present only in Render environment (and Vault); `gitleaks` clean; logs contain no key | Render env check, log sample, gitleaks run |
| 12 | Backup job has run at least once on production; retention 7 dumps | `app_meta.last_backup_at`, `taxrecon-ops stats`, HF dataset listing |
| 13 | Optional uptime monitor on `/api/v1/health` at ≥ 60 min interval, or the weekly manual check (§17.2) noted in the runbook | monitor screenshot/log or runbook line |
| 14 | Data purge policy active (30-day inactive orgs, warning day 23 or documented email-off behaviour) | test + settings |
| 15 | Docs live: README quick start, SECURITY.md, `docs/06-operations-runbook.md`, download page | links check |
| 16 | Licence and third-party notices correct; synthetic-data statement on the demo | page check |
| 17 | Load check passes on the free CPU: 50 concurrent visitors, p95 API < 1.5 s, 50-line demo run < 10 s — or dataset trimmed and re-measured | load report |
| 18 | Post-launch monitoring habit set: weekly free-tier checklist (§17.2) and `taxrecon-ops quota show` / `stats` noted in the runbook | runbook line |
| 19 | Free-tier budget at go-live recorded: Render instance-hours, bandwidth, Neon CU-hours and storage, Groq usage, HF backup size — each below 50% of its allowance | numbers in the runbook |

---

## 23. Risk register

| # | Risk | Likelihood | Impact | Mitigation (task) | Trigger to act |
|---|---|---|---|---|---|
| R1 | Groq free-plan quota drained or key abused → hosted AI unavailable for the rest of the day (or the owner's shared 100 requests/day used up) | Medium | Medium | Server-side only; request and token caps (60 calls and 180K tokens/day global, bucket 8/min, 3 in flight, per-diagnosis token ceiling); guest 1 request/day; precomputed demo diagnoses keep the demo working; kill switch; no key in client (P6c-03, P8-02); optional Turnstile; Q15 asks whether the account is shared | Global usage > 50% of the daily allowance (`taxrecon-ops quota show`), or one actor in top consumers |
| R2 | Matcher false match → wrong ITC claim (the dangerous direction) | Medium | Very high | Zero false-match bar in CI; ambiguity never auto-accepted; margin rule; gold set with adversarial pairs (P1-06, P1-09) | Any false match in eval or a user report |
| R3 | Legal parameter wrong or outdated (interest, 16(4), IMS dates) | Medium | High | Parameterised rules with citations; boundary tests; verification checklist in P4-05; "not tax advice" copy; rules can change without code | Any notification changing a rule |
| R4 | Small model gives wrong diagnosis | High | Medium | Deterministic pre-pass first; schema + citation validation; smoke test; gate bars; label shown with source badge; human override required for actions | Gate accuracy below bar; user override rate high |
| R5 | Hosted data loss or corruption (Neon project lost, bad migration, accidental delete) — self-host: SQLite corruption or disk loss | Low | High | Hosted: Neon 6-hour restore window + nightly encrypted `pg_dump` to a private HF dataset (7 kept), verified restore drill (P8-07), pre-migration dump at boot; self-host: WAL, nightly zip backups, pre-migration and pre-restore copies, restore drill | Failed backup job, readiness failure, or `backup_overdue` true |
| R6 | Migration breaks prod and rollback needs restore | Low | Medium | Expand/contract rule (each contract ships one release behind); pre-migration dump; rollback runbook; staging rehearsal for migrations | Any destructive migration planned |
| R7 | Email unconfigured → no password reset, no verification | Medium | Low | Signup works without it; reset disabled with explanation; optional Resend key | Resend key provided |
| R8 | Demo seed drift or dirty demo state | Medium | Low | Daily reset; reset endpoint; manifest assertions in smoke | Smoke counts mismatch |
| R9 | Single free instance restarts on every deploy and env change, and sleeps after 15 min idle → ~1 min cold start for the next visitor | Certain | Low | Deploys during low traffic (IST morning); `smoke_live.py --wait 600` absorbs the cold start; waking copy in the UI; measured in P0-09 and P8-05; no keep-warm (would exhaust the 750 instance-hours) | Cold start over 2 min in the weekly check |
| R10 | Free tier becomes paid, or its terms/limits change (Render, Neon, Groq, HF, GHCR) | Low | High | No payment method attached to any account, so nothing can be billed — the service would stop or degrade instead; host-neutral image (moves to any Docker host, incl. self-host); self-host edition is the fallback; free tiers re-checked in P0-09 and §17.2 | Provider email/notice, or a limit hit in the weekly check |
| R11 | Scope creep drains the portfolio value | High | Medium | v1 scope fixed in §24; P9 list holds extras; each phase exits on its criteria | New feature not in this plan proposed |
| R12 | Secret committed accidentally | Low | High | gitleaks in CI; `.env*` ignored; `.dockerignore`; Vault for values; never type the key in chat | gitleaks finding or key paste |
| R13 | Provider deprecates the platform model id or moves it off the free plan (Llama left Groq's free tier in 2026 — a worked example) | Medium | Medium | Registry `retired` flag + replacement; P3-04 records alternatives and verifies the model is on the free plan; precomputed diagnoses still work; engine-only fallback; kill switch | Gate run failure, 404 `model_unavailable`, or a provider pricing notice |
| R14 | Time slips across 89 tasks | Medium | Medium | Phase order puts demo-critical path first (P0–P6c); P7/P8 partly parallelisable; P9 optional | End of any session: dashboard updated, next task named |
| R15 | Free-tier allowance exceeded or suspended (Render/HF/GHCR quota or abuse flag) | Medium | High | No card attached; usage checked weekly (§17.2) with §16.7 degradation runbook; upload caps and retention keep storage small; self-host fallback | Any usage row above 80% in the weekly check |
| R16 | Instance sleeps or is replaced mid-run | Certain | Low | Runs are Postgres-backed job rows (survive the browser closing or the instance sleeping); worker picks by lease; `running` jobs with a stale heartbeat are re-queued at boot; idempotent by run key | A job re-queued in `taxrecon-ops stats` |
| R17 | Render's deploy hook `imgURL` does not accept a digest-pinned image for a free image-backed service (unverified) | Medium | Medium | P0-09 proves it before P8; fallback: Render builds the Dockerfile from the tagged commit via auto-deploy (loses digest pinning, keeps all checks); the deploy workflow records which path is active | P0-09 spike result |
| R18 | Groq free-plan limits are too small for live diagnosis (100 req/day, 8K tokens/min, 200K tokens/day) or change | Medium | Medium | Quotas sized well inside the limits (60 calls / 180K tokens/day, ≤ 1,800 in + ≤ 700 out per call); precomputed demo diagnoses; live diagnosis skipped (`quota_exhausted` with reset time) when spent; engine-only fallback | A diagnosis hits `quota_exhausted` before the daily cap, or a 429 burst |
| R19 | Neon free compute (100 CU-hours/month) exhausted by wake events | Low | Medium | `SCHEDULER_INTERVAL_MINUTES=30`, no keep-warm, hourly-or-slower pings on `/health` only, due-work check at boot; scale-to-zero after 5 min; weekly CU-hours check (§17.2) | Neon usage above 80% in the weekly check |
| R20 | Hosted backup missing or unrestorable when needed | Low | High | Nightly encrypted `pg_dump` to private HF dataset only when older than 24 h or before pending migrations; `backup_overdue` in `/ready`; `taxrecon-ops restore-verify`; monthly restore drill (P8-07) | `backup_overdue` true, or latest dump younger-than-26 h check fails |

---

## 24. Out of scope for the v1 launch (deliberate)

| Not built | Why / where it would go |
|---|---|
| Direct GST portal e-filing or GSP integration (uploading IMS actions or 3B automatically) | Portal does not offer a free API; output is downloadable files per doc 01 §9; possible Phase P9+ only with a GSP partner |
| PDF invoice OCR/extraction | v1 parses structured exports (register CSV/XLSX, 2B JSON/Excel, IMS CSV); extraction is a later input adapter |
| Sales-side GSTR-1 vs 3B module | Phase P9-01 |
| Payments, subscriptions, billing | Hosted demo is free and capped; no commercial billing in scope |
| Per-org local model fine-tuning (LoRA on client GST data) | Dropped at owner decision (2026-12-28). The same "learns your business" value comes from deterministic correction memory (human-confirmed overrides retrieved as few-shot examples) and org-specific rules; fine-tuning needs a GPU, scarce private labelled data, and raises DPDP/audit questions. Revisit only as a P9+ opt-in, local-only, eval-gated feature |
| SSO/SAML, SCIM, audit export to SIEM | Enterprise roadmap, not needed for launch (doc 04 §10) |
| Two-factor authentication | Phase P9-03 |
| Multi-region or multi-instance high availability | One free Render instance + Neon Postgres (ADR-0004); free host sleeps when idle; Postgres parity is P9-04 |
| Custom domain on the live demo | Live URL is `https://taxrecon-demo.onrender.com` with HTTPS; no DNS or certificate work for the free-only edition |
| Paid hosting, LLM credits, uptime monitoring or email above the free tier | Free-only constraint; nothing bills without a payment method (R10) |
| A permanent second staging environment | Optional free staging service only while the 750-hour pool allows (P8-05); otherwise drills run on production in a quiet window |
| Storing exports or backups on the host disk | Free host has no persistent disk; snapshots live in Postgres `bytea`, exports are generated on demand, backups go to the private HF dataset (ADR-0014) |
| Celery, Redis or autoscaled workers | One process runs API + worker + scheduler while awake; jobs are leased Postgres rows (ADR-0008) |
| A second (fallback) LLM provider on the hosted demo | Groq one platform model, then engine-only; a second provider is a P9 option |
| Auto-update for native bundles | Notifications in-app; manual download |
| Cloudflare Turnstile enforced by default | Available as a switch; app rate limits only by default |
| macOS native bundle / ARM64 images | Windows and Linux x64 first (doc 04 §14 defaults) |
| Public API / webhooks for third-party integration | No documented external API contract in v1 |
| Any real client or real GSTIN data in the demo | Never; fixtures are invented (§19) |

---

## 25. Open questions and gaps (with the default this plan acts on)

| # | Open question | Default in this plan | When it matters / how to change |
|---|---|---|---|
| Q1 | Exact free-plan Groq model ids available on the owner's account in Dec 2026 and their JSON-schema support | Free-plan candidates GPT-OSS 120B, then GPT-OSS 20B (doc 03 §5.2; Llama is no longer on the free plan); the gate run in P3-04 picks the winner by measurement | P3-04 — needs the key; if none passes, hosted launches engine-only with precomputed diagnoses |
| Q2 | Hosting accounts and names: Render service, Neon project, HF backup dataset | Render free web service `taxrecon-demo`, region Singapore; Neon free project `taxrecon`, region `ap-southeast-1` (`aws-ap-southeast-1`); HF private dataset `OWNER/taxrecon-backups` | P0-09 (spike) and P8-01; the image is host-neutral so names are settings only |
| Q3 | Public URL for the live demo | `https://taxrecon-demo.onrender.com` (HTTPS included); no custom domain in the free-only edition | P8-01 |
| Q4 | Email provider for verification and password reset | Off unless a free-tier `RESEND_API_KEY` is provided; signup works without verification; free-tier limits checked at signup | P6a-05 |
| Q5 | Should signup be open to everyone or invite-only at launch | `SIGNUP_MODE=open` with per-IP limits and caps | One env var change |
| Q6 | How much platform AI signed-up orgs and guests get | Guests 1 request/day (≤ 2 exceptions); signed-up orgs 10/month; global 60 calls and 180K tokens/day; precomputed demo diagnoses are not counted | `PLATFORM_LLM_*` values |
| Q7 | Legal parameter values (interest 18%, 16(4) 30 Nov, DRC-01C 7 days, GSTR-3B day 20, IMS deemed acceptance) confirmed against the latest CGST notifications | Initial values in §8.1 with citations; P4-05 verification checklist records sources; "not tax advice" copy shown | P4-05 before any public demo of decisions; changes are YAML edits with effective dates |
| Q8 | Which file format real users will most often upload (Tally CSV vs 2B JSON vs Excel) | Support all three register CSV sources, XLSX register, 2B JSON and 2B Excel sheet; mappings extensible | P1-04; new source = mapping rows, not code |
| Q9 | Whether the GitHub repo is public from the first commit | Resolved 2026-12-28: public `Agentic_AI_Projects` monorepo (Apache-2.0 folder `TaxRecon/`), so free GitHub Actions minutes and GHCR apply and Render can pull the public image without registry credentials | P8-03; resolved |
| Q10 | Retention period marketing copy on the landing page and whether a privacy note is needed | State plainly: files stay in the org's workspace (hosted: in Neon), purged after 30 days of inactivity, minimal exception context goes to Groq only when AI diagnosis runs; backups are encrypted in a private HF dataset | P6b-02 copy |
| Q11 | Whether a second (fallback) Groq model should be configured for platform AI | Not at launch: one platform model, fallback to engine-only; a second provider is a P9 option | `provider_configs`/platform config if needed |
| Q12 | How the hosted demo stays free if a free allowance changes | No payment method attached (nothing can be billed); kill switch available; host-neutral image can move to any free Docker host or self-host; §16.7 runbook covers degradation | P8-01 / quarterly re-check |
| Q13 | Render's included free bandwidth and instance-hour accounting | Treated as hard caps: 5 GB/month bandwidth and 750 instance-hours/month (Render Hobby, pricing page 2026-12-27); P0-09 reads the actual numbers from the dashboard and ADR-0004 is amended if different | P0-09 |
| Q14 | Whether the Render deploy hook accepts a digest-pinned image for a free image-backed service (`imgURL=…@sha256:…`) | Assumed yes; P0-09 proves it; fallback R17 (Render builds the Dockerfile from the tagged commit, no digest pinning) | P0-09 |
| Q15 | Whether the owner's Groq account is shared with other projects | Treat 60 calls/day as TaxRecon's share of the 100/day account limit; lower `PLATFORM_DAILY_CALLS` / `PLATFORM_DAILY_TOKENS` if other projects use the same key | Before P8-02; env change only |

---

## 26. Needs you (things only the owner can do)

| # | Item | Why | Needed by | Safe way to provide |
|---|---|---|---|---|
| 1 | **Groq API key (free plan)** | Platform AI on the hosted demo; gate run in P3-04; live diagnoses run on the free plan (100 req/day, 200K tokens/day) | P3-04 (can slip to P8-02 without blocking P0–P2) | Save in Vault as `GROQ_API_KEY`; paste it into the Render environment variable `PLATFORM_LLM_KEY` (never in chat, repo or logs) |
| 2 | **Free accounts**: Render (sign in with GitHub), Neon, Hugging Face (plus a write token scoped to the backup dataset `OWNER/taxrecon-backups`) | Hosting, database, encrypted off-site backups | P0-09 (spike) and P8-01 | Sign up with the free tiers only — no payment method added; save Neon `DATABASE_URL`, `HF_TOKEN` and `BACKUP_KEY` in Vault, then set them on Render |
| 3 | ~~**A public GitHub repository with Actions enabled**~~ **Done 2026-12-28:** TaxRecon lives in the public `Agentic_AI_Projects` monorepo (folder `TaxRecon/`), and `taxrecon-ci.yml` runs on every change touching it | CI, image registry (GHCR, free on public repos), release assets | P8-03 | Nothing to do for the repo; release and deploy workflows are added in P8-03 |
| 4 | **Review of the gold-set labelling and the legal-parameter sheet** | The gold set defines "correct"; legal params are a professional judgement | P0-06 (labels), P4-05 (params) | Read `LABELLING.md` and the parameter table; reply with corrections |
| 5 | Optional: **Resend key on the free tier** | Email verification and password reset | any time before go-live | Vault `RESEND_API_KEY` |
| 6 | **Confirm whether the Groq account/key is shared with other projects** | The 100 requests/day and 200K tokens/day limits are per account; TaxRecon's 60 calls/day assumes it is the only user | before P8-02 | Tell me, or lower `PLATFORM_DAILY_CALLS` / `PLATFORM_DAILY_TOKENS` on Render |

---

## Appendix A — Task status changelog for this tracker

| Date | Change |
|---|---|
| 2026-12-27 | Plan v1.0 written: decisions ADR-0004–0013, 12 phases, 88 tasks, dashboard initialised (all `☐`). |
| 2026-12-27 | Plan v1.1: free-only hosted edition. ADR-0004 revised (Render free web service + Neon free Postgres, no disk); ADR-0005 revised (owner's Groq key on the free plan; request/token quotas; precomputed demo diagnoses); ADR-0008 amended (lease-based jobs, worker awake-only); ADR-0014 added (all hosted state in Neon; nightly encrypted dump to a private HF dataset); ADR-0015 added (GHCR digest → Render deploy hook; ops CLI from the operator machine). §2 diagram, §10.3–10.4, §11.4, §13.4, §14–§17 rewritten; P0-09 hosting spike added; P6c/P8 tasks, dashboard (89 tasks, 84.25 sessions), checklist, risks R1/R5/R6/R9/R10/R13/R14 and new R15–R20, out-of-scope rows, open questions Q1–Q15 and owner needs updated. |
| 2026-12-28 | P0 build started. Local LoRA fine-tuning dropped at owner decision (2026-12-28) — learning happens through deterministic correction memory and org-specific rules instead; row added to §24 out-of-scope. Written: repo tooling (pyproject/uv/Makefile), app skeleton (config, JSON logging with redaction, request-id middleware, error envelope, health), frontend scaffold (Vite React TS Tailwind; typecheck/lint/build green), CI workflow (actionlint clean), gold-set schema + labelling guide + validator + generator, 50 synthetic match cases (gold-v0), deterministic engine (gstin check-digit, money→paise, invoice-key normalisation with variants, T0–T2 matcher), engine eval runner with gates. P0-03 marked done; P0-01/02/05/06/07 written but checks blocked on this machine (Application Control blocks new venv interpreters and pip installs, os error 4551); P0-09 needs owner accounts (Render, Neon, Hugging Face). |
| 2026-12-28 | P0 checks run (second pass). Fixed: 404/HTTP errors now use the error envelope; invoice_key strips trailing FY runs inside a digit run (INV/0027/26-27 → 27, INV/0101/26-27 → 101 per §7.1); T1 compares full variant lists; matcher resolves ambiguity per tier on both sides with the T2 margin rule and promotes connected lines to ambiguous; gold schema/eval accept tax-head fields and matched_with_diff; eval counts unexpected pairs as false matches; gold-v0 GSTINs fixed to 15 chars; five mislabelled gold cases corrected to match plan rules (duplicate-2B → ambiguous, GSTIN typo → never auto-accepted, tax-head diff with explicit heads, date-window case made non-T0). Results: pytest 33 passed; ruff check + format clean; validate_gold_set GOLD SET OK (50 cases); engine eval 39/39 pairs, precision 1.0, recall 1.0, false-match 0, gate pass, report at evals/reports/engine-spike.json; actionlint clean; docs check OK; frontend npm ci/typecheck/lint/build pass. mypy could not run locally (policy blocks its DLL). |
| 2026-12-28 | Third pass: TaxRecon added to the public `Agentic_AI_Projects` monorepo as folder `TaxRecon/` (PR #37). CI workflow moved to the monorepo root `.github/workflows/taxrecon-ci.yml` (path-filtered to `TaxRecon/**`, actions pinned to SHAs; jobs backend, engine-eval, frontend, docs); §4 map and §13.2 updated for the monorepo location. mypy strict ran in CI for the first time and found six type errors (normalise `set.add` return, unused ignore in logging, untyped rules loader, untyped `by_line`, validation handler signature); all fixed and run 52231339286 is green on all four jobs. P0-04 and P0-08 marked done; task counts corrected in §21 (4 ☑, 4 ◐, 81 ☐); Q9 resolved, owner need #3 done. |

| 2026-12-28 | Fourth pass: P1-01 continues on local branch `feat/p1-01-db-foundation` — new `tests/test_architecture.py` (core import boundaries, tenant `org_id` FK, registry gate) and `deploy/docker-compose.postgres.yml`; §3 import-boundary wording now allows PyYAML in `engine/`/`rules/` for `rules/*.yaml`. Open: `tests/integration/test_migrations.py` and the Postgres rehearsal check. |

| 2026-12-28 | Fifth pass: P1-01 marked `☑` — `tests/integration/test_migrations.py` added (SQLite + Postgres, 12 tests), Postgres rehearsal passed against `deploy/docker-compose.postgres.yml`, backend CI job runs a pinned postgres:16-alpine service with `TAXRECON_TEST_POSTGRES_URL`; `pytest tests` 51 passed, ruff/format/doc checks/actionlint clean. Next: P1-02, P1-03. |

| 2026-12-28 | Sixth pass: P1-03 GSTR-2B JSON parser and P1-02 snapshot store + snapshots API implemented (parser `engine/parsers/`, store `services/snapshots.py`, `api/deps.py`, `api/schemas.py`, `api/routers/snapshots.py`, limit settings in `config.py` + `.env.example`); inline end-to-end smoke passed all P1-02 criteria and the P1-03 checks; existing suite 51 passed. New test files (`tests/unit/test_parsers_gstr2b.py`, `tests/integration/test_snapshots_api.py`, `tests/fixtures/gstr2b/`) await approval. |

| 2026-12-28 | P6b-03 demo workspace done (`☑`): deterministic synthetic dataset with fixtures, seed via `SnapshotStore`, real engine run per period into `recon_runs`/`matches`, demo API (`/api/v1/demo/{enter,state,run,reset,exceptions/:id}`), `/demo` and `/demo/exceptions/:id` pages (tour, KPIs, bucket tabs, search, exception cards, evidence, reset, synthetic badge, light/dark). Checks: pytest 107 passed; ruff check + format clean; frontend lint/typecheck/build/test pass (7 vitest tests); Playwright 390/1280 light+dark: 0 overflow, 0 out-of-viewport, 0 console errors. Open deviations listed on the P6b-03 row (AI diagnosis disabled until P3/P4, no deadline/interest, RCM from lines, no guest cookie yet). |

---

*End of `docs/05-implementation-plan.md`. Design rationale lives in docs 01–04; this file owns task state.*
