# TaxRecon — Core Architecture

**Status:** living document · **Last updated:** 2026-12-27
**Companion docs:** [`01-problem-landscape-and-differentiation.md`](./01-problem-landscape-and-differentiation.md) (problem, market, differentiation) · [`03-llm-providers-and-model-compatibility.md`](./03-llm-providers-and-model-compatibility.md) (local model and API-key access, model eligibility) · [`04-deployment-and-editions.md`](./04-deployment-and-editions.md) (hosted demo and downloadable editions) · [`05-implementation-plan.md`](./05-implementation-plan.md) (implementation plan and progress tracker)

---

## 1. Requirements and constraints

### Functional (from the problem research — doc 01, sections 7–8)

- F1 Ingest purchase register (Tally/Zoho/Busy CSV exports; bill PDFs later), GSTR-2B JSON/Excel, IMS status export.
- F2 Normalise and validate (GSTIN check digit + PAN extraction, invoice-number keys, credit notes as negatives, RCM removal, amendment pairing) while preserving original raw rows as evidence.
- F3 Match register vs 2B: exact tier, then fuzzy tiers, with cross-month carry-forward of unmatched items.
- F4 Diagnose every unmatched/mismatched item with a root-cause label **and the evidence that produced it**.
- F5 Decide: claim now / defer / chase supplier / reject-or-reverse in IMS, with deadline maths (16(4), DRC-01C) and interest exposure (Section 50(3), 18%).
- F6 Act as drafts: supplier follow-ups, IMS action list, GSTR-3B Table 4 summary, notice-response pack — all human-approved.
- F7 Audit trail: approvals, input snapshots, reasoning traces; exceptions auto-close when the supplier files next month.
- F8 Eval harness: frozen gold set, match precision/recall and diagnosis accuracy reported per release.
- F9 Model choice by the organisation: a **local model** (discovered automatically on the machine) or an **API key** for a hosted provider, with a compatibility floor and gate; the engine runs with no model at all (doc 03).
- F10 Deployable as a hosted demo any organisation can try, and downloadable for self-hosting (Docker or native bundle) with multi-organisation tenancy, roles and an approval workflow that separates preparer from approver (doc 04).

### Non-functional constraints and assumptions

| Constraint | Value / assumption |
|---|---|
| Scale | Single business or CA practice per organisation; 100s–1,000s of purchase invoices per month; batch (monthly), not real-time; hosted demo serves several organisations from one instance |
| Latency | A full recon run over one month's data in minutes; agent diagnosis seconds per exception |
| Privacy | Financial records stay on the machine/infrastructure that runs TaxRecon; no purchase data leaves it except the minimal redacted exception context sent to the chosen LLM provider — or nowhere at all with a local model or no-LLM mode |
| Data access | **Upload-based** (2B JSON, register exports) — no GSP licence in v1 |
| Consistency | Recon state is append-corrected: re-running a period is idempotent; source-of-truth snapshots are immutable |
| Stack | Python 3.12, FastAPI, SQLite in WAL mode by default (Postgres selectable via `DATABASE_URL`), one container serving API + built UI |
| Compliance posture | The system **never files** anything; every outward action is a draft awaiting human approval |
| Deployment | One codebase, three editions — hosted demo, Docker self-host (optional local-LLM container), native bundle; Apache-2.0 (doc 04) |
| Model access | Provider-agnostic: local runtime (Ollama / LM Studio / llama.cpp / vLLM) or API key; a model must meet the 7B / tool-calling / structured-output / 32K-context floor and pass the evaluation gate (doc 03) |

## 2. Design principles

1. **The LLM never touches match arithmetic.** Matching is pure, deterministic, unit-tested Python. This is what every serious vendor converges on, and it is what makes the output auditable.
2. **LLM at the edges, evidence at the centre.** Agents do diagnosis (with cited evidence), supplier-message drafting and eligibility argument. Every agent output links back to the rows it was derived from.
3. **Snapshots are immutable, state is derived.** Raw uploads are stored verbatim; all matched/diagnosed/decided state can be rebuilt from snapshots + code, so a code change never silently rewrites history.
4. **Human approval is a workflow state, not a UI afterthought.** Draft → reviewed → approved → exported, with who/when recorded.
5. **Evals are a first-class artifact**, not a test folder: the gold set ships with the repo and its scores are published per release.

