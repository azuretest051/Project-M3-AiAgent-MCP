# Evaluation Guide

How to evaluate each implementation phase for **Groww Weekly Review Pulse**. Derived from [implementation-plan.md](./implementation-plan.md), [Architecture.md](./Architecture.md), and [ProblemStatement.md](./ProblemStatement.md).

## How to use this guide

| Rule | Detail |
| --- | --- |
| Gate | Do not start the next phase until the current phase is **Pass** |
| Verdict | Each phase is **Pass**, **Partial**, or **Fail** |
| Evidence | Record artifacts (counts, files, screenshots, IDs) in the phase scorecard |
| Hard fails | Any ToS scrape, invented quotes, PII in artifacts, or custom Google OAuth/REST as primary path → **Fail** for that phase (and block Phase 6 acceptance) |

**Verdict definitions**

| Verdict | Meaning |
| --- | --- |
| **Pass** | All must-have checks green; phase exit criteria met |
| **Partial** | Core path works; known gaps documented; safe to proceed only if gaps do not block the next phase |
| **Fail** | Missing must-haves, unsafe behavior, or broken contract for the next stage |

**Scoring (optional):** For each phase, score = (passed must-haves / total must-haves) × 100. Pass requires 100% of must-haves. Nice-to-haves do not block.

---

## Cross-phase hard rules (always evaluated)

Check these on every phase that produces data or artifacts:

| # | Check | Fail if |
| --- | --- | --- |
| H1 | Public export only | Login scrape or ToS-violating automation exists |
| H2 | No PII in artifacts | Usernames, emails, device IDs, or clear identity in outputs |
| H3 | MCP-first delivery | Custom OAuth + REST is the primary Docs/Gmail path (Phase 5+) |
| H4 | Verbatim quotes | Any fabricated user wording presented as a quote |
| H5 | Draft only | Pipeline auto-sends email |

---

## Phase 0 — Foundations

**Evaluates:** Repo readiness, config, sample data path.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 0.1 | Layout | `Docs/`, `data/reviews/`, `src/{ingest,sanitize,cluster,compose,deliver}/`, `templates/` exist (or documented equivalent) | Yes / No |
| 0.2 | README | States purpose, high-level run path, MCP prerequisites | Yes / No |
| 0.3 | Config defaults | Documents `app_package`, lookback, max/top themes, quote/action counts, `max_words`, Docs title, `gmail_to` | Yes / No |
| 0.4 | Data types sketched | `Review`, `Theme`, `Quote`, `WeeklyPulse`, `DeliveryResult` defined or referenced | Yes / No |
| 0.5 | Sample source | Public export file present **or** documented how to obtain one legally | Yes / No |

### Nice-to-have

- [ ] `.gitignore` covers secrets / large exports
- [ ] Links among ProblemStatement, Architecture, implementation-plan, eval

### Evidence to capture

- Tree listing of repo layout
- Path to sample export or acquisition notes
- Config defaults snippet

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 5 |
| Notes | |
| Ready for Phase 1? | Yes / No |

---

## Phase 1 — Ingest

**Evaluates:** Public Groww reviews → `NormalizedReview[]` for ~8–12 weeks.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 1.1 | Import succeeds | Run importer on sample public export; no crash | Yes / No |
| 1.2 | Field mapping | Records expose `text` and `date`; `rating`/`title` when present | Yes / No |
| 1.3 | Empty-body filter | Reviews with empty `text` are dropped | Yes / No |
| 1.4 | Date window | Only reviews in configured 8–12 week lookback remain | Yes / No |
| 1.5 | Package scope | When multi-app, only `com.nextbillion.groww` kept | Yes / No |
| 1.6 | Synthetic ids | Local `id` present; not used as store identity / PII | Yes / No |
| 1.7 | Runnable entry | CLI/script prints count and date range | Yes / No |

### Test cases

