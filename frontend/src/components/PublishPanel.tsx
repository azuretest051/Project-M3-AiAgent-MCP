import { useState } from 'react'
import type { Pulse } from '../data/samplePulse'
import { publishPulse } from '../lib/mcp'

type Props = {
  pulse: Pulse
}

export function PublishPanel({ pulse }: Props) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [docUrl, setDocUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function onPublish() {
    setBusy(true)
    setError(null)
    setMessage(null)
    setDocUrl(null)

    const title = `${pulse.title} — ${pulse.asOf}`
    const result = await publishPulse({
      title,
      content: pulse.markdown,
      subject: title,
      body: `${pulse.markdown}\n\n---\nDraft only — not sent automatically.`,
      to: 'me',
    })

    setBusy(false)

    if (!result.ok) {
      setError(result.error || 'Publish failed')
      return
    }

    const url =
      result.doc?.doc_url ||
      result.doc?.url ||
      (result.doc?.doc_id
        ? `https://docs.google.com/document/d/${result.doc.doc_id}/edit`
        : null)
    const draftId = result.draft?.draft_id || result.draft?.id

    setDocUrl(url)
    setMessage(
      draftId
        ? `Published. Gmail draft ${draftId} created (not sent).`
        : 'Published to Google Docs.',
    )
  }

  return (
    <section className="rounded-2xl border border-dashed border-leaf/40 bg-mist/60 p-6 md:p-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h2 className="font-display text-2xl font-medium text-ink">
            Deliver via MCP
          </h2>
          <p className="mt-2 max-w-xl text-sm text-ink-soft">
            Creates a Google Doc and a Gmail <strong>draft</strong> through the
            production MCP at{' '}
            <code className="rounded bg-white/80 px-1.5 py-0.5 text-xs">
              mcpserver01.vercel.app
            </code>
            . Nothing is sent automatically.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={() => void onPublish()}
          className="inline-flex items-center justify-center rounded-full bg-leaf px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-leaf-bright disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? 'Publishing…' : 'Publish pulse'}
        </button>
      </div>

      {message ? (
        <p className="mt-4 text-sm font-medium text-leaf">{message}</p>
      ) : null}
      {docUrl ? (
        <a
          href={docUrl}
          target="_blank"
          rel="noreferrer"
          className="mt-2 inline-block text-sm font-medium text-ink underline decoration-leaf/50 underline-offset-4 hover:text-leaf"
        >
          Open Google Doc
        </a>
      ) : null}
      {error ? <p className="mt-4 text-sm text-danger">{error}</p> : null}
    </section>
  )
}
