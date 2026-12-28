interface PillOption<T extends string> {
  value: T
  label: string
  count?: number
}

interface PillFilterProps<T extends string> {
  options: PillOption<T>[]
  value: T
  onChange: (value: T) => void
}

export function PillFilter<T extends string>({
  options,
  value,
  onChange,
}: PillFilterProps<T>) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            key={option.value}
            type="button"
            onClick={() => onChange(option.value)}
            className={[
              'inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm font-medium transition-all duration-150',
              active
                ? 'border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]'
                : 'border-[var(--border)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]',
            ].join(' ')}
          >
            <span>{option.label}</span>
            {option.count !== undefined && (
              <span
                className={[
                  'rounded-md px-1.5 py-0.5 text-xs',
                  active
                    ? 'bg-[var(--accent)]/15 text-[var(--accent)]'
                    : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]',
                ].join(' ')}
              >
                {option.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
