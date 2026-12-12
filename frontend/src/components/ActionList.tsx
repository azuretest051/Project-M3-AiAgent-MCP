type Props = {
  actions: string[]
}

export function ActionList({ actions }: Props) {
  return (
    <section className="rounded-2xl border border-line bg-white/75 p-6 backdrop-blur md:p-8">
      <h2 className="font-display text-2xl font-medium text-ink md:text-3xl">
        Action ideas
      </h2>
      <p className="mt-2 text-sm text-ink-soft">
        Theme-grounded next steps for Product and Support.
      </p>
      <ol className="mt-6 space-y-4">
        {actions.map((action, i) => (
          <li key={i} className="flex gap-4">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-leaf text-sm font-semibold text-white">
              {i + 1}
            </span>
            <p className="pt-1 text-[15px] leading-relaxed text-ink-soft">
              {action}
            </p>
          </li>
        ))}
      </ol>
    </section>
  )
}
