import { useEffect, useState } from 'react'
import { ArrowLeft, ExternalLink, TrendingDown } from 'lucide-react'
import { formatBRL, formatShortDate } from '../utils'
import type { PromoItem } from '../types'

interface PricePoint {
  date: string
  price: number
  channel: string
  similarity: number
  url: string
}

interface ProductDetailViewProps {
  promo: PromoItem
  onBack: () => void
}

function buildFallbackHistory(promo: PromoItem): PricePoint[] {
  return [
    {
      date: promo.timestamp ? promo.timestamp.slice(0, 10) : 'Hoje',
      price: promo.price ?? 0,
      channel: promo.channel,
      similarity: 100,
      url: promo.url,
    },
  ]
}

export function ProductDetailView({ promo, onBack }: ProductDetailViewProps) {
  const [history, setHistory] = useState<PricePoint[]>(() => buildFallbackHistory(promo))

  useEffect(() => {
    let active = true
    setHistory(buildFallbackHistory(promo))
    fetch(`/api/promos/history?promo_id=${promo.id}`)
      .then((res) => (res.ok ? res.json() : []))
      .then((rows) => {
        if (!active) return
        if (Array.isArray(rows) && rows.length > 0) {
          setHistory(rows)
        }
      })
      .catch(() => {
        // Keep single-point fallback from the selected promo
      })
    return () => {
      active = false
    }
  }, [promo.id])
  const prices = history.map((h) => h.price)
  const currentPrice = promo.price ?? 0
  const minPrice = Math.min(...prices)
  const maxPrice = Math.max(...prices)
  const avgPrice = prices.reduce((acc, v) => acc + v, 0) / prices.length
  const vsAvgPct = avgPrice > 0 ? Math.round(((avgPrice - currentPrice) / avgPrice) * 100) : 0
  const isLowest = currentPrice <= minPrice

  // SVG chart coordinates
  const width = 640
  const height = 210
  const padX = 42
  const padY = 24
  const plotW = width - padX * 2
  const plotH = height - padY * 2
  const yMin = minPrice * 0.92
  const yMax = maxPrice * 1.05
  const yRange = Math.max(yMax - yMin, 1)

  const coords = history.map((h, i) => {
    const x = padX + (i / Math.max(history.length - 1, 1)) * plotW
    const y = padY + (1 - (h.price - yMin) / yRange) * plotH
    return { x, y, ...h }
  })

  const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x} ${c.y}`).join(' ')
  const areaPath = `${linePath} L ${coords[coords.length - 1].x} ${height - padY} L ${coords[0].x} ${height - padY} Z`
  const avgY = padY + (1 - (avgPrice - yMin) / yRange) * plotH

  return (
    <div className="space-y-6">
      {/* Back + Header */}
      <div className="space-y-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex cursor-pointer items-center gap-1.5 text-sm font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
        >
          <ArrowLeft className="h-4 w-4" />
          Voltar para promoções
        </button>

        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-md bg-[var(--accent-soft)] px-2 py-0.5 text-xs font-medium text-[var(--accent)]">
                {promo.keyword}
              </span>
              {isLowest && (
                <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/12 px-2 py-0.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                  <TrendingDown className="h-3.5 w-3.5" />
                  Menor preço histórico
                </span>
              )}
              {vsAvgPct > 0 && (
                <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-xs font-medium text-[var(--text-secondary)] tabular-nums">
                  {vsAvgPct}% abaixo da média
                </span>
              )}
            </div>
            <h1 className="text-2xl font-semibold tracking-tight">{promo.title}</h1>
            <p className="text-xs text-[var(--text-muted)]">
              Agrupamento simulado (rapidfuzz) · {history.length} aparições encontradas em canais monitorados
            </p>
          </div>

          <a
            href={promo.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)]"
          >
            Abrir oferta atual
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>

      {/* Unified telemetry strip */}
      <div className="grid grid-cols-2 divide-y divide-[var(--border)] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] sm:grid-cols-4 sm:divide-x sm:divide-y-0">
        {[
          { label: 'ATUAL', value: formatBRL(currentPrice), meta: promo.channel, dot: 'bg-[var(--accent)]' },
          { label: 'MENOR', value: formatBRL(minPrice), meta: 'mínimo registrado', dot: 'bg-emerald-500' },
          { label: 'MÉDIA', value: formatBRL(avgPrice), meta: `${history.length} registros`, dot: 'bg-zinc-400' },
          { label: 'MAIOR', value: formatBRL(maxPrice), meta: 'pico registrado', dot: 'bg-[var(--danger)]' },
        ].map((s) => (
          <div key={s.label} className="p-4">
            <div className="flex items-center gap-2">
              <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
              <span className="text-[11px] font-medium tracking-wide text-[var(--text-muted)]">
                {s.label}
              </span>
            </div>
            <p className="mt-2.5 text-xl font-semibold tracking-tight tabular-nums">{s.value}</p>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{s.meta}</p>
          </div>
        ))}
      </div>

      {/* Price History SVG Chart */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold">Histórico de preço</h2>
            <p className="text-xs text-[var(--text-muted)]">
              Linha tracejada indica a média histórica ({formatBRL(avgPrice)})
            </p>
          </div>
        </div>

        <svg viewBox={`0 0 ${width} ${height}`} className="h-52 w-full overflow-visible">
          <defs>
            <linearGradient id="teloPriceGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.22" />
              <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
            </linearGradient>
          </defs>

          {/* Average reference line */}
          <line
            x1={padX}
            y1={avgY}
            x2={width - padX}
            y2={avgY}
            stroke="var(--border-strong)"
            strokeWidth="1"
            strokeDasharray="4 4"
          />

          {/* Area & Line */}
          <path d={areaPath} fill="url(#teloPriceGrad)" />
          <path
            d={linePath}
            fill="none"
            stroke="var(--accent)"
            strokeWidth="2.5"
            strokeLinejoin="round"
            strokeLinecap="round"
          />

          {/* Data points + labels */}
          {coords.map((c, i) => (
            <g key={i}>
              <circle
                cx={c.x}
                cy={c.y}
                r={i === coords.length - 1 ? 5 : 4}
                fill="var(--bg-surface)"
                stroke="var(--accent)"
                strokeWidth="2.5"
              />
              <text
                x={c.x}
                y={c.y - 12}
                textAnchor="middle"
                fill="var(--text-primary)"
                fontSize="11"
                fontWeight="600"
              >
                {formatBRL(c.price)}
              </text>
              <text
                x={c.x}
                y={height - 4}
                textAnchor="middle"
                fill="var(--text-muted)"
                fontSize="11"
              >
                {formatShortDate(c.date)}
              </text>
            </g>
          ))}
        </svg>
      </div>

      {/* Matched appearances */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold">Aparições agrupadas</h2>
        <div className="divide-y divide-[var(--border)] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-surface)]">
          {[...history].reverse().map((item, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between gap-4 px-5 py-3 text-sm transition-colors hover:bg-[var(--bg-surface-hover)]"
            >
              <div className="flex items-center gap-3">
                <span className="w-12 text-xs text-[var(--text-muted)] tabular-nums">{formatShortDate(item.date)}</span>
                <span className="font-medium">{item.channel}</span>
                <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-xs text-[var(--text-secondary)] tabular-nums">
                  {item.similarity}% similar
                </span>
              </div>
              <div className="flex items-center gap-4">
                <span className="font-semibold tabular-nums">{formatBRL(item.price)}</span>
                <a
                  href={item.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-[var(--text-muted)] transition-colors hover:text-[var(--accent)]"
                  title="Abrir mensagem"
                >
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
