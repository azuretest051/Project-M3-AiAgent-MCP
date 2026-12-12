export type McpHealth = {
  status: string
  name?: string
  version?: string
  sessionMode?: string
  platform?: string
}

export type McpReady = {
  status: string
  hasRefreshToken?: boolean
  mailProvider?: string
  sessionMode?: string
}

export type PublishResult = {
  ok: boolean
  doc?: { doc_id?: string; doc_url?: string; id?: string; url?: string }
  draft?: { draft_id?: string; id?: string; sent?: boolean }
  error?: string
}

const mcpBase =
  import.meta.env.VITE_MCP_HTTP_URL?.replace(/\/$/, '') ||
  'https://mcpserver01.vercel.app'

export async function fetchMcpHealth(): Promise<McpHealth> {
  const res = await fetch(`${mcpBase}/health`)
  if (!res.ok) throw new Error(`Health check failed (${res.status})`)
  return res.json()
}

export async function fetchMcpReady(): Promise<McpReady> {
  const res = await fetch(`${mcpBase}/ready`)
  if (!res.ok) throw new Error(`Ready check failed (${res.status})`)
  return res.json()
}

/** Publishes via frontend serverless proxy so MCP_API_KEY stays server-side. */
export async function publishPulse(payload: {
  title: string
  content: string
  subject: string
  body: string
  to?: string
}): Promise<PublishResult> {
  const res = await fetch('/api/publish', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = (await res.json()) as PublishResult
  if (!res.ok) {
    return { ok: false, error: data.error || `Publish failed (${res.status})` }
  }
  return data
}