## 3. Options considered

| | Option A — Pipeline + LLM bolt-on | **Option B — Agentic orchestrator over a deterministic engine (chosen)** | Option C — Autonomous agent |
|---|---|---|---|
| Shape | Fixed script: ingest → match → Excel out; LLM chat widget beside it | Orchestrator routes work to specialist agents; matching/decision are deterministic tools the agents must call | One LLM agent drives everything, including matching and filing |
| Match quality | Good (deterministic) | Good (same deterministic engine) | Poor/unverifiable — LLM arithmetic, no eval stability |
| Diagnosis depth | Shallow — chat without cross-month state | Deep — diagnosis agent reads exception state, history, evidence | Potentially deep but untraceable |
| Auditability | High for match, none for chat | High — every agent step is a logged tool call with evidence | Low — free-form reasoning traces only |
| Complexity | Low | Medium — orchestrator + tool contract | Low code, high risk |
| Differentiation | None — equals GST Copilot/Xegality | Diagnosis + evals + audit trail = the gaps in doc 01 §10 | Undifferentiated from the 0–6★ hobby agents |
| Verdict | Rejected: competes with the commodity layer | **Chosen** | Rejected: unsafe with money and deadlines |

**ADR-0001 (decision):** build TaxRecon as **Option B** — a specialist-agent architecture where the deterministic reconciliation engine and the decision rules are *tools* invoked by agents, never replaced by them; the LLM layer owns diagnosis, drafting and explanation only; all writes wait for human approval.

Consequences: (+) auditable arithmetic, stable evals, safe failure modes; (−) more moving parts than a pipeline, requires a strict tool-call contract and an agent-action log; (−) diagnosis quality is bounded by the gold set, so evals must be built early.

**Options also weighed for model access (doc 03 §2):** (a) a single hosted provider key built into the product — rejected: an organisation's invoice context would flow through the operator's account and the operator pays for every user; (b) API key only — rejected: organisations with confidentiality or air-gap requirements could not use the agent layer, and it makes the demo cost money per visitor; (c) **local model or API key behind one provider interface** — chosen.

**ADR-0002 (decision):** agent access to a model is **provider-agnostic and local-first** — one internal provider interface with a local-runtime adapter and API adapters, a versioned model registry, and an evaluation gate (floor §3.1 of doc 03 plus smoke test and full gold-set run) that alone decides whether a model is labelled Supported. The engine always works with no model configured; the LLM never picks its own provider or model.

Consequences: (+) an organisation can keep everything on its own hardware, use whichever key it already has, or run engine-only; the supported list is a measured result, not a vendor claim, and is a visible differentiator; (−) the provider layer is a new surface to test per provider and per local runtime, and the registry needs upkeep as model ids change; (−) the compatibility gate costs tokens on first connect and maintainer time per model.

**ADR-0003 (decision):** **one codebase, three editions** — hosted multi-organisation demo, self-host Docker (with optional local-LLM container), and a native bundle for machines without Docker. Multi-organisation tenancy is the base model everywhere (`org_id` on every tenant table, roles with Preparer and Approver separated); SQLite in WAL is the default store for the self-host editions, Postgres is selected via `DATABASE_URL` and is what the hosted edition runs on, so both paths stay tested (details in doc 04).

Consequences: (+) any organisation can evaluate the real product at a URL and then take the same product in-house; (−) auth, roles, tenancy filters and packaging become first-class work that a single-user tool would skip; (−) the hosted edition cannot use local models, so it offers API key, capped platform key or engine-only; (−) the hosted edition runs on free tiers only (ADR-0004/0005/0014/0015 in doc 05), so it has no persistent disk, sleeps when idle, and keeps all state in Postgres with byte-budgeted snapshots.

