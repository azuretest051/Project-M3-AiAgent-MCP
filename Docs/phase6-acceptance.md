# Phase 6 — Hardening acceptance record

Date: **2026-12-12**  
Command:

```bash
python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic
```

## Must-have checks (eval §Phase 6)

| ID | Check | Pass |
| --- | --- | --- |
| 6.1 | E2E run (`python -m src`) | Yes |
| 6.2 | No manual publish | Yes |
| 6.3 | ~8–12 week window (sample export) | Yes |
| 6.4 | Themes sensible | Yes — Payments, KYC, Onboarding |
| 6.5 | Quotes verbatim + PII-free | Yes — PII gate clean |
| 6.6 | Actions theme-grounded | Yes |
| 6.7 | README runbook | Yes |
| 6.8 | Limitations documented | Yes — [limitations.md](./limitations.md) |
| 6.9 | Problem-statement acceptance | Yes — 8/8 on dry-run |

## Evidence artifacts

| Artifact | Path |
| --- | --- |
| Pulse | `output/pulse-2026-12-11.md` |
| Delivery receipt | `output/delivery-2026-12-11.json` |
| Acceptance JSON | `output/acceptance-2026-12-11.json` |
| Acceptance MD | `output/acceptance-2026-12-11.md` |

## Live MCP note

Production MCP is at `https://mcpserver01.vercel.app` (`/health` ok).  
Agent `.env` must set `MCP_API_KEY` (same as Vercel) for live Docs/Gmail. Without it, `/invoke` returns Unauthorized.

```bash
# After setting MCP_API_KEY:
python -m src data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --deterministic
```

## Hardening shipped

- Config validation (`lookback_weeks` 8–12, theme/quote/action caps)
- Stage logging on stderr
- Empty-set abort after ingest/sanitize
- Pre-publish PII gate
- Acceptance evidence writer
- `.env` auto-load
- UTF-8-safe MCP bridge stdin (Windows)
