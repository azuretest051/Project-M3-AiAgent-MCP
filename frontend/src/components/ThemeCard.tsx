import type { Theme } from '../data/samplePulse'

type Props = {
  theme: Theme
  rank: number
}

export function ThemeCard({ theme, rank }: Props) {
  return (
    <article className="group relative overflow-hidden rounded-2xl border border-line bg-white/70 p-5 shadow-[0_1px_0_rgba(12,31,23,0.04)] backdrop-blur transition hover:-translate-y-0.5 hover:border-leaf/40 hover:shadow-md">
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold tracking-[0.14em] text-leaf uppercase">
            Theme {rank}
          </p>
          <h3 className="mt-1 font-display text-2xl font-medium text-ink">
            {theme.name}
          </h3>
        </div>
        <div className="rounded-xl bg-mist px-3 py-2 text-right">
          <p className="font-display text-xl font-semibold text-leaf">
            {theme.avgRating.toFixed(1)}★
          </p>
          <p className="text-[11px] text-ink-soft">avg rating</p>
        </div>
      </div>
      <p className="text-sm leading-relaxed text-ink-soft">{theme.summary}</p>
      <div className="mt-4 flex gap-4 text-xs font-medium text-ink-soft">
        <span>{theme.count} reviews</span>
        <span>prominence {theme.prominence.toFixed(1)}</span>
      </div>
      <div
        className="pointer-events-none absolute -right-6 -bottom-8 size-28 rounded-full bg-leaf/5 transition group-hover:bg-leaf/10"
        aria-hidden
      />
    </article>
  )
}