## 4. C4 — System context

```mermaid
C4Context
  title TaxRecon — system context
  Person(ca, "CA / business owner", "Uploads data, reviews diagnoses, approves actions")
  System(taxrecon, "TaxRecon", "GST ITC reconciliation agent: match, diagnose, decide, draft")
  System_Ext(gstportal, "GST portal", "GSTR-2B JSON, IMS status export (manual download in v1)")
  System_Ext(tally, "Tally / Zoho / Busy", "Purchase & sales register exports")
  System_Ext(llm, "LLM provider", "Local runtime (Ollama / LM Studio / llama.cpp / vLLM) or hosted API with the organisation's key — or none")
  Rel(ca, taxrecon, "uploads data, approves drafts")
  Rel(tally, taxrecon, "register CSV/Excel exports")
  Rel(gstportal, taxrecon, "2B JSON, IMS status files")
  Rel(taxrecon, llm, "redacted exception context; expects labelled diagnosis back")
```

Trust boundary: everything inside TaxRecon is deterministic and auditable; the LLM sits **outside** it and its outputs are treated as untrusted suggestions until recorded with evidence by the deterministic layer.

## 5. C4 — Containers

### 5.1 Self-host editions (Docker, native bundle, development)

```mermaid
flowchart LR
  subgraph client["Web UI (local)"]
    ui["Dashboard: exceptions,\ndiagnoses, approvals, exports"]
  end
  subgraph server["FastAPI app"]
    api["REST API\n(run, exceptions, approve, export)"]
    orch["Orchestrator\n(runs the 7 stages)"]
    subgraph agents["Agent layer (LLM, untrusted)"]
      diag["Diagnosis agent"]
      draft["Supplier-comms agent"]
      elig["Eligibility agent (S.17(5))"]
    end
    subgraph core["Deterministic core (no LLM)"]
      ingest["Ingest & normalise"]
      match["Match engine"]
      decide["Decision rules\n(deadline & interest maths)"]
      audit["Audit & snapshot store"]
    end
    eval["Eval harness + gold set"]
    llm["Provider layer\n(local runtime | API adapters,\nregistry + gate)"]
    db[("SQLite / Postgres\ndatabase")]
  end
  ui --> api --> orch
  orch --> ingest --> match --> decide
  orch <--> agents
  agents -->|"tool calls only"| match & decide & audit
  agents --> llm
  core <--> db
  orch --> db
  eval --> core
```

### 5.2 Hosted edition (free tiers: Render free + Neon free)

```mermaid
flowchart LR
  visitor["Visitor browser\n(phone or desktop)"] -->|"HTTPS"| edge["Render free web service\none container: FastAPI + built SPA + in-process worker\n512 MB RAM · 0.1 CPU · ephemeral disk · sleeps after 15 min idle"]
  subgraph proc["Container process (single instance)"]
    api["REST API + SPA static files"]
    worker["Job worker + due-work scheduler\n(runs only while the instance is awake)"]
    api -->|"enqueue + wake event"| worker
  end
  edge --> api
  proc -->|"pooled TLS connection (pgbouncer)"| neon[("Neon free Postgres\nSQLite-equivalent schema, Alembic migrations\nsnapshots + exports as bytea/jobs/quotas/runs/agent_runs")]
  worker -->|"only when platform AI runs, under quota:\nminimal evidence context"| groq["Groq API (free plan)\nowner's key held server-side"]
  worker -->|"nightly encrypted pg_dump\nwhen overdue at boot"| hf[("Private Hugging Face dataset\nbackups, 7 kept")]
  api -->|"signup / reset mail if configured"| mail["Resend (optional)"]
  gh["GitHub Actions (free, public repo)\n→ GHCR image by digest"] -.->|"deploy hook with imgURL=@sha256"| edge
```

What this means in practice (full rules in doc 05 §10.4, §11.4, §16):

