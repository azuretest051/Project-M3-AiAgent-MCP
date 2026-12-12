# Known limitations

Documented for Phase 6 acceptance (Architecture / implementation-plan).

## Export format

| Item | Detail |
| --- | --- |
| Source | **Public** CSV/JSON exports only — no Play Store login scrape |
| Required columns | `text`, `date` |
| Preferred | `rating`, `title`, optional `app_package` |
| Sample in repo | `data/reviews/sample_groww_reviews.csv` is **synthetic public-style** data for plumbing |
| Production | Replace with a real public Groww export covering ~8–12 weeks before ops use |

## Theme method

| Item | Detail |
| --- | --- |
| Approach | Keyword / catalog clustering (no LLM) |
| Catalog | KYC, Payments, Withdrawals, Portfolio & statements, Onboarding & app experience (+ Other merge) |
| Caps | ≤5 themes total; pulse uses top 3 by prominence |
| Trade-off | Misses novel themes outside the catalog vocabulary |

## MCP tools

| Surface | Tool names tried (first match wins) |
| --- | --- |
| Docs | `create_document`, `docs_create`, `create_doc` |
| Gmail | `create_draft`, `gmail_create_draft`, `drafts_create` (`send: false`) |
| Production server | [MCP-Server](https://github.com/azuretest051/MCP-Server) on Vercel (`mcpserver01.vercel.app`) |
| Bridge | `GROWW_MCP_INVOKE` → `scripts/agent-bridge.mjs` → `POST /invoke` |
| Auth | `MCP_API_KEY` bearer; Google auth lives in the MCP server, not this app |

## Delivery rules

- No custom Google OAuth/REST as the primary path in this repository
- Gmail is **draft only** — a human sends
- If MCP is down: delivery fails loudly; `output/pulse-*.md` is retained for retry
- Pre-publish **PII gate** blocks Docs/Gmail when residual PII-like patterns remain in the pulse

## Orchestration

- Optional Groq `openai/gpt-oss-120b` may order MCP tool calls when `GROQ_API_KEY` is set
- Theme clustering never uses the LLM
- Prefer `--deterministic` for reproducible acceptance runs
