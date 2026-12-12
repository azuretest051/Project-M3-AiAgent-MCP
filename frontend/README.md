# Groww Pulse — Frontend

React UI for the weekly Groww review pulse. Talks to the production MCP backend on Vercel.

| | |
| --- | --- |
| Backend (MCP) | https://mcpserver01.vercel.app |
| Local UI | `npm run dev` → http://localhost:5173 |
| Design | Stitch-ready (see [`.stitch/README.md`](./.stitch/README.md)) |

## Features

- Live MCP `/health` + `/ready` status
- Pulse view: top themes, verbatim quotes, action ideas
- **Publish** → Google Doc + Gmail draft via `/api/publish` (server-side `MCP_API_KEY`)

## Setup

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

`.env` for local Vite (public only):

```env
VITE_MCP_HTTP_URL=https://mcpserver01.vercel.app
```

## Deploy to Vercel

1. Import this `frontend/` folder as a Vercel project (or set Root Directory to `frontend`).
2. Set env vars on the project:

| Variable | Value |
| --- | --- |
| `VITE_MCP_HTTP_URL` | `https://mcpserver01.vercel.app` |
| `MCP_HTTP_URL` | `https://mcpserver01.vercel.app` |
| `MCP_API_KEY` | same secret as MCP backend |

3. Deploy. Open the production URL to check the pulse UI.

```bash
npx vercel --prod
```

## Stitch

UI tokens and layout are designed to match a Stitch-style system. Drop Stitch exports into `.stitch/designs/` and sync when MCP is available — details in `.stitch/README.md`.
