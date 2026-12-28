# TaxRecon — Problem, Landscape and Differentiation

**Status:** living document · **Last updated:** 2026-12-27
**Companion docs:** [`02-architecture.md`](./02-architecture.md) (core architecture) · [`03-llm-providers-and-model-compatibility.md`](./03-llm-providers-and-model-compatibility.md) (local model and API-key access) · [`04-deployment-and-editions.md`](./04-deployment-and-editions.md) (hosted demo and downloadable editions)

This document records everything established in research: what the problem actually is, its legal root cause, what it costs when it goes wrong, the stages it breaks into and which stage carries the most weight, who competes in this space, and what TaxRecon does that none of them do.

---

## 1. The problem in one paragraph

GST lets a business subtract the tax it paid on purchases (input tax credit, ITC) from the tax it collects on sales. The catch: **Section 16(2)(aa)** of the CGST Act and **Rule 36(4)** allow credit only for invoices the *supplier* has reported in *their* GSTR-1 and that have therefore landed in *your* GSTR-2B. Your books are built independently of GSTR-2B, so the two rarely agree invoice-for-invoice. The problem is therefore **not "calculate tax" — it is reconciliation under a legal constraint**, where every invoice lives in three places: your purchase register, your GSTR-2B, and since October 2024 the IMS dashboard on the GST portal (where you mark invoices accept / reject / pending and doing nothing is deemed accepted). TaxRecon's job is to make those three agree, explain every difference, and decide what is safe to claim before filing.

## 2. Root cause: why the mismatch exists by design

