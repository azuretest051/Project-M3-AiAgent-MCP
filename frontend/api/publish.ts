import type { VercelRequest, VercelResponse } from '@vercel/node'

type InvokePayload = {
  tool: string
  arguments: Record<string, unknown>
}

async function invoke(
  base: string,
  apiKey: string,
  payload: InvokePayload,
): Promise<Record<string, unknown>> {
  const res = await fetch(`${base}/invoke`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  })
  const data = (await res.json()) as Record<string, unknown>
  if (!res.ok) {
    const err =
      typeof data.error === 'string' ? data.error : `MCP invoke failed (${res.status})`
    throw new Error(err)
  }
  return data
}

export default async function handler(req: VercelRequest, res: VercelResponse) {
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST')
    return res.status(405).json({ ok: false, error: 'Method not allowed' })
  }

  const base = (process.env.MCP_HTTP_URL || 'https://mcpserver01.vercel.app').replace(
    /\/$/,
    '',
  )
  const apiKey = process.env.MCP_API_KEY
  if (!apiKey) {
    return res.status(500).json({
      ok: false,
      error: 'MCP_API_KEY is not set on the frontend Vercel project',
    })
  }

  const { title, content, subject, body, to = 'me' } = (req.body || {}) as {
    title?: string
    content?: string
    subject?: string
    body?: string
    to?: string
  }

  if (!title || !content || !subject || !body) {
    return res.status(400).json({
      ok: false,
      error: 'Missing title, content, subject, or body',
    })
  }

  try {
    const doc = await invoke(base, apiKey, {
      tool: 'create_document',
      arguments: { title, content },
    })

    const draft = await invoke(base, apiKey, {
      tool: 'create_draft',
      arguments: { to, subject, body, send: false },
    })

    return res.status(200).json({ ok: true, doc, draft })
  } catch (error) {
    return res.status(502).json({
      ok: false,
      error: error instanceof Error ? error.message : 'Publish failed',
    })
  }
}
