import { readFileSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

function loadEnvFile() {
  const envPath = resolve(import.meta.dirname, '.env')
  if (!existsSync(envPath)) return
  for (const line of readFileSync(envPath, 'utf8').split(/\r?\n/)) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) continue
    const eq = trimmed.indexOf('=')
    if (eq < 0) continue
    const key = trimmed.slice(0, eq).trim()
    const value = trimmed.slice(eq + 1).trim()
    if (!(key in process.env)) process.env[key] = value
  }
}

function localPublishApi(): Plugin {
  return {
    name: 'local-publish-api',
    configureServer(server) {
      loadEnvFile()
      server.middlewares.use('/api/publish', async (req, res) => {
        if (req.method !== 'POST') {
          res.statusCode = 405
          res.setHeader('Content-Type', 'application/json')
          res.end(JSON.stringify({ ok: false, error: 'Method not allowed' }))
          return
        }

        try {
          const chunks: Buffer[] = []
          for await (const chunk of req) {
            chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk))
          }
          const body = JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}') as {
            title?: string
            content?: string
            subject?: string
            body?: string
            to?: string
          }

          const base = (
            process.env.MCP_HTTP_URL ||
            process.env.VITE_MCP_HTTP_URL ||
            'https://mcpserver01.vercel.app'
          ).replace(/\/$/, '')
          const apiKey = process.env.MCP_API_KEY

          if (!apiKey) {
            res.statusCode = 500
            res.setHeader('Content-Type', 'application/json')
            res.end(
              JSON.stringify({
                ok: false,
                error:
                  'MCP_API_KEY missing in frontend/.env (needed for /api/publish)',
              }),
            )
            return
          }

          if (!body.title || !body.content || !body.subject || !body.body) {
            res.statusCode = 400
            res.setHeader('Content-Type', 'application/json')
            res.end(
              JSON.stringify({
                ok: false,
                error: 'Missing title, content, subject, or body',
              }),
            )
            return
          }

          async function invoke(tool: string, args: Record<string, unknown>) {
            const r = await fetch(`${base}/invoke`, {
              method: 'POST',
              headers: {
                Authorization: `Bearer ${apiKey}`,
                'Content-Type': 'application/json',
              },
              body: JSON.stringify({ tool, arguments: args }),
            })
            const data = (await r.json()) as Record<string, unknown>
            if (!r.ok) {
              throw new Error(
                typeof data.error === 'string'
                  ? data.error
                  : `MCP invoke failed (${r.status})`,
              )
            }
            return data
          }

          const doc = await invoke('create_document', {
            title: body.title,
            content: body.content,
          })
          const draft = await invoke('create_draft', {
            to: body.to || 'me',
            subject: body.subject,
            body: body.body,
            send: false,
          })

          res.statusCode = 200
          res.setHeader('Content-Type', 'application/json')
          res.end(JSON.stringify({ ok: true, doc, draft }))
        } catch (error) {
          res.statusCode = 502
          res.setHeader('Content-Type', 'application/json')
          res.end(
            JSON.stringify({
              ok: false,
              error: error instanceof Error ? error.message : 'Publish failed',
            }),
          )
        }
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), localPublishApi()],
  server: {
    port: 5173,
  },
})