- Credit is conditional on the **supplier's** compliance, not just the buyer's own records (Section 16(2)(aa), Rule 36(4); [CBIC Rule 36](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/rules/cgst_rules/active/chapter5/rule36_v1.00.html), [Circular 13/2023](https://upload.indiacode.nic.in/showfile?actid=AC_MH_166_858_00003_00003_1614164018678&filename=13t_of_2023.pdf&type=circular)).
- The purchase register and GSTR-2B are produced by **two independent data-entry processes** (buyer's accountant vs supplier's accountant), so differences are the norm, not the exception.
- GSTR-2B is a **moving snapshot**: a month's GSTR-2B holds what monthly filers reported from the 12th to the 11th (quarterly filers 14th to 13th), so a late-filing supplier's invoice simply is not there yet — it will appear next month.
- Since 1 Oct 2024 the **IMS dashboard** adds a third state machine (accept / reject / pending, no action = deemed accepted) that must be driven deliberately or it acts on its own.

## 3. What it costs when it goes wrong

- **Claiming credit that isn't in GSTR-2B** triggers a **DRC-01C intimation** under Rule 88D — reply within 7 days, and an unanswered one **blocks your next GSTR-1** ([TaxGuru notice guide](https://taxguru.in/goods-and-service-tax/gst-notice-itc-mismatch-gstr-2b-gstr-3b-reply.html), [GSTN DRC-01C FAQ](https://tutorial.gst.gov.in/downloads/news/return_compliance_itc_mismatch_intimation_in_form_gst_drc_01c.pdf)).
- **Wrongly availed and utilised ITC** attracts **18% annual interest** under Section 50(3), and can escalate to ASMT-10 scrutiny (reply in ASMT-11, normally 30 days) and a show-cause notice ([Telangana GST handbook](https://tgct.gov.in/tgportal/GST/GstHandbook/GST_Late_Fee_and_Penalties_%28Dec%2025%29.pdf), [TaxGuru](https://taxguru.in/goods-and-service-tax/gst-notice-itc-mismatch-gstr-2b-gstr-3b-reply.html)).
- **Credit that is in 2B but not claimed** by Section 16(4) — the 30th of November following the financial year, or the annual return date if earlier — **is lost permanently**; pending IMS records sit on the dashboard only until that date.
- Scale of the pain: ClearTax's State of Tax Assurance Report 2026 found **80% of enterprises studied received at least one FY 2025 notice** caused by a mismatch between their *own* GSTR-1 and GSTR-3B; 8 of 10 notices were system-triggered and about **35% were preventable ITC mismatches** ([The Hindu](https://www.thehindu.com/business/internal-mismatches-are-the-major-reason-behind-gst-notices-clear-tax/article70956492.ece)).

## 4. Who feels it

SMBs billing hundreds to thousands of invoices a month, and the CAs who serve them.

- Only **28.7% of MSMEs** in a Telangana study reconcile GST records **monthly**; 43% do so occasionally, rarely or never, and external accountants handle GST for **53.7%** of them ([MSE Working Paper 229](https://www.mse.ac.in/wp-content/uploads/2022/10/Working-Paper-229.pdf)).
- Compliance cost is **regressive**: the smallest firms spend about **1.45% of annual turnover** on GST compliance versus **0.02%** for the largest, with about **384 internal hours a year** on average (same paper).
- The standard manual method today: Tally export + downloaded GSTR-2B + Excel, matched supplier by supplier on GSTIN, invoice number, date and tax amount ([CA-practice field study](https://doi.org/10.55041/ijcope.v2i11.095), [CAclubindia 5 checks](https://www.caclubindia.com/articles/gstr-2b-reconciliation-in-excel-5-checks-to-find-missing-purchase-bills-56999.asp)).

## 5. Why mismatches happen — the taxonomy to design against

| # | Cause | Example | What catches it |
|---|---|---|---|
| 1 | Invoice number written differently | `INV/0101/26-27` vs `INV-0101-26-27` | Normalising punctuation |
| 2 | Invoice number shortened | `INV/0027/26-27` vs `INV-27` | Only supplier + amount |
| 3 | Supplier GSTIN typo / another registration | Same PAN, different GSTIN; IGST vs CGST+SGST | GSTIN check digit; PAN grouping |
| 4 | Timing / late filing | Invoice missing from this month's 2B | Cross-month carry-forward tracker |
| 5 | Value differences | Amount, rate or discount differs; ₹1 rounding | Tax-head-level comparison, tolerance rules |
| 6 | One-sided credit notes | Supplier issued one, buyer didn't record it | Credit-note pairing as negatives |
| 7 | Duplicates | Same invoice entered twice on either side | Duplicate detection on key + amount |
| 8 | Reverse charge (RCM) | Buyer pays tax directly; not an ITC-from-supplier item | RCM flag and removal from supplier match |
| 9 | Blocked credits | Section 17(5) ineligible categories | Eligibility rules |
| 10 | Amendments | Supplier amends → second record appears | Amendment pairing |

## 6. Regime facts that shape the build

- From 22 Sep 2025 GST has a **5% merit, 18% standard, 40% demerit** rate structure ([56th GST Council press release](https://gstcouncil.gov.in/sites/default/files/2025-09/press_release_press_information_bureau.pdf)).
- **E-invoicing (IRN)** is mandatory for registered persons above ₹5 crore turnover ([Grant Thornton GST compliance booklet, Apr 2026](https://www.grantthornton.in/globalassets/1.-member-firms/india/assets/pdfs/gst-compliance/gst-compliance-booklet-april-2026.pdf)).
- **IMS** is live since 1 October 2024; bulk actions on the portal cap at 500 invoices with no offline bulk tool.

## 7. The stages of the problem

| # | Stage | What it does | Where it's hard |
|---|---|---|---|
| 1 | **Ingest** | Purchase register (Tally/Zoho/Busy export or bill PDFs), GSTR-2B JSON/Excel, IMS status, sales register, GSTR-1/3B, e-invoice data | Messy formats, title/total rows, multi-GSTIN, month boundaries |
| 2 | **Normalise & validate** | GSTIN check digit + PAN extraction, invoice-number keys, credit notes as negative, remove RCM entries, pair amendments | Doing this without losing the original evidence |
| 3 | **Match** | Exact match, then fuzzy (formatting variants, shortened numbers via supplier + amount, date window, ₹1 rounding, tax-head comparison), carry unmatched items into next month's 2B | Telling a true mismatch from a false break and from a late-filer timing difference |
| 4 | **Diagnose** | Label each exception with its root cause: supplier not filed, wrong GSTIN, wrong value or rate, next month, credit note, duplicate, ineligible, place-of-supply error, 16(4) expired | Needs state across months and judgment — this is where manual CA time goes |
| 5 | **Decide & escalate** | Claim now / defer and chase supplier / reject or reverse in IMS / action needed now; deadline maths; interest exposure; what a human must review | Irreversible, money-moving, deadline-bound |
| 6 | **Act & communicate** | Supplier follow-up letters, IMS accept/reject/pending list, GSTR-3B Table 4 claim summary, notice-response reconciliation pack | Low risk, high visible value |
| 7 | **Review & audit trail** | Who approved what, snapshot of the 2B/IMS state used, auto-closing items when the supplier files next month | Non-negotiable for CA trust |

## 8. Which stage holds the most weight

**Stages 3 and 4 (match and diagnose) are the highest-weight and most critical.** They are the largest manual effort, the most error-prone, and everything downstream inherits their output: a false match puts an unverified credit into GSTR-3B (DRC-01C, 18% interest); a missed match gives away ITC or re-chases the same invoice for months. Existing software already does deterministic matching into exact / suggested / mismatch / missing buckets ([GSTExtract](https://gstextract.com/blog/gstr-2b-reconciliation-excel), [RefinePoint](https://refinepoint.com/blog/gst-reconciliation-software-for-ca-firms)) — but the **diagnosis** ("why is this open, whose fault is it, what happens next") is where an accountant's judgment still lives, and where an agent adds the most beyond Excel.

**Stage 5 (decide) carries the highest consequence per error** — irreversible and deadline-bound — but its rules are bounded and can be encoded and unit-tested deterministically, with a human approving every filing action. It cannot be correct if matching is wrong, so it is the safety layer, not the bottleneck.

Ingest and extraction matter most for freelancers feeding PDFs and WhatsApp bills; for SMBs with Tally or Zoho exports it is plumbing. Act and communicate is where the agent becomes visibly useful once diagnosis is right.

**Implication for TaxRecon v1:** inward ITC reconciliation (purchase register vs GSTR-2B vs IMS) as the core, with a cross-month exception tracker, supplier follow-up drafts, an IMS action list and a Table 4 summary — and the sales-side GSTR-1 vs GSTR-3B check as the second module, since it is the most common notice trigger and needs only the business's own data.

## 9. Competitor landscape (as of December 2026)

Most vendors quote their own accuracy numbers (e.g. "98%+ auto-match"); several comparison articles in this category are published by vendors in it, so weigh those claims accordingly.

### 9.1 Government baseline (the real competitor)

The GST portal itself does free GSTR-2B and GSTR-2A downloads and the IMS inbox (accept / reject / pending; no action = deemed accepted). It caps bulk IMS actions at 500 invoices and has no offline bulk tool ([TallyPrime IMS guide](https://tallysolutions.com/gst/gst-invoice-reconciliation-tallyprime-ims/)). Every commercial tool below exists because this baseline is manual.

### 9.2 Incumbent GST suites (GSP-connected, pull 2B from GSTN)

| Platform | Recon capability | Pricing |
|---|---|---|
| **ClearTax (Clear)** | AI reconciles 2B against the purchase register with configurable rules, IMS Pro (IMS vs PR recon), a Recon AI Agent, AI tagging for RCM / blocked credit / ineligible ITC, AI notice root-cause agents; claims 10,000 invoices/min and 99% match ([Clear indirect tax](https://www.cleartax.com/in/indirect-tax-compliance), [cleartax.in/gst](https://cleartax.in/gst)) | Sales quote |
| **TallyPrime** | IMS inside Tally: supplier-uploaded invoices visible before 2B, auto-matches with purchase entries, bulk accept/reject/pending, deemed acceptance ([Tally](https://tallysolutions.com/gst/gst-invoice-reconciliation-tallyprime-ims/)) | Silver ₹750/mo, Gold ₹2,250/mo (rental) |
| **Zoho Books** | Fetches GSTR-2B from GSTN inside Books and matches against purchase bills | Free up to ₹25L revenue; paid from ₹749/mo |
| **GSTHero** | 2A/2B recon, Tally/SAP connectors, 100+ validation checks, supplier-default list with one-click emails | Quote |
| **Masters India, IRIS, Cygnet** | GSP-connected enterprise recon; Cygnet advertises AI-ML-driven 2B recon plus 6-way GL recon ([Cygnet](https://www.cygnet.one/products/cygnet-tax/gst-compliance/)) | Quote |
| **Avalara India, Taxilla, Innoval OptiGST (SAP add-on)** | Enterprise / ERP add-ons; Taxilla sells continuous 2B + IMS matching with "AI fuzzy logic" and a "98%+ auto-match" claim | Quote |
| **Winman, CompuTax, KDK Spectrum, GSTZen, Vyapar TaxOne** | CA-office tools | Roughly ₹6,000–27,000/yr; TaxOne ₹7,000/yr |

The key structural divide is **data access**: GSP-licensed products fetch 2B/2A for many GSTINs straight from GSTN; everyone else relies on the user uploading downloaded files ([Xegality guide](https://www.xegality.com/guides/best-gst-reconciliation-software-india/), [DotZero comparison](https://dotzero.site/blog/best-gstr-2b-reconciliation-tools-india)).

### 9.3 Low-cost CA-practice tools (2026 wave, upload-based)

- **GST Copilot** (S. Enterprise): 2B/2A vs any purchase-register CSV in under 30 seconds into exact / tolerant / missing buckets with ITC at risk, a Gemini AI copilot chat, and 1-click Hinglish WhatsApp vendor follow-ups. Free tier; ₹499 / ₹1,499 / ₹3,999 per month ([gstcopilot.in](https://gstcopilot.in/gst-reconciliation-software/), [Capterra pricing](https://www.capterra.com/p/10042968/TaxCopilot/pricing/)). Shows 0 reviews on Capterra; the "840+ CAs, 4.9★" figure is the vendor's own badge.
- **Xegality**: 2B vs PR on uploaded files, a notice-risk radar (DRC-01B, DRC-01C, ASMT-10), supplier A–D scorecards, human-approved supplier chasing. States plainly that matching is tested rules, not AI. Free plan; CA Solo ₹2,499/mo ([xegality.com](https://www.xegality.com/guides/best-gst-reconciliation-software-india/)).
- **Filtax.com** (Fullestop AI Lab, launched Sept 2026): autonomous reconciliation agents comparing vendor invoices to GSTR-2B line by line, ITC risk rules R1–R10, fuzzy matching, vendor risk scoring, carry-forward tracking, human-in-the-loop. Starter ₹999/mo, Professional ₹2,499/mo early-bird ([launch release](https://www.einpresswire.com/article/941738805/fullestop-s-ai-lab-launches-filtax-com-autonomous-agentic-ai-platform-for-indian-ca-practices-gst-compliance), [pricing](https://filtax.com/pricing/), [terms with plan table](https://filtax.com/terms/)).
- **AI Accountant** — quote-on-demo tool that scales with volume ([AI Accountant 2B tool guide](https://www.aiaccountant.com/blog/gstr-2b-reconciliation-tools-guide)).
- **DotZero** writes about a "custom reconciliation agent" as an emerging quoted-per-project option ([DotZero](https://dotzero.site/blog/best-gstr-2b-reconciliation-tools-india)).

### 9.4 AI-native / agentic entrants

- **InLedge** (TallyPrime-focused): eight agents plus an orchestrator ("InLedge AI"), including a GST Reconciliation Agent (2B vs PR, ITC at risk per vendor, fuzzy invoice numbers, learns which vendors file late), a GST Input Agent that judges Section 17(5) eligibility from the Act, and GSTR-1 built and filed with OTP. Every write waits for approval ([inledge.com](https://inledge.com/), [product page](https://inledge.com/product/gst-compliance)).
- **Greyquill GST Co-Pilot**: four agents (ingestion, vision-model extraction from PDFs with confidence scores, reconciliation with period-shift tolerance, exception resolution) plus an orchestrator with a configurable human-review threshold ([greyquill.io](https://www.greyquill.io/products/gst-copilot/)).
- **CORAA**: GST reconciliation agent that groups unmatched lines by supplier, suggests the likely cause and drafts follow-ups. Explicitly does not file returns or decide whether to claim credit; Pro ₹7,999/mo ([CORAA product](https://coraa.ai/products/ai-agents/reconciliation/gst-reconciliation), [CORAA FAQ](https://coraa.ai/faq)).
- **Apragya**: a reconciliation assistant that explains mismatch patterns, orders suppliers by tax at stake, and drafts supplier messages for human approval ([Apragya GST reconciliation](https://apragya.ai/ai-agents/automate-gst-reconciliation-with-ai)).
- **Clear's Recon AI Agent**: matching plus notice-linked AI ([cleartax.com/recon-ai](https://www.cleartax.com/recon-ai)).

**Pattern across all of them:** deterministic matching in code, LLM judgement on top only for cause, message drafting and eligibility, and a human approval gate before any write. **None of them publishes an eval set or accuracy numbers.**

### 9.5 Open source / GitHub (read from the GitHub API on 2026-12-27)

Volume is large, traction is thin:

- **resilient-tech/india-compliance** — 314★, 326 forks, last pushed 2026-12-24. ERPNext GST app with e-invoice, e-waybill, returns and purchase reconciliation. The only mature open-source option.
- **aerele/reconciler** — 18★. Frappe app: GSTR-2B JSON vs purchase register, B2B only.
- **vkWeb/gstr-reconciliation** — 4★, 2022 web app.
- **2026 AI-agent experiments** (0–6★ each): `quantavil/gstr-wala` (6★, "deterministic AI agent skill + Python engine"), `AmolDerickSoans/gst-filing-india` (Claude skill driving the GST portal), `iamafsheenn/itcguard` (5★, IMS 4-way recon with human-approval gates, hackathon), `manoj-pandi/gstmatch` (2★, bill photos/PDFs), `mlexpnew/invoiceiq` (2★, FastAPI + Streamlit PDF invoice checks), `abhinaba75/gst-recon-agent` (Bedrock/Strands), `shubhsaxena2020/gst-itc-reconciliation` (risk-aware ITC recon with a false-clearance bound).
- **MCP / skills layer**: `rehan1020/MCP-India-Stack` (135★, GSTIN/PAN/HSN validation), `ComplyEaze/bridge` (39★, TallyPrime MCP server), `openaccountants/openaccountants` (577★, 2,000+ cited tax skills), `vishnu27597/gstr1-mcp-server`, `bhavykhatri/gst-india-mcp`.
- Search totals from the same API: "gst reconciliation" ≈ 628 repos, "gstr-2b" ≈ 217 — many homework-level copies, **no open-source product with agents, evals and an audit trail**.

## 10. The gaps in the market

1. **Matching and ITC-at-risk reporting are commodities.** There is a free tier at ₹0, paid tools from ₹499/month, and 600-odd GitHub repos. A project that stops at a matcher competes with all of it.
2. **The defensible layer is explainable diagnosis with evidence** → a decision with deadline maths → an audit trail. The 2026 entrants validate this (they all sell "cause + draft follow-up + human approves"), but none proves quality with a published benchmark.
3. **Nothing in the market — commercial or open source — shows a public evaluation set**: mismatch-causing invoice pairs with expected diagnoses, measured precision/recall, latency and cost per run. That is the clearest open gap for TaxRecon to own.
4. **Data access differs**: GSP-connected incumbents have the 2B-fetch moat, while an upload-based agent (2B JSON, purchase register, Tally export) avoids GSP licensing and matches what Filtax, GST Copilot and Xegality already ship.

## 11. What TaxRecon does extra

1. **A published, reproducible eval set.** A frozen gold set of hand-labelled invoice pairs (formatting variants, shortened numbers, late filings, credit notes, duplicates, RCM, blocked credits) with expected match and diagnosis labels — scoring match precision/recall and diagnosis accuracy per release, with key-normalised exact-match Excel as the baseline. Nobody in the market does this.
2. **Diagnosis with citations, not vibes.** Every mismatch gets a root-cause label with the evidence trail that produced it (the exact 2B row, the exact register row, the GSTIN check-digit result, the 2B period window that explains a timing difference). The agent's judgement is always shown next to the arithmetic it rests on.
3. **Cross-month exception state.** A persistent tracker that carries unmatched invoices into future 2B periods, closes them automatically when the supplier files, and ages them into "supplier not filed → chase / reject / reverse" with deadline maths (16(4) dates, DRC-01C windows) attached.
4. **Decision support with consequence maths.** For every open exception: claim now / defer / chase / reject-or-reverse, the interest exposure under Section 50(3) at 18%, and what must be human-approved before filing — as a deterministic, unit-tested rules layer, never LLM arithmetic.
5. **Audit trail as a first-class artifact.** Every action records who approved it, the snapshot of 2B/IMS state it was based on, and the agent reasoning trace — the pack a CA needs in an ASMT-10 or DRC-01C response.
6. **Human-in-the-loop by design, not disclaimer.** All outward actions (supplier emails, IMS mark lists, GSTR-3B Table 4 summaries) are drafts awaiting approval. The agent never files.

**Positioning line:** *TaxRecon is the GST reconciliation agent that shows its work — every match is arithmetic you can audit, every diagnosis is evidence you can check, and quality is a published number, not a marketing claim.*

## 12. Scope note and assumptions

- Scope is Indian GST **inward** reconciliation (GSTR-2B / IMS / purchase register) first; sales-side GSTR-1 vs GSTR-3B second.
- Prices are as listed on vendor pages in December 2026 and should be re-checked before quoting them.
- Vendor accuracy claims ("98%+", "99% match", "10,000 invoices/min") are the vendors' own, unverified.
- Sources: the rules, figures and quotes above come from the retrieved pages linked inline. These are search-result excerpts and page summaries, not a re-verification against the original gazette notifications beyond those pages. The stage criticality ranking is analytical judgement from these sources, not a figure stated by any one of them.
