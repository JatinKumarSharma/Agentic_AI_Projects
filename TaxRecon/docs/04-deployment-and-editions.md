# TaxRecon — Deployment and Editions

**Status:** living document · **Last updated:** 2026-12-27
**Companion docs:** [`01-problem-landscape-and-differentiation.md`](./01-problem-landscape-and-differentiation.md) (problem, market) · [`02-architecture.md`](./02-architecture.md) (core architecture) · [`03-llm-providers-and-model-compatibility.md`](./03-llm-providers-and-model-compatibility.md) (local model and API key options) · [`05-implementation-plan.md`](./05-implementation-plan.md) (implementation plan and progress tracker)

---

## 1. What this document decides

TaxRecon is one codebase shipped in **three editions** so that it can be **demonstrated by any organisation at a public URL** and **downloaded and run locally** with no dependency on the hosted service:

1. A **hosted demo edition** — a multi-organisation web deployment anyone can sign up to and try (§3).
2. A **self-host Docker edition** — one command on the organisation's own server or laptop, optionally with a local LLM alongside (§4).
3. A **self-host native edition** — a downloadable bundle for a machine without Docker, started by a script that opens the browser at localhost (§5).

It also fixes the multi-organisation access model (§6), storage and tenancy (§7), secrets per edition (§8), limits (§9), backup/export/upgrade (§10), network posture (§11), download and release mechanics (§12), the productisation phases (§13), and assumptions and out-of-scope items (§14).

**ADR-0003 (decision):** one codebase, three editions, same features except where deployment forces a difference (the hosted edition cannot reach a local LLM runtime). All business logic, the deterministic engine, the agent layer, the provider interface and the database layer are shared; what differs is configuration, packaging and the tenancy boundary.

## 2. Editions at a glance