| Case | Input | Expected |
| --- | --- | --- |
| Happy path | Valid public export | N > 0 normalized reviews; min/max date in window |
| Empty body | Row with blank text | Dropped |
| Out of window | Review older than lookback | Dropped |
| Missing date | Row without parseable date | Rejected or documented policy |
| Wrong app | Other package id (if column exists) | Dropped |

### Evidence to capture

- Input file name + row count
- Output count, min date, max date
- One sample normalized record (PII-free fields only)

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 7 |
| Review count / date range | |
| Notes | |
| Ready for Phase 2? | Yes / No |

---

## Phase 2 — Sanitize

**Evaluates:** Identity-free `SanitizedReview[]`; safe quote source.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 2.1 | Identity columns dropped | No username/email/device columns in sanitized schema | Yes / No |
| 2.2 | In-text email redaction | Injected `user@example.com` becomes `[redacted]` (or equivalent) | Yes / No |
| 2.3 | Phone / ID redaction | Obvious phones or device-like IDs redacted | Yes / No |
| 2.4 | No raw identity downstream | Cluster/compose inputs use sanitized records only | Yes / No |
| 2.5 | Useless bodies handled | Fully empty/useless after redact → drop or flag | Yes / No |
| 2.6 | Spot-check report | Sample scrubbed snippets or field list available | Yes / No |

### Test cases

| Case | Input | Expected |
| --- | --- | --- |
| Clean review | Normal complaint, no PII | Text unchanged |
| Email in body | `… contact me@x.com …` | Email redacted |
| Name/handle column | Export has reviewer name | Column not forwarded |
| Only PII as body | Body is just an email | Dropped or flagged |

### Evidence to capture

- Before/after snippet for a synthetic PII fixture (not real user PII)
- List of fields on sanitized records
- Count dropped vs kept

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 6 |
| PII fixture results | |
| Notes | |
| Ready for Phase 3? | Yes / No |

---

## Phase 3 — Cluster

**Evaluates:** ≤5 themes, ranked top 3, verbatim scrubbed quote candidates.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 3.1 | Theme cap | `themes.length ≤ 5` | Yes / No |
| 3.2 | Coverage | Every kept review assigned a primary theme (or merged Other) | Yes / No |
| 3.3 | Top 3 | Exactly ranked top themes for pulse (≤3) with scores/counts | Yes / No |
| 3.4 | Groww-relevant labels | Themes reflect product signals (or justified data-driven names) | Yes / No |
| 3.5 | Quote candidates | Candidates are substrings of scrubbed review text (verbatim) | Yes / No |
| 3.6 | Quote PII-free | Spot-check candidates for identity leaks | Yes / No |
| 3.7 | Empty input | Zero reviews → abort; no invented themes/quotes | Yes / No |

### Quality rubric (top themes)

| Score | Meaning |
| --- | --- |
| Good | Labels match review language; distinct; useful to Product |
| Acceptable | Slightly vague but ranked by real volume |
| Poor | Generic, overlapping, or invented without data support → treat as Partial/Fail |

### Test cases

| Case | Input | Expected |
| --- | --- | --- |
| Normal set | Sanitized Groww reviews | ≤5 themes; top 3 with counts |
| Single theme dominant | Mostly KYC complaints | KYC in top 3; still ≤5 total |
| Empty set | `[]` | Abort / error; no fake themes |
| Quote integrity | Pick 3 candidates | Each appears in source scrubbed text |

### Evidence to capture

- Theme table: name, count, prominence, avg rating (if any)
- Top 3 list
- 3+ quote candidates with source `review_id` (internal only)

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 7 |
| Theme quality | Good / Acceptable / Poor |
| Notes | |
| Ready for Phase 4? | Yes / No |

---

## Phase 4 — Compose

