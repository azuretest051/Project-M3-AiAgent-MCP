import { useCallback, useEffect, useState } from 'react'
import { ActionList } from './components/ActionList'
import { PublishPanel } from './components/PublishPanel'
import { QuoteList } from './components/QuoteList'
import { StatusBar } from './components/StatusBar'
import { ThemeCard } from './components/ThemeCard'
import { samplePulse } from './data/samplePulse'
import {
  fetchMcpHealth,
  fetchMcpReady,
  type McpHealth,
  type McpReady,
} from './lib/mcp'

export default function App() {
  const pulse = samplePulse
  const [health, setHealth] = useState<McpHealth | null>(null)
  const [ready, setReady] = useState<McpReady | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refreshStatus = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [h, r] = await Promise.all([fetchMcpHealth(), fetchMcpReady()])
      setHealth(h)
      setReady(r)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Status check failed')
      setHealth(null)
      setReady(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refreshStatus()
  }, [refreshStatus])

  return (
    <div className="relative mx-auto min-h-screen max-w-6xl px-5 pb-16 pt-8 md:px-8 md:pt-12">
      <header className="animate-rise">
        <nav className="mb-10 flex items-center justify-between gap-4">
          <p className="font-display text-lg font-semibold tracking-tight text-ink md:text-xl">
            Groww Pulse
          </p>
          <a
            href="https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN"
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-ink-soft transition hover:text-leaf"
          >
            Play Store reviews ↗
          </a>
        </nav>

        <div className="max-w-3xl">
          <p className="text-xs font-semibold tracking-[0.18em] text-leaf uppercase">
            Weekly review intelligence
          </p>
          <h1 className="mt-3 font-display text-4xl leading-[1.05] font-medium text-ink md:text-6xl">
            Groww Pulse
          </h1>
          <p className="mt-4 max-w-xl text-base leading-relaxed text-ink-soft md:text-lg">
            Top themes, verbatim quotes, and action ideas from public Groww Play
            Store reviews — delivered through MCP to Docs and Gmail draft.
          </p>
        </div>

        <div className="mt-8">
          <StatusBar
            health={health}
            ready={ready}
            loading={loading}
            error={error}
            onRefresh={() => void refreshStatus()}
          />
        </div>
      </header>

      <section className="animate-rise-delay-1 mt-12 grid gap-4 rounded-2xl border border-line bg-white/55 p-5 backdrop-blur md:grid-cols-4 md:p-6">
        <Stat label="Week ending" value={pulse.asOf} />
        <Stat label="Lookback" value={`${pulse.lookbackWeeks} weeks`} />
        <Stat label="Top themes" value={String(pulse.themes.length)} />
        <Stat label="Word count" value={String(pulse.wordCount)} />
      </section>

      <section className="animate-rise-delay-2 mt-10">
        <div className="mb-5 flex items-end justify-between gap-4">
          <h2 className="font-display text-2xl font-medium text-ink md:text-3xl">
            Top themes
          </h2>
          <p className="text-sm text-ink-soft">Ranked by prominence</p>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {pulse.themes.map((theme, i) => (
            <ThemeCard key={theme.name} theme={theme} rank={i + 1} />
          ))}
        </div>
      </section>

      <div className="animate-rise-delay-3 mt-10 grid gap-6 lg:grid-cols-2">
        <QuoteList quotes={pulse.quotes} />
        <ActionList actions={pulse.actions} />
      </div>

      <div className="mt-10">
        <PublishPanel pulse={pulse} />
      </div>

      <footer className="mt-14 border-t border-line/70 pt-6 text-sm text-ink-soft">
        <p>
          Frontend for{' '}
          <a
            className="font-medium text-ink underline decoration-leaf/40 underline-offset-4"
            href="https://mcpserver01.vercel.app"
            target="_blank"
            rel="noreferrer"
          >
            mcpserver01.vercel.app
          </a>
          . UI tokens are Stitch-ready under{' '}
          <code className="rounded bg-white/70 px-1.5 py-0.5 text-xs">
            .stitch/
          </code>
          .
        </p>
      </footer>
    </div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs font-semibold tracking-wider text-ink-soft uppercase">
        {label}
      </p>
      <p className="mt-1 font-display text-xl font-medium text-ink md:text-2xl">
        {value}
      </p>
    </div>
  )
}
