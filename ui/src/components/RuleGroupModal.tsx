import { useState, type KeyboardEvent } from 'react'
import { Layers, Plus, Radio, X } from 'lucide-react'
import { CurrencyInput } from './CurrencyInput'
import type { RuleGroup } from '../types'

interface RuleGroupModalProps {
  initial?: RuleGroup | null
  onClose: () => void
  onSave: (rule: RuleGroup) => void
}

function ChipInput({
  label,
  placeholder,
  values,
  onChange,
  tone = 'accent',
}: {
  label: string
  placeholder: string
  values: string[]
  onChange: (next: string[]) => void
  tone?: 'accent' | 'danger'
}) {
  const [draft, setDraft] = useState('')

  function commit(raw: string) {
    const tokens = raw
      .split(',')
      .map((t) => t.trim())
      .filter((t) => t.length > 0 && !values.some((v) => v.toLowerCase() === t.toLowerCase()))
    if (tokens.length > 0) {
      onChange([...values, ...tokens])
    }
    setDraft('')
  }

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault()
      commit(draft)
    } else if (e.key === 'Backspace' && draft === '' && values.length > 0) {
      onChange(values.slice(0, -1))
    }
  }

  return (
    <div className="space-y-1.5">
      <label className="text-xs font-medium text-[var(--text-secondary)]">{label}</label>
      <div className="flex min-h-[42px] flex-wrap items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-2.5 py-2 focus-within:border-[var(--accent)] focus-within:ring-2 focus-within:ring-[var(--accent)]/20">
        {values.map((tag) => (
          <span
            key={tag}
            className={[
              'inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium',
              tone === 'accent'
                ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                : 'bg-red-500/12 text-red-600 dark:text-red-400',
            ].join(' ')}
          >
            {tag}
            <button
              type="button"
              onClick={() => onChange(values.filter((v) => v !== tag))}
              className="cursor-pointer opacity-70 hover:opacity-100"
              aria-label={`Remover ${tag}`}
            >
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={() => draft.trim() && commit(draft)}
          placeholder={values.length === 0 ? placeholder : 'Adicionar...'}
          className="min-w-[120px] flex-1 bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
        />
      </div>
      <p className="text-[11px] text-[var(--text-muted)]">
        Pressione <kbd className="rounded bg-[var(--bg-subtle)] px-1 py-0.5 font-mono">Enter</kbd> ou vírgula para adicionar vários termos.
      </p>
    </div>
  )
}

export function RuleGroupModal({ initial, onClose, onSave }: RuleGroupModalProps) {
  const [category, setCategory] = useState<'group' | 'channel'>(initial?.category ?? 'group')
  const [name, setName] = useState(initial?.name ?? '')
  const [description, setDescription] = useState(initial?.description ?? '')
  const [keywords, setKeywords] = useState<string[]>(initial?.keywords ?? [])
  const [excludeKeywords, setExcludeKeywords] = useState<string[]>(initial?.excludeKeywords ?? [])
  const [matchMode, setMatchMode] = useState<'any' | 'all'>(initial?.matchMode ?? 'any')
  const [minPrice, setMinPrice] = useState<number | null>(initial?.minPrice ?? null)
  const [maxPrice, setMaxPrice] = useState<number | null>(initial?.maxPrice ?? null)

  const isEditing = Boolean(initial)
  const canSave = name.trim().length > 0 && (category === 'channel' || keywords.length > 0)

  function handleSave() {
    if (!canSave) return
    const cleanName =
      category === 'channel' && !name.trim().startsWith('@')
        ? `@${name.trim()}`
        : name.trim()

    onSave({
      id: initial?.id ?? `${category}-${Date.now()}`,
      name: cleanName,
      category,
      description:
        description.trim() ||
        (category === 'group'
          ? `Monitora ofertas contendo: ${keywords.join(', ')}.`
          : 'Monitora novas mensagens publicadas neste canal.'),
      enabled: initial?.enabled ?? true,
      hits: initial?.hits ?? 0,
      keywords: category === 'group' ? keywords : [],
      excludeKeywords: category === 'group' ? excludeKeywords : [],
      matchMode,
      minPrice,
      maxPrice,
    })
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[90vh] w-full max-w-xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[var(--border)] px-6 py-4">
          <div>
            <h2 className="text-base font-semibold">
              {isEditing ? 'Editar regra' : 'Novo grupo de filtros'}
            </h2>
            <p className="text-xs text-[var(--text-muted)]">
              Agrupe palavras-chave, exclusões e faixa de preço para ativar tudo de uma vez.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="cursor-pointer rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {/* Type selector (card style like reference images 1 & 2) */}
          <div className="grid grid-cols-2 gap-3">
            {[
              {
                id: 'group' as const,
                label: 'Grupo de Filtros',
                desc: 'Vários termos, exclusões e preço',
                icon: Layers,
              },
              {
                id: 'channel' as const,
                label: 'Canal Telegram',
                desc: 'Ex: @promohardware',
                icon: Radio,
              },
            ].map((opt) => {
              const active = category === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setCategory(opt.id)}
                  className={[
                    'flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 text-left transition-all',
                    active
                      ? 'border-[var(--accent-border)] bg-[var(--accent-soft)]'
                      : 'border-[var(--border)] bg-[var(--bg-canvas)] hover:border-[var(--border-strong)]',
                  ].join(' ')}
                >
                  <span
                    className={[
                      'mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
                      active
                        ? 'bg-[var(--accent)] text-white'
                        : 'bg-[var(--bg-subtle)] text-[var(--text-muted)]',
                    ].join(' ')}
                  >
                    <opt.icon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <p className="text-sm font-semibold">{opt.label}</p>
                    <p className="text-xs text-[var(--text-muted)]">{opt.desc}</p>
                  </div>
                </button>
              )
            })}
          </div>

          {/* Name & Description */}
          <div className="space-y-3">
            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">
                {category === 'group' ? 'Nome do grupo' : 'Usuário do canal'}
              </span>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={category === 'group' ? 'Ex: Monitor Gamer 4K' : 'Ex: @promohardware'}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
              />
            </label>

            <label className="block space-y-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)]">
                Descrição <span className="font-normal text-[var(--text-muted)]">(opcional)</span>
              </span>
              <input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Ex: Monitora quedas de preço em monitores 300Hz, TCL, HDR ou 4K"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
              />
            </label>
          </div>

          {category === 'group' && (
            <>
              <ChipInput
                label="Palavras-chave do grupo"
                placeholder="300hz, TCL, HDR, 4K..."
                values={keywords}
                onChange={setKeywords}
                tone="accent"
              />

              {/* Match mode */}
              <div className="space-y-1.5">
                <span className="text-xs font-medium text-[var(--text-secondary)]">
                  Regra de combinação
                </span>
                <div className="grid grid-cols-2 gap-2.5">
                  {[
                    { id: 'any' as const, label: 'Qualquer termo (OR)', hint: 'Basta 1 palavra bater' },
                    { id: 'all' as const, label: 'Todos os termos (AND)', hint: 'Exige todos os termos' },
                  ].map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setMatchMode(m.id)}
                      className={[
                        'cursor-pointer rounded-lg border px-3 py-2 text-left transition-all',
                        matchMode === m.id
                          ? 'border-[var(--accent-border)] bg-[var(--accent-soft)]'
                          : 'border-[var(--border)] bg-[var(--bg-canvas)] hover:border-[var(--border-strong)]',
                      ].join(' ')}
                    >
                      <p className="text-xs font-semibold">{m.label}</p>
                      <p className="text-[11px] text-[var(--text-muted)]">{m.hint}</p>
                    </button>
                  ))}
                </div>
              </div>

              <ChipInput
                label="Ignorar mensagens com (exclusões)"
                placeholder="suporte, cabo, película, usado..."
                values={excludeKeywords}
                onChange={setExcludeKeywords}
                tone="danger"
              />

              {/* Price range */}
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Preço mínimo
                  </span>
                  <CurrencyInput value={minPrice} onChange={setMinPrice} placeholder="0,00" />
                </div>
                <div className="space-y-1.5">
                  <span className="text-xs font-medium text-[var(--text-secondary)]">
                    Preço máximo
                  </span>
                  <CurrencyInput value={maxPrice} onChange={setMaxPrice} placeholder="0,00" />
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2.5 border-t border-[var(--border)] bg-[var(--bg-canvas)]/50 px-6 py-3.5">
          <button
            type="button"
            onClick={onClose}
            className="cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] px-4 py-1.5 text-sm font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            Cancelar
          </button>
          <button
            type="button"
            disabled={!canSave}
            onClick={handleSave}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-1.5 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Plus className="h-4 w-4" />
            {isEditing ? 'Salvar alterações' : 'Criar grupo'}
          </button>
        </div>
      </div>
    </div>
  )
}
