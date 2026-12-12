# Final deployment — Groww Pulse AI Agent + MCP on Vercel

## Repos / targets

| Piece | URL |
| --- | --- |
| AI Agent | https://github.com/azuretest051/Project-M3-AiAgent-MCP |
| MCP Server (source) | https://github.com/azuretest051/MCP-Server |
| Vercel project | https://vercel.com/azuretest051/mcpserver_01 |
| Vercel Git mirror | https://github.com/azuretest051/mcpserver_01 |

## Architecture after deploy

```text
AI Agent (local Python)
  GROWW_MCP_INVOKE → scripts/agent-bridge.mjs
       │
       ▼  POST /invoke  +  Authorization: Bearer MCP_API_KEY
Vercel MCP (mcpserver_01)
  create_document  → Google Docs
  create_draft     → Gmail draft (never send)
```

---

## Step 1 — MCP Server: Google OAuth (once)

In `Project-M3-MCP Server` (or a clone of `MCP-Server`):

```bash
npm install
# .env must have GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET
npm run auth
```

Copy the printed `GOOGLE_REFRESH_TOKEN` into `.env`.

**Required scopes** (script requests these automatically):

- `https://www.googleapis.com/auth/gmail.compose` (drafts)
- `https://www.googleapis.com/auth/documents` (create Doc)

If your existing `token.json` only has `gmail.send`, re-run `npm run auth` or drafts will fail with 403.

---

## Step 2 — Vercel env vars

In [mcpserver_01 → Settings → Environment Variables](https://vercel.com/azuretest051/mcpserver_01/settings/environment-variables), set for **Production** (and Preview if desired):

```env
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REFRESH_TOKEN=...
MCP_API_KEY=<long-random-secret>
```

Optional: `LOG_LEVEL=info`, `MAIL_PROVIDER=gmail`.

Do **not** upload `token.json` / `.env` / `credentials.json`.

---

## Step 3 — Deploy MCP to Vercel production

### Option A — Dashboard (Git)

1. Ensure Vercel project is connected to GitHub `azuretest051/mcpserver_01` **or** `azuretest051/MCP-Server`.
2. Push latest MCP code to that connected branch (`main`).
3. Deployments → promote / wait for Production Ready.

### Option B — CLI

```bash
cd "C:/Projects/Project-M3-MCP Server"
npx vercel login
npx vercel link          # select azuretest051 / mcpserver_01
npx vercel env pull      # optional check
npx vercel --prod
```

---

## Step 4 — Verify MCP

Replace `BASE` and `KEY`:

```bash
curl -sS https://BASE/health
curl -sS https://BASE/ready
curl -sS -o /nul -w "%{http_code}\n" https://BASE/mcp
# expect 401 without Authorization

curl -sS -X POST https://BASE/invoke ^
  -H "Authorization: Bearer KEY" ^
  -H "Content-Type: application/json" ^
  -d "{\"tool\":\"create_document\",\"arguments\":{\"title\":\"MCP smoke\",\"content\":\"ok\"}}"
```

`/ready` must show `hasRefreshToken: true`.

---

## Step 5 — Wire AI Agent locally

In `Project-M3-AiAgent+MCP` `.env`:

```env
GROQ_API_KEY=...
MCP_HTTP_URL=https://<your-vercel-domain>
MCP_API_KEY=<same as Vercel>
GROWW_MCP_INVOKE=node "C:/Projects/Project-M3-MCP Server/scripts/agent-bridge.mjs"
```

Dry-run (no Vercel):

```bash
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --dry-run --deterministic
```

Live deliver (Docs + Gmail draft via Vercel MCP):

```bash
python -m src.deliver data/reviews/sample_groww_reviews.csv --as-of 2026-12-11 --deterministic
```

---

## Step 6 — Acceptance checklist

- [x] Vercel Production deployment exists for `mcpserver_01` (`https://mcpserver01.vercel.app`, commit `7df3c73`, version `1.1.0`)
- [x] `GET /health` → 200, `sessionMode: "stateless"`
- [x] `GET /ready` → 200, `hasRefreshToken: true`
- [x] Unauthenticated `/mcp` → 401
- [x] `/invoke` auth gate works (Bearer accepted; unknown tool → 400)
- [ ] `/invoke` `create_document` returns `doc_url` (live Google write)
- [ ] `/invoke` `create_draft` returns `draft_id` with `sent: false` (needs `gmail.compose` scope)
- [ ] Agent `python -m src.deliver` (live) status `success`
- [x] Secrets only in Vercel / local `.env` (not in git)

---

## Known blockers

| Issue | Fix |
| --- | --- |
| Vercel shows “No Production Deployment” | Complete Step 3 |
| Draft 403 / auth errors | Re-run `npm run auth` for `gmail.compose`, update `GOOGLE_REFRESH_TOKEN` on Vercel |
| Agent “MCP unavailable” | Set `GROWW_MCP_INVOKE` + `MCP_HTTP_URL` + `MCP_API_KEY` |
| Git mirror `mcpserver_01` outdated vs `MCP-Server` | Push/sync latest MCP code to the repo Vercel watches |