- **No persistent disk.** The container filesystem is scratch space for the duration of one request or job; everything durable (database, snapshots, exports, job rows, quota counters, guest sessions, audit log) is in Neon Postgres. Exports are generated on demand into the response, not stored as files.
- **Sleep and wake.** Render stops the instance after 15 minutes without inbound traffic and starts it on the next request (~1 minute; browsers see Render's loading page). Every start runs the boot sequence: migrate, re-queue stale jobs, then due work (demo reset, backup if overdue, purge). A browser that is polling a running job counts as inbound traffic and keeps the instance awake for the duration of that run.
- **State is durable across sleep.** Nothing depends on process memory: quotas and guest allowances are rows in Postgres, jobs carry leases and heartbeats, and a job interrupted by a sleep or a redeploy is re-queued at the next boot and resumes idempotently (same snapshot hash and run key ⇒ no duplicate rows).
- **Single writer.** One instance and one worker process at a time; the daily-quota counters are taken under a Postgres advisory lock (`pg_advisory_xact_lock`) instead of SQLite's `BEGIN IMMEDIATE`.

## 6. Components

### 6.1 Ingestion & normalisation (deterministic)
- Parsers: GSTR-2B JSON (official format), 2B Excel fallback, Tally/Zoho/Busy CSV register exports (column-mapping config per source; skip title/total rows).
- Every upload stored verbatim as an immutable snapshot (`snapshot_id`, file hash, upload time); parsed rows reference the snapshot so any number can be traced to the raw row. Self-host keeps snapshot bytes under `/data/snapshots/<org_id>/<sha256>`; the hosted edition keeps them in the `snapshots.raw_bytes` column in Postgres (gzip-compressed when it helps), because it has no persistent disk.
- Validation: GSTIN check digit + PAN/state extraction; invoice-number normalisation (strip punctuation, zero-padding variants); credit notes as negative lines; RCM entries flagged out of supplier matching; amendment pairing; per-source row counts with hard failure on totals mismatch.

### 6.2 Match engine (deterministic, the highest-weight stage)
Tiered, each tier emits pairs with a match method recorded:

1. **T0 exact:** normalised invoice key + supplier GSTIN + total.
2. **T1 formatting:** key variants (punctuation/spacing), same supplier; tax heads (IGST vs CGST+SGST) compared per head.
3. **T2 fuzzy:** within supplier + date window (±45 days): amount ±₹1, shortened invoice numbers (`INV-27` ⊂ `INV/0027/26-27`), Levenshtein on the numeric part; score threshold, ties reported not auto-picked.
4. **T3 carry-forward:** unmatched 2B lines searched against register months ±1 and against the open-exception store (late filers).
5. Outputs: `matched`, `matched_with_diff` (tax-head deltas kept), `open` (register-only), `missing` (2B-only), each with its tier and score. Ambiguity (two candidates for one line) is **never resolved silently** — it becomes an exception.

### 6.3 Exception store (the cross-month state)
Open items keyed by (supplier GSTIN, normalised invoice key) with: first seen period, last seen 2B period, amount, current status (`open → diagnosed → actioned → closed`), auto-close when a future 2B contains the line, and 16(4)/DRC-01C deadline fields computed by the decision layer.

### 6.4 Diagnosis agent (LLM, evidence-bound)
- Input: the exception record **plus** its evidence rows (register row, 2B rows checked, prior-month lookups, GSTIN validation result) — never raw files.
- Constrained output: one label from the fixed taxonomy (doc 01 §5) + confidence + a natural-language explanation that must cite the evidence ids it used. Free-form labels are rejected by schema.
- Runs only when the deterministic layer can't already explain the item (e.g. T3 carry-forward candidates found ⇒ timing); deterministic explanations take precedence.

### 6.5 Decision layer (deterministic)
- Pure functions: for each diagnosed exception → recommended action (`claim`, `defer`, `chase`, `reject_or_reverse`) + interest exposure at 18% p.a. + deadline dates (16(4) cutoff, DRC-01C 7-day window, IMS deemed-acceptance date).
- Unit-tested against the gold set; the LLM may draft *text about* a decision, never compute one.

### 6.6 Action drafting & approval workflow
- Supplier follow-up letter drafts (comms agent), IMS bulk action list (CSV for the 500-invoice portal limit), GSTR-3B Table 4 summary, notice-response pack.
- Status machine per action: `draft → reviewed → approved → exported`, with actor and timestamp recorded; nothing is auto-sent or auto-filed in v1.

### 6.7 Eval harness
- `evals/gold_set/`: frozen invoice pairs with expected match tier and diagnosis label; `make eval` runs the full engine + agent over it and reports match precision/recall, diagnosis accuracy, false-match rate (the dangerous direction), latency and token cost — compared against the key-normalised Excel baseline. Scores published in the README per release.
- The same gold set powers the model layer: the 10-case smoke test run on first connect of any model, and the full evaluation gate whose scores decide whether a model is labelled Supported in the registry (doc 03 §3.3, §4, §10). Gate results are published per model, per release, with the gold-set version.

## 7. Data model (SQLite / Postgres, core tables)

Every tenant-owned table carries `org_id` as the tenancy boundary (doc 04 §7); the indexes on query paths lead with it.

- `orgs`, `users`, `memberships`, `sessions`, `invites` — tenancy and access (roles: Owner / Admin / Preparer / Approver / Viewer)
- `provider_configs` — organisation's model access: mode (local/API/engine-only), provider or local runtime, model, encrypted key or connection details, tier from the compatibility gate, smoke-test result
- `usage_ledger`, `model_checks` — token and cost per run; stored smoke-test/gate results per model
- `snapshots` — id, org_id, kind (register/2b/ims), period, file hash, storage (`fs` path on self-host, `db` bytea on hosted), original size, stored size, uploaded_at
- `suppliers` — org_id, gstin, pan, legal name, state, first/last seen
- `invoice_lines` — id, org_id, snapshot_id, side (register/2b), gstin, raw invoice no, normalised key, date, taxable value, tax heads (igst/cgst/sgst/cess), is_credit_note, is_rcm, amendment_of
- `matches` — org_id, register_line_id, 2b_line_id, tier, score, method_notes
- `exceptions` — id, org_id, supplier_gstin, invoice_key, amount, first_seen_period, last_seen_period, status, diagnosis_label, diagnosis_confidence, evidence_ids, deadline_fields
- `agent_runs` — id, org_id, exception_id, agent, provider, model, prompt_template_version, prompt_hash, rendered_prompt, raw_response, tool_calls, input_tokens, output_tokens, latency_ms, retry_count, served_by_fallback, created_at
- `actions` — id, org_id, kind, payload, status (draft/reviewed/approved/exported), prepared_by, approved_by, approved_at
- `audit_log` — append-only, per org: every state change with before/after and actor

Self-host editions default to SQLite in WAL mode; the hosted edition runs Postgres (Neon free) selected by `DATABASE_URL`, with the same models and Alembic migrations.

## 8. Failure modes and degradation

| Failure | Behaviour | Degradation |
|---|---|---|
| No model configured / engine-only mode | Diagnosis agent disabled by choice | Engine still runs end-to-end; exceptions queue as `undiagnosed` with deterministic tier/tax-head notes; a supported run mode, not an error state |
| Local runtime down / model removed mid-period | Provider marked unavailable; discovery re-probed on demand | Engine unaffected; past diagnoses unchanged (each `agent_runs` row records its model); queued items stay `undiagnosed` |
| LLM API down / rate-limited | Retry with backoff → fallback provider if configured → park | Engine still runs end-to-end; exceptions queue as `undiagnosed`; circuit breaker stops retry storms |
| Platform AI quota reached (Groq free plan: 100 requests/day, 200K tokens/day, 8K tokens/min across the whole hosted demo) | New platform-funded calls refused with `quota_exhausted` and the reset time (00:00 UTC); circuit opens | Engine, decisions, exports, approvals and precomputed demo diagnoses unaffected; exceptions stay `undiagnosed`; visitors' own keys still work |
| BYOK spend cap reached (self-host, optional) | New agent calls with that key refused until next period or cap raise | Engine, decisions, exports, approvals unaffected; queue waits |
| Host asleep after 15 min idle (Render free) | First request waits for boot (~1 min); browsers get Render's loading page; the SPA shows "waking the demo" until `/api/v1/ready` is 200 | No data loss (all state in Postgres); in-flight runs resume from the job row |
| Host stops or is replaced mid-job (sleep, deploy, crash) | Lease heartbeat stops; next boot re-queues `running` jobs | Stages idempotent by snapshot hash + run key; no duplicate rows |
| Neon scales to zero after 5 min idle | First query waits ~0.5 s; boot absorbs it | `/api/v1/ready` returns 503 while the database is unreachable; UI shows "database unavailable" |
| Neon free monthly limit reached (100 CU-hours or 1 GB storage) | Compute suspended / writes refused until the 1st of the next month; `/api/v1/ready` reports `db_unavailable` | The static SPA still loads and explains the state; no charge is possible on the free plan |
| Render free monthly limit reached (750 instance-hours or bandwidth quota) | Service suspended until the 1st of the next month | No charge is possible on the free plan; eval numbers and downloads remain on the GitHub release and README |
| Nightly backup upload fails (Hugging Face) | Logged and due work retried at the next boot; backup overdue warning on `/api/v1/ready` detail | Neon's 6-hour restore window remains; backups are a second line, not the only one |
| Deploy lands while a job is running | Old instance finishes or the job is re-queued at the next boot | Same as "host replaced mid-job" |
| Many visitors during a diagnosis burst | Global token bucket (8 requests/min, 3 concurrent max) serialises calls; excess requests get 429 with retry-after | Engine-only completes immediately; diagnosis queue drains under the quota |
| Invalid / revoked API key | Clear provider-named error; model marked unavailable until updated | No retry storm; engine unaffected |
| LLM returns junk / hallucinated label | Schema validation rejects; one repair retry, then park; uncited evidence ids stripped by the deterministic validator | Exception stays `open`, flagged `diagnosis_failed` — never a guessed label |
| Model below the compatibility floor or failed smoke test | Blocked or warned per the tier system (doc 03 §4) | User is pointed to the listed compatible models; engine-only still works |
| Unparseable register export | Ingest fails hard with row-level errors | Nothing partially matched; user fixes the file (no silent data loss) |
| Ambiguous match candidates | Never auto-picked | Becomes an exception; human resolves |
| Duplicate upload / re-run | Idempotent by file hash | Re-run rebuilds derived state from snapshots; audit log keeps both runs |
| Clock/deadline wrongness | Deadline maths is pure functions from explicit period inputs | Unit-tested; no wall-clock surprises |
| DB corruption or bad migration | Self-host: database file + snapshot files are the backup unit. Hosted: Neon point-in-time restore (6 h on free) and the nightly encrypted `pg_dump` in the private Hugging Face dataset (7 kept) | Snapshots are immutable; derived state is rebuildable |
| Lost hosted database (Neon project deleted) | Restore latest `pg_dump` from Hugging Face into a new Neon project; set `DATABASE_URL` and redeploy | Back to last nightly backup; demo data is re-seeded |
| Lost master key (`TAXRECON_SECRET_KEY`) | Stored provider keys undecryptable | Data unaffected; provider keys re-entered; documented, accepted (doc 04 §14) |

## 9. Security and privacy

- All data on the machine/infrastructure running TaxRecon (self-host: SQLite/Postgres + snapshot files; hosted: Neon Postgres and the private backup dataset; the host's ephemeral disk only during a request or job); no GSP credentials in v1; no telemetry or phone-home in any edition.
- LLM prompts carry only the minimal exception context (GSTINs, invoice numbers, amounts) — no full registers; a no-LLM mode and prompt redaction config for sensitive clients; a local model keeps even that on the machine.
- Model access is gated by the compatibility floor and evaluation gate (doc 03); a model that fails them cannot serve the agent layer.
- Tenancy: every query filtered by the session's organisation id (never taken from the request body); cross-tenant access returns "not found"; tested with a two-organisation cross-boundary suite (doc 04 §6, §11).
- Accounts: Argon2id password hashing, HttpOnly/Secure/SameSite session cookies, sign-in throttling, optional TOTP, Preparer and Approver as distinct roles so approval is separation of duties, not a UI state.
- Secrets: provider keys encrypted at rest under `TAXRECON_SECRET_KEY` (env or generated secret file), masked in UI, redacted from logs and error text; no secrets in code or the repo; `.env` git-ignored.
- Uploads: size limits and type allowlists (JSON/CSV/XLSX), no execution or HTML rendering of uploaded content; local-model discovery probes loopback and the Docker host gateway only (SSRF guard).
- Append-only audit log; no delete path on audit or snapshot tables.

## 10. Delivery plan (reversible increments, riskiest assumption first)

| Phase | Ships | Proves / risk retired |
|---|---|---|
| **0. Spike (riskiest assumption)** | Gold set v0 (~50 hand-labelled pairs from real-world-style messy data) + T0/T1 matcher + precision/recall report | **The core bet: that a deterministic matcher can hit near-perfect precision on real messy invoice data.** If T0/T1 precision is low, the fuzzy design changes before anything else is built |
| 1. Recon core | Ingest (2B JSON + Tally CSV), full match tiers T0–T3, buckets report, SQLite store, eval harness in CI | Match quality measured, not claimed; baseline Excel comparison published |
| 2. Model access layer | Provider interface (local-runtime + API adapters), model registry, local-model discovery, key encryption, test-connection, cost ledger, trace log — API-first, no UI yet | Any supported model (local or API) serves a raw completion through one interface; keys never touch logs |
| 3. Compatibility gate | 10-case smoke test + full gold-set gate across the registry models; first published per-model results table | The Supported list is a measured result; the floor from doc 03 §3.1 is enforced in code |
| 4. Exception state + diagnosis agent | Cross-month tracker, diagnosis agent with evidence-bound labels on the provider layer, engine-only mode | Diagnosis accuracy on the gold set ≥ target; fallback chain and parking proven; audit log complete |
| 5. Decide + act | Decision rules with deadline/interest maths, IMS action list, supplier drafts, approval workflow (Preparer ≠ Approver), Table 4 summary | Human-in-the-loop workflow end-to-end; zero unapproved writes by construction |
| 6. Productise (doc 04 §13) | Accounts, organisations, roles; admin console; demo organisation; Docker + native bundle packaging; install/security docs; hosted deployment | Any organisation can try the hosted demo and download the same product; cross-tenant tests green in CI |
| 7. Second module | Sales-side GSTR-1 vs GSTR-3B check (own data only) | The most common notice trigger covered; reuse of the same engine |

Rollback per phase: each phase is a working system without the next; snapshots + audit log mean a bad run is discarded by restoring the previous snapshot and re-running.

## 11. Success criteria

- Match precision/recall on the gold set published every release; false-match rate (the dangerous direction) driven toward zero.
- Diagnosis accuracy on the gold set reported; every diagnosis traceable to evidence ids.
- Deterministic core runs with the LLM completely off (engine-only mode).
- Zero writes outside the approval workflow; full audit trail for any action.
- A one-month recon for a 500-invoice register completes in minutes on a laptop.
- Model layer (doc 03): every Supported model has a published gate score meeting the bar (schema-valid ≥ 99%, diagnosis accuracy ≥ 85%, correct abstention ≥ 80%, citation faithfulness 100%); an installed local model is discovered and selectable within one refresh; an API key saved is never shown again nor appears in any log; a failed provider call never blocks the engine and never produces a guessed label.
- Editions (doc 04): the hosted demo completes signup → demo run → upload → diagnosis → approval → export on the live URL; `docker compose up` and the native start script each reach a completed reconciliation from a clean machine; a second organisation cannot read any record of the first through any endpoint; backup → restore on a fresh install returns the same results.
