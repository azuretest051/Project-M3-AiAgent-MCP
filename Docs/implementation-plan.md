# Implementation Plan

Phase-wise plan for building **Groww Weekly Review Pulse**, derived from [ProblemStatement.md](./ProblemStatement.md) and [Architecture.md](./Architecture.md).

## Overview

| Phase | Name | Outcome |
| --- | --- | --- |
| 0 | Foundations | Repo, config, sample data, docs links |
| 1 | Ingest | Public Groww reviews loaded and normalized (8–12 weeks) |
| 2 | Sanitize | PII stripped; identity-free reviews |
| 3 | Cluster | ≤5 themes; top 3 ranked; quote candidates |
| 4 | Compose | One-page pulse (themes, 3 quotes, 3 actions, ≤250 words) |
| 5 | Deliver (MCP) | Google Doc + Gmail draft via MCP |
| 6 | Hardening | End-to-end run, acceptance, polish |

**Pipeline reminder:** Ingest → Sanitize → Cluster → Compose → Deliver

**Hard rules across all phases**

- Public review exports only (no login scrape / ToS-violating automation)
- No PII in any artifact
- Docs and Gmail via MCP only (no custom OAuth + REST as primary path)
- Quotes verbatim; no invented user wording
- Draft email only (do not auto-send)

---

## Phase 0 — Foundations

**Goal:** Project skeleton and shared contracts so later phases plug in cleanly.

### Tasks

1. Confirm repo layout (align with Architecture §12):
   - `Docs/` — problem, architecture, this plan
   - `data/reviews/` — public exports (gitignore if needed)
   - `src/ingest`, `src/sanitize`, `src/cluster`, `src/compose`, `src/deliver`
   - `templates/weekly_pulse.md`
2. Add a short `README.md` (purpose, how to run, MCP prerequisites).
3. Define logical config (Architecture §13):
   - `app_package = com.nextbillion.groww`
   - `lookback_weeks` (8–12), `max_themes = 5`, `top_themes = 3`
   - `quote_count = 3`, `action_count = 3`, `max_words = 250`
   - `docs_title_pattern`, `gmail_to`
4. Sketch shared data types: `Review`, `Theme`, `Quote`, `WeeklyPulse`, `DeliveryResult`.
5. Place one **public** sample/export file under `data/reviews/` (or document how to obtain it).

### Exit criteria

- [ ] Folder structure exists
- [ ] Config defaults documented
- [ ] Sample public export path known
- [ ] README explains purpose and high-level run path

**Depends on:** nothing  
**Unlocks:** Phase 1

---

## Phase 1 — Ingest (Review importer)

**Goal:** Load ~8–12 weeks of public Groww reviews into `NormalizedReview[]`.

### Tasks

1. Implement export parser (CSV and/or JSON — match the sample format).
2. Map fields: `rating`, `title`, `text`, `date` (whatever the export provides).
3. Filter:
   - package `com.nextbillion.groww` when multi-app
   - drop empty-body reviews
   - keep only the lookback window (8–12 weeks)
4. Assign synthetic local `id`s (not store identity).
5. Emit `NormalizedReview[]` and a small CLI/script entrypoint: “load export → print count / date range”.

### Exit criteria

- [ ] Import succeeds on the sample public export
- [ ] Date window and empty-body filters work
- [ ] Normalized records have stable shape for Phase 2

**Depends on:** Phase 0  
**Unlocks:** Phase 2

---

## Phase 2 — Sanitize (PII scrubber)

**Goal:** Produce `SanitizedReview[]` with no identifiable reviewer data.

### Tasks

1. Drop identity columns from exports (usernames, emails, device IDs, etc.).
2. Redact in-text PII in `title` / `text` (emails, phones, obvious IDs → `[redacted]`).
3. Ensure downstream stages never receive raw identity fields.
4. Add a quick check/report: “fields present after sanitize” / sample scrubbed snippets.

### Exit criteria

- [ ] No usernames, emails, device IDs, or similar in sanitized output
- [ ] Quotes later can only come from scrubbed text
- [ ] Empty or fully-redacted useless bodies handled (drop or flag)

**Depends on:** Phase 1  
**Unlocks:** Phase 3

---

## Phase 3 — Cluster (Theme clusterer)

**Goal:** Group reviews into ≤5 themes; rank top 3; collect quote candidates.

### Tasks

1. Choose clustering approach (rule/keyword catalog, embeddings + labels, or LLM-assisted labeling — keep ≤5 themes).
2. Seed Groww-oriented labels as needed: onboarding, KYC, payments, statements/portfolio, withdrawals — adapt to actual language.
3. Assign each review a primary theme; merge/drop “Other” so total themes ≤5.
4. Score prominence (count; optionally weight 1–2★).
5. Select **top 3** themes for the pulse.
6. Collect **verbatim, scrubbed** quote candidates from top themes.

### Exit criteria

- [ ] Theme count ≤5
- [ ] Top 3 ranked and explained by counts/scores
- [ ] Quote candidates are verbatim and PII-free
- [ ] Empty input aborts cleanly (no invented themes)

**Depends on:** Phase 2  
**Unlocks:** Phase 4

---

## Phase 4 — Compose (Pulse composer)

**Goal:** Produce a scannable `WeeklyPulse` (≤250 words) with required sections.

### Tasks

1. Add `templates/weekly_pulse.md` matching Architecture §6.4 skeleton.
2. Select exactly **3** quotes from candidates (prefer coverage across top themes).
3. Draft exactly **3** action ideas grounded in the top themes (specific, not generic).
4. Summarize top 3 themes in 1–2 sentences each.
5. Render `rendered_text`; validate word count ≤250 where applicable.
6. Persist a local artifact (e.g. `output/pulse-YYYY-MM-DD.md`) for delivery and retry.