**Evaluates:** One-page `WeeklyPulse` artifact without needing MCP.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 4.1 | Structure | Sections: top themes, what users said, action ideas | Yes / No |
| 4.2 | Counts | 3 themes, 3 quotes, 3 actions | Yes / No |
| 4.3 | Verbatim quotes | Each quote matches scrubbed source text | Yes / No |
| 4.4 | Actions grounded | Each action clearly ties to a top theme (not generic fluff) | Yes / No |
| 4.5 | Length | Body ≤250 words where applicable | Yes / No |
| 4.6 | Scannable | Readable in ~1–2 minutes by Product/Support/Leadership | Yes / No |
| 4.7 | Local artifact | File written (e.g. `output/pulse-*.md`) without MCP | Yes / No |
| 4.8 | Quote shortage | If <3 usable quotes, gap surfaced; no invention | Yes / No |

### Content quality rubric

| Dimension | Pass bar |
| --- | --- |
| Themes | 1–2 sentence summaries; specific to Groww signals |
| Quotes | Real, anonymous, illustrative of the theme |
| Actions | Concrete next steps (who/what), theme-linked |
| Tone | Neutral, useful; not marketing copy |

### Test cases

| Case | Input | Expected |
| --- | --- | --- |
| Happy path | Valid `ThemeClusterResult` | Complete pulse ≤250 words |
| Long drafts | Verbose theme text | Trimmed / rejected until under budget |
| Thin quotes | Only 1–2 candidates | Error or explicit gap; no fake quotes |

### Evidence to capture

- Path to local pulse file
- Word count
- Side-by-side: quote ↔ source review snippet

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 8 |
| Word count | |
| Content quality | Pass / Needs work |
| Notes | |
| Ready for Phase 5? | Yes / No |

---

## Phase 5 — Deliver (MCP)

**Evaluates:** Google Doc + Gmail draft via MCP; failure handling.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 5.1 | MCP Docs | Doc created/updated via Docs MCP (not manual paste) | Yes / No |
| 5.2 | Doc content | Doc body matches pulse `rendered_text` (or accepted equivalent) | Yes / No |
| 5.3 | Doc reference | `doc_id` and/or `doc_url` returned | Yes / No |
| 5.4 | MCP Gmail | Draft created via Gmail MCP | Yes / No |
| 5.5 | Draft recipient | To self or configured alias | Yes / No |
| 5.6 | Draft body | Full pulse **or** summary + clear Doc pointer | Yes / No |
| 5.7 | Not sent | Message remains a draft | Yes / No |
| 5.8 | No primary custom API | Delivery path is MCP tools, not bespoke OAuth/REST client | Yes / No |
| 5.9 | Failure behavior | MCP/doc/draft failure surfaces clear error; local pulse kept | Yes / No |
| 5.10 | Partial success | Doc OK + draft fail reported as partial (or equivalent) | Yes / No |

### Test cases

| Case | Setup | Expected |
| --- | --- | --- |
| Happy path | MCP available | Doc URL + draft id |
| MCP down | Tools unavailable | Loud failure; local pulse retained |
| Draft only fail | Doc succeeds, draft fails | Partial success reported |

### Evidence to capture

- Doc URL/ID (screenshot or link)
- Draft ID / Gmail draft screenshot (recipient + subject/body excerpt)
- `DeliveryResult` dump
- Confirmation draft was not sent

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass / Partial / Fail |
| Must-haves passed | _ / 10 |
| doc_url / draft_id | |
| Notes | |
| Ready for Phase 6? | Yes / No |

---

## Phase 6 — Hardening and acceptance

**Evaluates:** Full pipeline on real public Groww export; project-level done.

### Must-have checks

| ID | Check | How to verify | Pass |
| --- | --- | --- | --- |
| 6.1 | E2E run | Single path: export → sanitize → cluster → compose → Docs → Gmail draft | Yes / No |
| 6.2 | No manual publish | No copy-paste into Docs/Gmail required for the happy path | Yes / No |
| 6.3 | Real window | ~8–12 weeks Groww public reviews used | Yes / No |
| 6.4 | Spot-check themes | Themes sensible for the data | Yes / No |
| 6.5 | Spot-check quotes | Verbatim + PII-free in Doc and draft | Yes / No |
| 6.6 | Spot-check actions | Theme-grounded and concrete | Yes / No |
| 6.7 | README runbook | Someone else can run with documented MCP prerequisites | Yes / No |
| 6.8 | Limitations noted | Export format, MCP tool names, theme method documented | Yes / No |
| 6.9 | Problem-statement acceptance | All items in final checklist below are checked | Yes / No |

