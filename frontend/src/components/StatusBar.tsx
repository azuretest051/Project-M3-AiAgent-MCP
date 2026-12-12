import type { McpHealth, McpReady } from '../lib/mcp'

type Props = {
  health: McpHealth | null
  ready: McpReady | null
  loading: boolean
  error: string | null
  onRefresh: () => void
}

function Dot({ ok }: { ok: boolean | null }) {
  const color =
    ok === null ? 'bg-ink-soft/40' : ok ? 'bg-leaf-bright' : 'bg-danger'
  return (
    <span
      className={`status-dot inline-block size-2 rounded-full ${color}`}
      aria-hidden
    />
  )
}

export function StatusBar({ health, ready, loading, error, onRefresh }: Props) {
  const healthy = health ? health.status === 'ok' : null
  const isReady = ready ? ready.status === 'ready' : null

  return (
    <div className="flex flex-wrap items-center gap-3 text-sm text-ink-soft">
      <div className="flex items-center gap-2 rounded-full border border-line bg-paper/80 px-3 py-1.5 backdrop-blur">
        <Dot ok={healthy} />
        <span>
          MCP {loading ? 'checking…' : healthy ? `online · v${health?.version ?? '?'}` : 'offline'}
        </span>
      </div>
      <div className="flex items-center gap-2 rounded-full border border-line bg-paper/80 px-3 py-1.5 backdrop-blur">
        <Dot ok={isReady} />
        <span>
          Google{' '}
          {isReady === null
            ? '…'
            : isReady
              ? `ready · ${ready?.mailProvider ?? 'gmail'}`
              : 'not ready'}
        </span>
      </div>
      <button
        type="button"
        onClick={onRefresh}
        className="rounded-full border border-line bg-white/70 px-3 py-1.5 font-medium text-ink transition hover:border-leaf hover:text-leaf"
      >
        Refresh
      </button>
      {error ? <span className="text-danger">{error}</span> : null}
    </div>
  )
}