| | Hosted demo | Self-host Docker | Self-host native |
|---|---|---|---|
| **Who it is for** | Any organisation evaluating TaxRecon; portfolio visitors | An organisation deploying for its own use, including on a server or behind a VPN | An organisation or individual on a laptop without Docker |
| **How it is obtained** | Public URL, sign up in the browser | GitHub release: `docker compose up` (image pulled from the public registry) | GitHub release: a zip with a start script |
| **Runtime** | One container on a Render **free** web service (FastAPI serving the built web UI + in-process worker): 512 MB RAM, 0.1 CPU, ephemeral disk, sleeps after 15 min idle, wakes in ~1 min | Two containers by default (app, optional `local-llm` profile adds Ollama) | Python process on the machine (bundled runtime), browser opened at `http://127.0.0.1:<port>` |
| **Database** | **Neon free Postgres** (1 GB storage, 100 CU-hours/month, scale-to-zero after 5 min); snapshots and exports are stored in the database itself | SQLite in WAL mode on a volume (Postgres if `DATABASE_URL` is set) | SQLite file in a data folder next to the app |
| **LLM options** | API key (own, or the capped platform key — the owner's Groq free-plan key) · engine only · precomputed demo diagnoses | Local model · API key · engine only | Local model (Ollama / LM Studio / llama.cpp already installed) · API key · engine only |
| **Who can use it** | Anyone who signs up (one organisation per signup) | Accounts created by the organisation's admin or by the first-run setup | Single local account by default; more users can be added |
| **Data** | Synthetic demo data and whatever the user uploads; purged after 30 days of inactivity; nightly encrypted backup to a private Hugging Face dataset | The organisation's own data, stays on its infrastructure | The organisation's own data, stays on the machine |
| **Upgrades** | Operator (release workflow) promotes a GHCR image digest to Render; migrations run at boot after a pre-migration backup | Pull the new image, run migrations | Download the new bundle, run the start script |
| **Cost to the user and the operator** | **$0** — free tiers only (Render free, Neon free, Groq free plan, Hugging Face free, GitHub Actions/GHCR on a public repo); no payment method is attached to any of them | Free software; API usage billed by the provider to the user | Same |

## 3. Hosted demo edition

**Purpose.** An organisation — a CA firm, a finance team, a founder — opens a URL, sees a working demo organisation, and can then create its own organisation and run its own files. This is also the project's public-facing artefact.

**Architecture.**
- One Docker image containing the FastAPI application, the built single-page frontend served by the same process, and the deterministic engine. Static assets and API share an origin; no separate frontend host.
- **Free tiers only (ADR-0004, revised).** The live demo runs on a Render **free** web service (one container, no persistent disk) with a **Neon free Postgres** database. All durable state — organisations, invoices, matches, exceptions, snapshots (as compressed bytes), exports (generated on demand), job rows, quota counters, guest sessions and the audit log — lives in Postgres. The container's disk holds only temp files for the duration of a request or job. The free Render Postgres is not used because it expires 30 days after creation.
- **Sleep and wake.** Render stops the instance after 15 minutes without inbound traffic and starts it on the next request in about a minute (browsers see Render's loading page; the SPA shows "waking the demo" until `/api/v1/ready` answers). Every start runs the boot sequence (migrate after a backup if revisions are pending, re-queue stale jobs, run due work). Traffic from a browser polling a running job keeps the instance awake while the run lasts; if the browser closes and the instance sleeps, the job is re-queued at the next boot.
- **One process, one writer.** API and in-process worker share the process; the daily AI quota counters are taken under `pg_advisory_xact_lock`. There is no keep-warm ping: keeping the instance up 24/7 would use ~744 of the 750 monthly instance-hours and keep Neon compute awake far beyond its 100 CU-hours.
- The platform's TLS terminates HTTPS in front of the container on the `onrender.com` hostname (no custom domain in the free-only edition; no payment method on any account). Security headers, HSTS, a strict Content-Security-Policy, and per-IP and per-account rate limits on signup, sign-in and upload are set at the app boundary.
- **Sizing on 512 MB / 0.1 CPU.** Runtime dependencies exclude pandas/numpy/torch; XLSX is read in streaming (read-only) mode as the upload streams to a temp file; hosted uploads are capped at 5 MB and 5,000 invoice lines. Anything larger gets `upload_too_large` with the self-host guidance.
- No outbound calls except to the LLM provider whose key the organisation configured (and, if enabled, the platform-funded provider).

**Demo organisation.**
- A clearly labelled **Demo organisation** filled with realistic but synthetic data (invented GSTINs with valid check digits, invented suppliers, a purchase register and a GSTR-2B file built to exercise every mismatch category in doc 01 §5, two months of history so cross-month carry-forward is visible). Every screen showing demo data carries a "Demo data — synthetic" badge.
- Read-mostly: a visitor can run reconciliation, see diagnoses, decisions, approvals and exports, and reset the demo organisation to its seeded state with one click. Nothing in the demo organisation is used to evaluate a real tax position.
- Creating a real organisation from the signup flow starts empty, with an "upload your files" guide and the same demo import offered as an optional example.

**Tenancy and limits.** One organisation per signup; an organisation may invite members (§6). Hosted limits are in §9. Organisations untouched for 30 days are purged (database rows, including stored snapshot bytes) after one warning email — the hosted demo holds no client data long-term.

**AI on the hosted demo.** The server cannot see a visitor's local runtime. The choices are: the visitor's own API key (stored encrypted per organisation, §8), the capped platform provider (the owner's Groq key on Groq's free plan, `PLATFORM_LLM_KEY`, metered in requests and tokens per doc 03 §8.1), or engine only. The demo organisation's exceptions additionally carry **precomputed diagnoses** produced by a real model run at seed time and stored with their `agent_runs` rows, so a visitor always sees what a diagnosis looks like even after the daily quota is spent. Engine only is a complete, useful demo — matching, decisions, deadline maths, approvals and exports all work.

**Deployment shape for the portfolio demo.** A public HTTPS URL on Render's free web service (image pulled from public GHCR by digest), backed by Neon free Postgres, deployed by the release workflow through Render's deploy hook. The Render service, Neon project, Groq key, Hugging Face backup repo and deploy hook are one-time account settings held as secrets in Render/GitHub/Vault, never in code.

**3.1 Free-tier budget (hosted demo).** Limits as published on 2026-12-27; they are re-checked at signup and at each release (doc 05 §16.1) because free tiers change.

| Resource | Free allowance | How the design stays inside it | What happens at the limit |
|---|---|---|---|
| Render free web service | 750 instance-hours per workspace per month; sleep after 15 min idle, ~1 min wake; 512 MB RAM, 0.1 CPU; ephemeral disk, no persistent disk on free | One process, slim image, no keep-warm; the demo sleeps when nobody visits; hosted uploads ≤ 5 MB and ≤ 5,000 lines | All free web services in the workspace are suspended until the 1st of the next month. No charge is possible (no payment method). Releases and eval numbers remain on GitHub |
| Render Hobby bandwidth | 5 GB per month included (pricing page) | SPA gzipped ≤ 350 KB, hashed assets cached `immutable`, system fonts, no large images; gzip/brotli middleware | Service suspended until the 1st; no charge possible |
| Neon free Postgres | 100 CU-hours per project per month; 1 GB storage; 5 GB public network transfer; scale-to-zero after 5 min; max 2 CU, 8 GB RAM; 6-hour restore window; 1 manual snapshot | Compute runs at the 0.25 CU minimum: 100 CU-hours ≈ 400 awake-hours. The database is touched only by traffic, by boot, and by the due-work check no more often than every 30 min while awake (each touch keeps Neon awake ≥ 5 min). Storage: 25 MB of snapshots per organisation, 30-day purge, exports generated on demand, 7 daily backups kept outside Neon | Compute suspended / writes refused until the 1st; `/api/v1/ready` reports `db_unavailable`; the static SPA still loads and explains the state |
| Groq free plan (owner's key) | 10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day (GPT-OSS 120B / 20B) | Doc 03 §8.1: 60 platform calls/day, 180K tokens/day, token bucket 8 req/min, 1 live request per visitor per day (≤ 2 exceptions), 10 per organisation per month, ≤ 1,800 in + ≤ 700 out per call, precomputed demo diagnoses | `quota_exhausted` with the 00:00 UTC reset time; precomputed diagnoses, visitors' own keys and the engine keep working |
| Hugging Face (backups) | 100 GB private storage on a free account | Encrypted `pg_dump`, 7 kept, each well under 100 MB | Backup logged as overdue; Neon's 6-hour restore window remains |
| GitHub Actions + GHCR (public repo) | Free for public repositories | Image built once per tag; Render builds nothing (image-backed service) | Release waits; the running version is unaffected |
| Email (Resend, optional) | Free tier; exact limits recorded at signup | Verification and reset mail only, throttled per account | Signup works without verification when unset (doc 05 §10.4) |

**Budget rule of thumb for Neon wake events.** Every database touch wakes Neon for at least 5 minutes, so 400 awake-hours is at most 4,800 isolated touches per month — comfortable for a portfolio demo (a few dozen visits a day) and the reason the scheduler never polls on a short interval. The operator checks Render and Neon usage weekly (doc 05 §17.2); at 80% of either, the in-app scheduler interval is raised (`SCHEDULER_INTERVAL_MINUTES`) so only real traffic wakes the database.

## 4. Self-host Docker edition

**What the user downloads.** The repository or the release's compose file and `.env.example`. `docker compose up -d` starts the product.

**Services.**

| Service | Default | Purpose |
|---|---|---|
| `app` | always | TaxRecon: API, UI, engine, agent layer on port 8000 (mapped to the host's chosen port) |
| `ollama` | `--profile local-llm` | Local model runtime; the app's local-discovery adapter reaches it at `http://ollama:11434`; model weights live in a named volume so they survive upgrades |
| reverse proxy | optional, documented | For exposing on a server with TLS (Caddy example) |

**Volumes.** `taxrecon-data` (database, snapshots, generated exports, secret file if used) and `ollama-models` (weights). `docker compose down` never removes them; `down -v` is documented as a data-destroying command.

**Configuration (`.env.example`, names only in the repo).** `TAXRECON_PORT`, `TAXRECON_SECRET_KEY` (master key for provider keys and signing), `DATABASE_URL` (optional Postgres), `TAXRECON_EDITION=selfhost`, `OLLAMA_BASE_URL` (defaults to the compose service or `host.docker.internal:11434` to reuse an Ollama already on the host), `PLATFORM_LLM_KEY` (unused on self-host), `TAXRECON_BASE_URL`.

**First-run setup.** Opening the UI for the first time on an empty database asks for the organisation's name and the first Owner account (email + password), then offers the model step from doc 03: it lists locally detected models (the compose Ollama container or an Ollama on the host), offers an API key, or engine-only.

**Air-gapped use.** With the `local-llm` profile and pre-loaded model weights (copy the `ollama-models` volume or pull on a connected machine), the whole product runs with no internet access. The image and compose files are the only artefacts to bring in.

**Behind an organisation's network.** The compose file binds to localhost by default; exposing it on a LAN or VPN is an explicit change and the security page covers TLS via the reverse proxy, sign-in policy and backups.

## 5. Self-host native edition

**What the user downloads.** A versioned zip for Windows and for macOS/Linux from the release page: the application, its Python runtime (bundled, so no system Python is needed), the built frontend, a `start.bat` and a `start.sh`, and two pages of plain instructions.

**How it runs.** The start script creates the data folder (on first run), picks a free local port, starts the app bound to `127.0.0.1` only, and opens the default browser. Closing the console window stops it. Nothing is installed system-wide, no admin rights are needed, and nothing is registered as a service unless the user asks for the documented optional task.

**Local model recognition here.** The app probes loopback: an Ollama already installed on the machine (default port 11434), LM Studio (1234), llama.cpp server (8080) and vLLM (8000), as described in doc 03 §6. If none is found, the setup page links to the Ollama installer and gives the pull command for the smallest supported model.

**Data folder.** Next to the app by default (`./data`): `taxrecon.db`, `snapshots/`, `exports/`, and a generated `secret.key` readable only by the user account. Moving the folder moves the installation.

**Scope note.** The native bundle is the same application code and feature set as the Docker edition; it exists to remove the Docker prerequisite, not to be a reduced product.

## 6. Organisations, users and access control

**Model.** An *organisation* is the tenant boundary: every snapshot, invoice line, match, exception, agent run, action, audit entry, provider configuration and usage record belongs to exactly one organisation. A *user* signs in with an email and password and belongs to one or more organisations through a *membership* that carries a role. Every query in the application layer is filtered by the caller's active organisation; a user who is not a member receives "not found", not "forbidden", for another organisation's ids.

**Roles.**

| Capability | Owner | Admin | Preparer | Approver | Viewer |
|---|---|---|---|---|---|
| View dashboard, exceptions, diagnoses, exports | ✓ | ✓ | ✓ | ✓ | ✓ |
| Upload snapshots, run reconciliation | ✓ | ✓ | ✓ | — | — |
| Edit exception state, request re-diagnosis | ✓ | ✓ | ✓ | — | — |
| Approve or reject a draft action | ✓ | — | — | ✓ | — |
| Export approved actions | ✓ | ✓ | ✓ | ✓ | — |
| Configure AI provider and model | ✓ | ✓ | — | — | — |
| Manage members and roles | ✓ | ✓ | — | — | — |
| View audit log and traces | ✓ | ✓ | — | ✓ | — |
| Delete the organisation / export all data | ✓ | — | — | — | — |

**Separation of duties.** Preparer and Approver are distinct roles so the human-in-the-loop rule in doc 02 §6.6 holds in a team: the person who prepares an action is not by default the person who approves it. An Owner may approve only if explicitly assigned the Approver role as well.

**Authentication.** Email + password with Argon2id hashing, server-side sessions in an HttpOnly, Secure, SameSite cookie, sign-in throttling and lockout backoff, optional TOTP two-factor, session list with revoke. An organisation Owner can require two-factor for all members. Signup on the hosted demo verifies the email address. On self-host, an owner can disable open signup so only invited members join.

**Not in the first cut.** SAML/OIDC single sign-on and SCIM provisioning are designed for (users are a separate table from credentials) but not built until an organisation asks; the hook is an OIDC provider behind the same membership model. SCIM directory sync is out of scope.

## 7. Storage, tenancy and migrations

- **Every tenant-owned table carries `org_id`**, indexed as the leading column of its main query index. The core tables in doc 02 §7 gain it, plus the new tables: `orgs`, `users`, `memberships`, `sessions`, `provider_configs`, `usage_ledger`, `model_checks` (smoke-test results), `invites`.
- **SQLite for self-host.** WAL mode, foreign keys on, busy timeout set; one writer at a time is sufficient for small self-host use. The database file and `snapshots/` are the backup unit.
- **Postgres for hosted, selectable everywhere.** Setting `DATABASE_URL` switches the same SQLAlchemy models to Postgres; the hosted edition always runs on Neon Postgres (ADR-0004), and a self-host deployment may point it at its own Postgres. SQLite-specific code paths (WAL pragmas, `BEGIN IMMEDIATE`) are skipped under Postgres, where the quota counter uses `pg_advisory_xact_lock`; the hosted connection goes through Neon's pooled endpoint with `sslmode=require`, `pool_pre_ping=True` and a small pool (5) sized for one instance.
- **Migrations.** Alembic from the first release; every upgrade runs migrations automatically at start-up inside a transaction, after a pre-migration backup (self-host: copy of the SQLite file; hosted: an on-demand encrypted `pg_dump` uploaded to the backup repo when revisions are pending). A failed migration rolls back and leaves the old version runnable.
- **Snapshot immutability.** Raw uploads are stored verbatim and never edited. Self-host stores them under the data folder; hosted stores the compressed bytes in `snapshots.raw_bytes` (Postgres TOAST) with the same content hash. Deleting an organisation removes its rows (and stored bytes) and records the deletion in the operator audit log.

## 8. Secrets and key management by edition

| Secret | Where it lives | Notes |
|---|---|---|
| `TAXRECON_SECRET_KEY` (master key: provider-key encryption, session signing) | Hosted: Render environment variable (set once from Vault). Docker: `.env` next to the compose file (git-ignored). Native: generated `secret.key` in the data folder on first run | Never in the repository, never logged. Losing it makes stored provider keys unrecoverable (re-enter them) and signs users out; data is unaffected |
| `DATABASE_URL` (hosted) | Render environment variable: Neon pooled connection string (`sslmode=require`) | Neon credentials rotate in the Neon console and Render env; the app never prints it |
| Organisation API keys (LLM providers) | Encrypted in `provider_configs` under the master key; masked in the UI forever after | One key per organisation per provider; never sent to TaxRecon's operator, only to the provider |
| `PLATFORM_LLM_KEY` (hosted only) | Render environment variable, set from Vault; value is the owner's Groq key on the free plan | Used only when an organisation has no key of its own, under the request/token quotas of doc 03 §8.1; never sent to the browser; `PLATFORM_LLM_ENABLED=false` is the kill switch |
| `PLATFORM_LLM_MODEL`, quota envs (`PLATFORM_DAILY_CALLS`, `PLATFORM_DAILY_TOKENS`, `PLATFORM_PER_GUEST_DAILY`, `PLATFORM_PER_ORG_MONTHLY`, `PLATFORM_RPM`) | Render environment variables | Defaults from doc 03 §8.1; changed without a redeploy of code |
| `HF_TOKEN`, `BACKUP_REPO`, `BACKUP_KEY` (hosted backups) | Render environment variables; token scoped to the single private dataset repo, backup key generated once and stored in Vault | Nightly encrypted `pg_dump`; the repo is private and contents are encrypted before upload |
| `RENDER_DEPLOY_HOOK_URL`, `RENDER_API_KEY` (optional) | GitHub Actions secrets (release workflow), not app env | Trigger a deploy by digest and (optionally) read deploy status. The deploy hook URL is treated as a secret because anyone holding it can trigger a deploy |
| User passwords | Argon2id hash in `users` | Never reversible; reset by time-limited emailed token on hosted, by an Owner on self-host |
| Signup/invite/reset tokens | Random, hashed at rest, single use, short expiry | Sent by email on hosted; shown once to the Owner on self-host |

Email delivery on the hosted demo uses one transactional-email provider configured by the operator; on self-host, if no mail settings are configured, invite and reset links are displayed once to the Owner to pass on, so self-host needs no email service at all.

## 9. Limits and quotas

| Limit | Hosted demo | Self-host (both editions) |
|---|---|---|
| Organisations per signup | 1 | Unlimited |
| Members per organisation | 10 | Configured by the Owner, unlimited by default |
| Upload size per file | 5 MB (free-tier RAM/CPU and Neon storage) | Configurable (default 50 MB) |
| Invoice lines per file | 5,000 | No limit |
| Stored snapshots per organisation | 25 MB | No limit (disk-bound) |
| Reconciliation runs per organisation per day | 20 | No limit |
| Single run duration | ≤ 10 minutes; longer runs are resumed by job stage, not repeated | No limit |
| AI diagnoses — platform key | 1 live request per visitor per day (≤ 2 exceptions); 10 per signed-in organisation per month; global 60 calls/day and 180K tokens/day (doc 03 §8.1) | Operator env |
| AI diagnoses — own key | Uncapped within the organisation's configured spend cap (doc 03 §8) | Per-organisation spend cap (default off locally) |
| Inactive organisation retention | 30 days, then purged | Never purged automatically |
| Requests | Per-IP and per-account rate limits; upload endpoint tighter; guest demo endpoints throttled per IP | Configurable |
| Free-tier service caps | Render 750 instance-hours and 5 GB bandwidth per month; Neon 100 CU-hours and 1 GB; Groq 100 requests and 200K tokens per day | Not configurable — the app degrades as described in doc 02 §8 and §3.1 above |

Every limit is configuration, with the hosted values as defaults in the hosted deployment's environment.

## 10. Backup, export, restore and upgrade

- **Backup.** Self-host: stop or pause writes, copy the database file (or `pg_dump` for Postgres) and the `snapshots/` folder, or use the built-in "Download backup" on the Owner's settings page, which produces one zip containing the database, snapshots and a manifest with the schema version. Hosted (ADR-0014): Neon Postgres is the single copy of state, so two layers protect it — Neon's built-in point-in-time restore (6 hours on the free plan; one manual snapshot) and a nightly encrypted `pg_dump` (AES-256-GCM under `BACKUP_KEY`, gzip) uploaded by the boot job to a private Hugging Face dataset (`BACKUP_REPO`) when the last backup is older than 24 hours; the 7 most recent are kept, older ones are deleted. The same backup runs on demand before any pending migration at boot. The document explains what is not included: provider keys stay encrypted under the master key and are only restorable with the same key.
- **Export.** Any organisation can export its own data as the same zip from Settings (Owner/Admin). Every derived result can also be exported as Excel/CSV as the product already provides.
- **Restore.** Self-host: put the zip back through the Owner's "Restore" (new install only) or replace the files. Hosted: download the latest backup from the private dataset, decrypt with `scripts/restore_backup.py` (an operator command run from the operator's machine), and either restore into a fresh Neon project or use Neon's branch/restore for a 6-hour rollback; then point `DATABASE_URL` at the restored database and redeploy. A restore drill is part of go-live (doc 05 §16.5) and of the monthly ops checklist.
- **Upgrade.** Hosted: the release workflow promotes the new image digest, the new instance boots, backs up if a migration is pending, migrates, re-queues stale jobs; rollback is redeploying the previous digest (migrations are written forward-compatible one release). Docker: `docker compose pull && docker compose up -d`. Native: download the new bundle into the same parent folder, existing `data` is reused. Rollback: previous image/bundle plus the pre-migration copy.
- **Versioning.** Semantic versions; every release lists schema version, gold-set version, registry version and eval scores (doc 03 §10).

## 11. Network and security posture

- **Inbound.** Hosted: HTTPS only, one origin serving UI and API. Self-host: bound to loopback by default; LAN exposure is the operator's explicit choice and documented with TLS via a reverse proxy.
- **Outbound.** Self-host: only to the LLM provider the organisation configured (and OpenAI-compatible base URL if given), plus the email provider if configured. Hosted: additionally Groq (platform key), the private Hugging Face dataset (nightly backup, and nothing else) and, if configured, the email provider. Local-model discovery probes only loopback and the Docker host gateway (doc 03 §6). No telemetry, no phone-home, no usage reporting to the TaxRecon operator in any edition.
- **Hosted data location.** The Render service and the Neon project are created in the region nearest the audience (Singapore at go-live) as a one-time account choice; the backup dataset is a private Hugging Face repository owned by the operator.
- **Uploads.** Parsed with strict size limits and type allowlists (JSON, CSV, XLSX); XLSX read with a non-macro parser; no uploaded file is executed or rendered as HTML. Content-Disposition on every export download.
- **Tenant isolation.** Every repository method takes the organisation id from the session, never from the request body; cross-tenant access returns not found; covered by tests that create two organisations and attempt every endpoint across the boundary.
- **Audit.** Append-only audit log per organisation (who, what, before/after, when), including sign-ins, role changes, provider changes, uploads, approvals and exports. No delete path. Hosted operator access is limited to the deployment's own logs and does not include organisation data outside the database.
- **Compliance posture.** Self-host: the organisation is the data fiduciary and TaxRecon processes only on its own infrastructure. Hosted demo: synthetic demo data is the default; login records and any uploaded files are kept only while the organisation is active and purged after 30 days of inactivity. No model training on customer data by TaxRecon.
- **Dependencies.** Locked dependency files; container image built from a pinned base; a dependency and secret scan in CI; releases built from tagged commits only.

## 12. Download, versioning and release

- The source repository is public under Apache-2.0; every release publishes the container image and the native zip bundles with a checksums file.
- The hosted demo runs the same image tag as the latest release, so what is demonstrated is what can be downloaded.
- The release notes carry the eval numbers from doc 03 §10 and the schema/registry versions.
- A download page (in the README and linked from the app footer of the hosted demo) explains the three editions in a short table and links to the release assets and the install instructions. No account is needed to download.

## 13. Delivery phases (productisation)

These follow the agent-layer phases in doc 02 §10. The productisation work is Phase 6 there:

| Step | Ships | Proves |
|---|---|---|
| 5a. Accounts and tenancy | `orgs`, `users`, `memberships`, `sessions`; sign-in, roles, invitations; `org_id` on every table; cross-tenant tests | Any organisation can have its own isolated workspace |
| 5b. Admin and demo | Provider/model settings UI bound to doc 03, admin console (members, limits, audit, traces), seeded synthetic demo organisation with reset | The demo is complete and self-explanatory without a key |
| 5c. Packaging | Multi-stage Dockerfile, compose file with `local-llm` profile, native bundle build (Windows, macOS, Linux), start scripts, `.env.example` | The product runs in all three editions from one codebase |
| 5d. Docs and release | Install guides per edition, security page, backup/restore, model compatibility page from the registry, download section in README, release workflow | A stranger can go from download to first reconciliation unaided |
| 5e. Hosted deployment | Create the Render free web service (image-backed), the Neon free project and the private backup dataset; set the secrets; promote the image digest with the deploy hook; run the smoke script against the live URL including a cold start after 15+ minutes of sleep (signup, demo run, upload, re-diagnosis, export, backup present) | The public demo works end to end on free tiers, within the budgets of §3.1 |

Each step leaves a working product: 5a–5b work in the development setup, 5c adds packaging, 5d–5e add distribution.

## 14. Assumptions, out of scope and open questions

**Assumptions made now (changeable):**
- Licence: Apache-2.0.
- Hosted demo runs on Render's free web service (no disk, sleeps when idle) with Neon free Postgres as the only durable store; every provider it depends on is on a free plan with no payment method attached (ADR-0004, revised).
- The native bundle is built for Windows, macOS and Linux with the same Python runtime version; the first release targets Windows and Linux on x64.
- Email on hosted uses one free-tier transactional-email provider configured by the operator; if unset, signup runs without verification as in doc 05 §10.4.
- Hosted demo platform-funded diagnosis is **on** for the live deployment, funded by the owner's Groq key on Groq's free plan held as a server-side secret, with request and token quotas instead of dollar caps (ADR-0005, revised; doc 03 §8.1; doc 05 §10.4 and §11.4).

**Out of scope for the first cut:** GST portal filing or GSP integration, SAML/OIDC SSO, SCIM, paid plans and billing, mobile apps, certified SOC 2 / ISO 27001 (posture documented, not certified), real-time collaboration features, multi-region hosted deployment.

**Open questions and proposed defaults:**
- **Hosting account and domain** for the live demo — **resolved (ADR-0004, revised):** Render free web service + Neon free Postgres, served on the `onrender.com` hostname (HTTPS included; a custom domain is out of scope for the free-only edition — no demo value against DNS and certificate work).
- **Platform-funded key on the hosted demo** — **resolved (ADR-0005, revised):** on, using the owner's Groq key on Groq's free plan as a server-side secret, with request and token quotas (60 calls/day and 180K tokens/day globally, 1 live request per visitor per day up to 2 exceptions, 10 per organisation per month), precomputed demo diagnoses, and an instant kill switch. Visitors' own keys and engine-only remain available.
- **Whether the download includes source only or also bundles** — default: both (public repo + release assets).
- **Postgres from day one for hosted** — **resolved (ADR-0014):** yes, Neon free Postgres holds all durable state because the free host has no persistent disk.
- **Render free-tier details not yet verified on a live account** — the deploy-hook `imgURL` digest deploy, the exact included bandwidth (5 GB read from the pricing page) and the cold-start behaviour of an image-backed Python service. The P0 hosting spike (doc 05 §20) settles all three before any go-live work; fallbacks are recorded there and in doc 05 §23.
- **Lost master key on self-host** — default: providers' API keys re-entered, data unaffected; documented on the security page.
- **Data retention on hosted beyond 30 days of inactivity** — default: purge everything for that organisation; an explicit export is available before the purge warning email's date.
