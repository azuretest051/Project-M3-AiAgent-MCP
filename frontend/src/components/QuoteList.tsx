type Props = {
  quotes: string[]
}

export function QuoteList({ quotes }: Props) {
  return (
    <section className="rounded-2xl border border-line bg-ink text-paper p-6 md:p-8">
      <h2 className="font-display text-2xl font-medium md:text-3xl">
        What users said
      </h2>
      <p className="mt-2 text-sm text-mist/80">
        Verbatim quotes from scrubbed public reviews — identity-free.
      </p>
      <ul className="mt-6 space-y-5">
        {quotes.map((quote, i) => (
          <li key={i} className="relative pl-5">
            <span
              className="absolute top-0 left-0 font-display text-3xl leading-none text-leaf-bright/80"
              aria-hidden
            >
              “
            </span>
            <p className="text-[15px] leading-relaxed text-mist/95">{quote}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