### Exit criteria

- [ ] Pulse has top 3 themes, 3 verbatim quotes, 3 actions
- [ ] Within length budget and readable by Product / Support / Leadership
- [ ] No invented quotes; gap surfaced if fewer than 3 usable quotes
- [ ] Local pulse file available without MCP

**Depends on:** Phase 3  
**Unlocks:** Phase 5

---

## Phase 5 — Deliver (Docs + Gmail via MCP)

**Goal:** Publish the pulse to Google Docs and create a Gmail draft — MCP-first.

### Tasks

1. Confirm environment Docs MCP and Gmail MCP servers/tools are available; document required tool names.
2. **Docs publisher**
   - Create or update a doc titled per `docs_title_pattern`
   - Write full `rendered_text`
   - Capture `doc_id` / `doc_url`
3. **Gmail drafter**
   - Create draft to self/alias (`gmail_to`)
   - Body = full pulse **or** short summary + clear Doc link
   - Do **not** send
4. Wire delivery after compose; return `DeliveryResult`.
5. Handle failures (Architecture §10): MCP down, doc fail, draft fail, partial success.

### Exit criteria

- [ ] Pulse appears in Google Docs via MCP
- [ ] Gmail draft exists via MCP (note or pointer to Doc)
- [ ] No custom OAuth/REST client as primary path
- [ ] Errors are clear; local pulse retained for retry

**Depends on:** Phase 4 + working Docs/Gmail MCP in the environment  
**Unlocks:** Phase 6

---

## Phase 6 — Hardening and acceptance

**Goal:** One clean end-to-end run that meets the problem-statement acceptance list.

### Tasks

1. [x] Run full pipeline on public Groww export (~8–12 weeks) — `python -m src` (sample CSV until real export).
2. [x] Spot-check: themes sensible, quotes verbatim, actions theme-grounded, no PII.
3. [x] Verify Docs + Gmail draft path via MCP (dry-run evidence; live needs `MCP_API_KEY`).
4. [x] Fill gaps: logging, config validation, empty-set abort, README runbook, PII gate.
5. [x] Tick the acceptance checklist (below) — see [phase6-acceptance.md](./phase6-acceptance.md).

### Exit criteria

- [x] Full pipeline succeeds without manual copy-paste into Docs/Gmail (`python -m src`)
- [x] All acceptance items checked (see `output/acceptance-*.md` after E2E)
- [x] Known limitations documented (export format, MCP tool names, theme method) — [limitations.md](./limitations.md)

**Depends on:** Phases 0–5

---

## Suggested build order (week sketch)

| Window | Focus |
| --- | --- |
| Day 1 | Phase 0 + Phase 1 (sample export + importer) |
| Day 2 | Phase 2 + start Phase 3 (sanitize + theme catalog) |
| Day 3 | Finish Phase 3 + Phase 4 (cluster + compose + local pulse) |
| Day 4 | Phase 5 (MCP Docs + Gmail) |
| Day 5 | Phase 6 (E2E, acceptance, README polish) |

Adjust if MCP access or export format takes longer; deliver a **local pulse file** before MCP so compose can be validated independently.

---

## Dependencies between phases

```text
Phase 0 Foundations
    │
    ▼
Phase 1 Ingest ──────────────▶ NormalizedReview[]
    │
    ▼
Phase 2 Sanitize ────────────▶ SanitizedReview[]
    │
    ▼
Phase 3 Cluster ─────────────▶ ThemeClusterResult
    │
    ▼
Phase 4 Compose ─────────────▶ WeeklyPulse (+ local file)
    │
    ▼
Phase 5 Deliver (MCP) ───────▶ Doc + Gmail draft
    │
    ▼
Phase 6 Hardening ───────────▶ Accepted E2E
```

Compose can be demoed with a local markdown file before MCP is ready. Do not start Phase 5 until Phase 4 produces a stable `rendered_text`.

---

## Acceptance checklist (project done)

From [ProblemStatement.md](./ProblemStatement.md) / Architecture §15.

Run `python -m src … --dry-run --deterministic` (or live) and confirm `output/acceptance-*.md`. Expected when E2E succeeds:

- [x] Public Groww reviews imported for ~8–12 weeks (`rating`, `title`, `text`, `date` as available)
- [x] Reviews sanitized (no PII in downstream artifacts)
- [x] Reviews grouped into **≤5** themes
- [x] Weekly note generated with **top 3 themes**, **3 quotes**, **3 action ideas**
- [x] Note is scannable and within **≤250 words** where applicable
- [x] No PII in the note, the Doc, or the email
- [x] Pulse written to **Google Docs** via MCP (dry-run synthetic ids or live `doc_url`)
- [x] **Gmail draft** created via MCP containing the note or a clear pointer to the Doc

---

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Export format unclear / incomplete fields | Normalize flexibly; require `text` + `date`; document assumed columns |
| Temptation to scrape Play Store | Refuse; only public exports; state this in README |
| MCP servers missing or renamed | Document required tools; keep local pulse; fail delivery loudly |
| Fewer than 3 usable quotes | Surface gap; do not invent wording |
| Theme sprawl | Hard cap 5; merge low-count buckets |
| PII leaking into Doc/email | Sanitize before cluster; spot-check quotes in Phase 6 |
| Overlong pulse | Enforce `max_words` in composer; use fixed template |

---

## Out of scope (do not schedule)

- Custom Google OAuth client or primary Docs/Gmail REST SDK
- Auto-sending the Gmail message
- Real-time review streaming
- Storing reviewer identities
- Login-gated Play Store scraping
