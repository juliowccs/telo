interface CurrencyInputProps {
  value: number | null
  onChange: (value: number | null) => void
  placeholder?: string
}

function formatCents(cents: number): string {
  return (cents / 100).toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

export function CurrencyInput({
  value,
  onChange,
  placeholder = '0,00',
}: CurrencyInputProps) {
  const display = value === null || value === 0 ? '' : formatCents(Math.round(value * 100))

  function handleChange(raw: string) {
    const digits = raw.replace(/\D/g, '')
    if (!digits) {
      onChange(null)
      return
    }
    const cents = parseInt(digits, 10)
    onChange(cents === 0 ? null : cents / 100)
  }

  return (
    <div className="flex items-center rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 focus-within:border-[var(--accent)] focus-within:ring-2 focus-within:ring-[var(--accent)]/20">
      <span className="mr-1.5 select-none text-sm text-[var(--text-muted)]">R$</span>
      <input
        type="text"
        inputMode="numeric"
        value={display}
        onChange={(e) => handleChange(e.target.value)}
        placeholder={placeholder}
        className="w-full bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none tabular-nums"
      />
    </div>
  )
}