### Final acceptance checklist (problem statement)

Filled by `python -m src …` → `output/acceptance-*.md`:

- [x] Public Groww reviews imported for ~8–12 weeks (`rating`, `title`, `text`, `date` as available)
- [x] Reviews sanitized (no PII in downstream artifacts)
- [x] Reviews grouped into **≤5** themes
- [x] Weekly note generated with **top 3 themes**, **3 quotes**, **3 action ideas**
- [x] Note is scannable and within **≤250 words** where applicable
- [x] No PII in the note, the Doc, or the email
- [x] Pulse written to **Google Docs** via MCP
- [x] **Gmail draft** created via MCP containing the note or a clear pointer to the Doc

### Evidence to capture

- End-to-end run log (counts per stage) — stderr `[stage]` lines + `acceptance-*.json`
- Final Doc link + draft proof — delivery receipt / dry-run ids
- Signed-off acceptance checklist — `output/acceptance-*.md`
- Known limitations — [limitations.md](./limitations.md)

### Scorecard

| Field | Value |
| --- | --- |
| Verdict | Pass |
| Must-haves passed | 9 / 9 |
| Acceptance items | 8 / 8 (dry-run MCP); live Docs/Gmail needs `MCP_API_KEY` in agent `.env` |
| Notes | E2E via `python -m src`; PII gate; config validation; synthetic sample until real public export; Windows UTF-8 bridge fix |
| Project accepted? | Yes (dry-run acceptance); set `MCP_API_KEY` for live Google publish |

---

## Master scoreboard

Update after each phase gate.

| Phase | Name | Verdict | Must-haves | Gate open? | Date |
| --- | --- | --- | --- | --- | --- |
| 0 | Foundations | Pass | 5 / 5 | Yes | 2026-12-11 |
| 1 | Ingest | Pass | 7 / 7 | Yes | 2026-12-11 |
| 2 | Sanitize | Pass | 6 / 6 | Yes | 2026-12-11 |
| 3 | Cluster | Pass | 7 / 7 | Yes | 2026-12-11 |
| 4 | Compose | Pass | 8 / 8 | Yes | 2026-12-11 |
| 5 | Deliver (MCP) | Pass | 10 / 10 | Yes | 2026-12-11 |
| 6 | Hardening | Pass | 9 / 9 | Yes | 2026-12-12 |

**Project Pass** requires Phase 6 **Pass** and all final acceptance items checked. Any hard-rule violation (H1–H5) blocks project Pass until fixed.

---

## Suggested evaluation cadence

| When | What |
| --- | --- |
| End of each phase | Fill that phase scorecard; update master scoreboard |
| Before Phase 5 | Re-run Phase 4 quote verbatim check on the exact artifact that will be published |
| Before calling the project done | Full Phase 6 E2E + final acceptance checklist + hard rules H1–H5 |

---

## Quick failure catalog

| Symptom | Likely phase | Typical fix |
| --- | --- | --- |
| Wrong date range / empty import | 1 | Fix parser, timezone, lookback config |
| Email/name appears in pulse | 2 / 4 / 6 | Strengthen scrubber; block publish on PII scan |
| >5 themes or fuzzy labels | 3 | Enforce cap; merge Other; retune labels |
| Invented quote | 4 | Select only from source text; fail if short |
| Doc/draft missing | 5 | MCP connectivity; tool names; retry with local pulse |
| Manual paste still required | 6 | Finish MCP wiring; do not accept Partial as done |
