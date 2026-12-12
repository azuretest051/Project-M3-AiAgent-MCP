# MCP tools required for Phase 5 (Deliver)

Delivery is **MCP-first**: the app does **not** use a custom Google OAuth + REST client as the primary path. Auth and HTTP live in environment Docs/Gmail MCP servers.

**Orchestration (optional LLM):** Groq model `openai/gpt-oss-120b` may choose/order MCP tool calls. Theme clustering stays keyword-based (no LLM). Doc body is always the verbatim composed pulse.

## Required servers / tools

The deliver module tries these names (first match wins):

### Google Docs

| Server aliases | Tool aliases | Arguments | Expected result |
| --- | --- | --- | --- |
| `google-docs`, `docs` | `create_document`, `docs_create`, `create_doc` | `title`, `content` (also sent as `body` / `text`) | `id` / `doc_id` and ideally `url` / `doc_url` |

**Production server:** [azuretest051/MCP-Server](https://github.com/azuretest051/MCP-Server) on Vercel (`mcpserver_01`) exposes `create_document` (plus `/invoke` bridge).

### Gmail

| Server aliases | Tool aliases | Arguments | Expected result |
| --- | --- | --- | --- |
| `gmail`, `google-gmail` | `create_draft`, `gmail_create_draft`, `drafts_create` | `to`, `subject`, `body` (`send: false`) | `id` / `draft_id`; must **not** send |

**Production server:** same MCP — use `create_draft` (never `send_email` for pulse delivery).

**Hard rule:** Gmail step creates a **draft only**. Never auto-send.

## Groq setup

```bash
pip install -r requirements.txt
# set GROQ_API_KEY in the environment (see .env.example)
```

| Flag | Behavior |
| --- | --- |
| (default) | Use Groq when `GROQ_API_KEY` is set; otherwise deterministic |
| `--groq` | Force Groq `openai/gpt-oss-120b` (errors if key missing) |
| `--deterministic` | Fixed Docs → Gmail order; **no LLM tokens** |

## Wiring this environment

### Option A — Dry run (no MCP servers)

```bash
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic
```

With Groq + dry-run MCP:

```bash
python -m src.deliver --pulse output/pulse-2026-12-11.md --dry-run --groq
```

Writes local pulse + `output/mcp-dry-run-*.json` + `output/delivery-*.json`.

### Option B — Live MCP via bridge command

Set `GROWW_MCP_INVOKE` to a command that:

1. Reads one JSON object on stdin: `{"server","tool","arguments"}`
2. Invokes the matching MCP tool in your host
3. Prints one JSON object on stdout (tool result)

```bash
set GROWW_MCP_INVOKE=python path\to\your_mcp_bridge.py
set GROQ_API_KEY=...
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --groq
```

### Option C — Retry from local pulse

```bash
python -m src.deliver --pulse output/pulse-2026-12-11.md --dry-run --deterministic
```

## Failure behavior

| Case | Behavior |
| --- | --- |
| MCP unavailable (no bridge, not dry-run) | Loud error; local pulse retained |
| Groq key missing with `--groq` | Loud error; local pulse retained |
| Doc fails | `status=failed`; draft not attempted (deterministic) / reported in errors (Groq) |
| Doc OK, draft fails | `status=partial`; receipt lists gmail error |
| Both OK | `status=success` (or `dry_run`) |
