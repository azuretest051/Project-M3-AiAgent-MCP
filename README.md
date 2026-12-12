# Groww Weekly Review Pulse

Turn public Google Play reviews for **Groww** (`com.nextbillion.groww`) into a scannable weekly one-page pulse, then publish it to **Google Docs** and create a **Gmail draft** — using **MCP** for Docs and Gmail (no custom OAuth/REST as the primary path).

| | |
| --- | --- |
| Product | Groww — Stocks, Mutual Fund, IPO |
| Store listing | https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN |
| Docs | [Problem statement](Docs/ProblemStatement.md) · [Architecture](Docs/Architecture.md) · [Implementation plan](Docs/implementation-plan.md) · [Eval](Docs/eval.md) |

## Pipeline

```text
Ingest → Sanitize → Cluster → Compose → Deliver (Docs MCP + Gmail MCP)
```

Pulse contents: **top 3 themes**, **3 verbatim quotes**, **3 action ideas** (≤250 words). Max **5** themes in clustering. No PII in any artifact. Email is **draft only**.

## Repo layout

```text
Docs/                 # problem, architecture, plan, eval
data/reviews/         # public exports (see README there)
frontend/             # React UI (Vercel) → MCP backend
src/
  config.py           # defaults
  models.py           # shared types
  ingest/             # Phase 1
  sanitize/           # Phase 2
  cluster/            # Phase 3
  compose/            # Phase 4
  deliver/            # Phase 5 (MCP)
templates/            # weekly pulse template
output/               # local pulse artifacts
```

## Frontend (Vercel)

UI for the weekly pulse + MCP status / Docs+Gmail publish. Stitch-ready design tokens.

```bash
cd frontend
cp .env.example .env   # set MCP_API_KEY for publish
npm install
npm run dev            # http://localhost:5173
```

Production MCP backend: https://mcpserver01.vercel.app — see [frontend/README.md](frontend/README.md).

## Configuration defaults

Defined in `src/config.py`:

| Setting | Default |
| --- | --- |
| `app_package` | `com.nextbillion.groww` |
| `lookback_weeks` | `10` (allowed 8–12) |
| `max_themes` | `5` |
| `top_themes` | `3` |
| `quote_count` / `action_count` | `3` / `3` |
| `max_words` | `250` |
| `min_review_words` | `8` (drop shorter bodies after emoji strip) |
| `english_only` | `true` (drop non-English reviews) |
| `docs_title_pattern` | `Groww Weekly Pulse — {date}` |
| `gmail_to` | `me` (self / alias) |
| `groq_model` | `openai/gpt-oss-120b` (Phase 5 orchestrator only) |

## Sample data

Public-style synthetic export for plumbing:

`data/reviews/sample_groww_reviews.csv`

Replace with a real **public** export before production runs. See `data/reviews/README.md`. Do **not** scrape behind store logins.

## How to run

### Phase 6 — End-to-end (recommended)

Single path: ingest → sanitize → cluster → compose → PII gate → Docs + Gmail draft via MCP.

```bash
pip install -r requirements.txt
# copy .env.example → .env ; set GROQ_API_KEY (optional), MCP_HTTP_URL, MCP_API_KEY, GROWW_MCP_INVOKE

# Deterministic dry-run (no live Google; writes acceptance evidence under output/)
python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic

# Live MCP (Vercel) — requires MCP_HTTP_URL + MCP_API_KEY + GROWW_MCP_INVOKE
python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --deterministic
```

Artifacts: `output/pulse-*.md`, `output/delivery-*.json`, `output/acceptance-*.{json,md}`.

See [Docs/final-deployment.md](Docs/final-deployment.md) · [Docs/limitations.md](Docs/limitations.md) · [Docs/mcp-tools.md](Docs/mcp-tools.md).

### Stage-by-stage

1. Put a public export under `data/reviews/` (or use the sample CSV).
2. **Ingest (Phase 1)** — load export, print count / date range:

```bash
python -m src.ingest data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
python -m src.ingest data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --json --sample 3
```

3. **Sanitize (Phase 2)** — redact PII, report fields / scrub samples:

```bash
python -m src.sanitize data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
python -m src.sanitize data/reviews/sample_pii_fixture.csv --as-of 2026-12-11 --demo-scrub --sample 5
```

4. **Cluster (Phase 3)** — keyword catalog (no LLM), ≤5 themes adapted to clean review language; top 3 + quote candidates:

Themes: KYC · Payments · Withdrawals · Portfolio & statements · Onboarding & app experience

```bash
python -m src.cluster data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
python -m src.cluster data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --json
```

5. **Compose (Phase 4)** — weekly pulse (≤250 words) → local markdown:

```bash
python -m src.compose data/reviews/sample_groww_reviews.csv --as-of 2026-12-11
python -m src.compose data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --print
python -m src.compose data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --json
```

Writes `output/pulse-YYYY-MM-DD.md` (no MCP required).

6. **Deliver (Phase 5)** — Google Doc + Gmail **draft** via MCP (Groq may orchestrate tool calls):

```bash
pip install -r requirements.txt

# Deterministic dry-run (no LLM tokens; no live MCP)
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic

# Groq openai/gpt-oss-120b orchestrates MCP tools (requires GROQ_API_KEY)
python -m src.deliver --pulse output/pulse-2026-12-11.md --dry-run --groq

# Live MCP bridge + Groq
# set GROWW_MCP_INVOKE=... and GROQ_API_KEY=...
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --groq
```

## MCP prerequisites

- Host/runtime with **Google Docs MCP** and **Gmail MCP** available (course/environment tooling).
- Required tool name aliases are listed in [Docs/mcp-tools.md](Docs/mcp-tools.md).
- Optional: **Groq** `GROQ_API_KEY` + model `openai/gpt-oss-120b` to orchestrate MCP tool calls (not for theme clustering).
- Auth and HTTP for Google live in MCP servers — this project does not use custom Google OAuth/REST as the primary path.
- Gmail step creates a **draft**; a human sends.
- If MCP is down: delivery fails loudly; `output/pulse-*.md` is retained for retry.

## Status

- **Phase 0** — Foundations complete
- **Phase 1** — Ingest complete (`python -m src.ingest`)
- **Phase 2** — Sanitize complete (`python -m src.sanitize`)
- **Phase 3** — Cluster complete (`python -m src.cluster`)
- **Phase 4** — Compose complete (`python -m src.compose` → `output/pulse-*.md`)
- **Phase 5** — Deliver complete (`python -m src.deliver`; MCP-first; optional Groq `openai/gpt-oss-120b` orchestration)
- **Phase 6** — Hardening complete (`python -m src` E2E; config validation; PII gate; acceptance evidence; [limitations](Docs/limitations.md))
