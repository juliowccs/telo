export function formatBRL(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return value.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
}

export function discountPercent(price: number | null, oldPrice: number | null): number | null {
  if (price === null || oldPrice === null || oldPrice <= price) return null
  return Math.round(((oldPrice - price) / oldPrice) * 100)
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return '—'
  const raw = value.trim()
  const match = raw.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/)
  if (!match) return raw

  const [, year, month, day, hour, minute] = match
  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  const yesterdayDate = new Date(now)
  yesterdayDate.setDate(now.getDate() - 1)
  const yesterday = `${yesterdayDate.getFullYear()}-${String(yesterdayDate.getMonth() + 1).padStart(2, '0')}-${String(yesterdayDate.getDate()).padStart(2, '0')}`
  const datePart = `${year}-${month}-${day}`

  if (datePart === today) return `Hoje às ${hour}:${minute}`
  if (datePart === yesterday) return `Ontem às ${hour}:${minute}`
  return `${day}/${month}/${year} às ${hour}:${minute}`
}

export function formatShortDate(value: string | null | undefined): string {
  if (!value) return '—'
  const match = value.trim().match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!match) return value
  return `${match[3]}/${match[2]}`
}
