import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  Bell,
  Check,
  ChevronRight,
  ExternalLink,
  Eye,
  EyeOff,
  HelpCircle,
  Home,
  Layers,
  Moon,
  Palette,
  Pencil,
  Play,
  Plus,
  Radio,
  Search,
  Settings,
  SlidersHorizontal,
  Square,
  Sun,
  Tag,
  Terminal,
  Trash2,
  X,
} from 'lucide-react'
import { CurrencyInput } from './components/CurrencyInput'
import { OnboardingModal, type TutorialStep } from './components/OnboardingModal'
import { PillFilter } from './components/PillFilter'
import { ProductDetailView } from './components/ProductDetailView'
import { RuleGroupModal } from './components/RuleGroupModal'
import { Toggle } from './components/Toggle'
import { discountPercent, formatBRL, formatTimestamp } from './utils'
import type { AppSettings, LogEntry, NavTab, PromoItem, RuleGroup } from './types'

const EMPTY_SETTINGS: AppSettings = {
  apiId: '',
  apiHash: '',
  ntfyTopic: '',
  ntfyServer: 'https://ntfy.sh',
  telegramFolder: '',
  allowedChats: '',
  checkIntervalSec: 15,
  autoStart: false,
  minimizeToTray: true,
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof Home }[] = [
  { id: 'dashboard', label: 'Início', icon: Home },
  { id: 'promos', label: 'Promoções', icon: Tag },
  { id: 'rules', label: 'Regras e Filtros', icon: SlidersHorizontal },
  { id: 'logs', label: 'Logs', icon: Terminal },
  { id: 'settings', label: 'Configurações', icon: Settings },
]

type PaletteId = 'telo' | 'telegram' | 'emerald' | 'amber' | 'rose' | 'violet'

const PALETTES: { id: PaletteId; label: string; swatch: string; bgDark: string; bgLight: string }[] = [
  { id: 'telo', label: 'Telo', swatch: '#5E6AD2', bgDark: '#0B0C0E', bgLight: '#F7F8F9' },
  { id: 'telegram', label: 'Telegram', swatch: '#27A7E8', bgDark: '#0A0F14', bgLight: '#F3F8FC' },
  { id: 'emerald', label: 'Emerald', swatch: '#10B981', bgDark: '#080F0C', bgLight: '#F2F8F5' },
  { id: 'amber', label: 'Amber', swatch: '#F59E0B', bgDark: '#0F0C08', bgLight: '#FBF8F3' },
  { id: 'rose', label: 'Rose', swatch: '#F43F5E', bgDark: '#11090C', bgLight: '#FCF4F6' },
  { id: 'violet', label: 'Violet', swatch: '#8B5CF6', bgDark: '#0C0914', bgLight: '#F6F4FB' },
]

function getInitialTheme(): 'light' | 'dark' {
  const saved = localStorage.getItem('tpm-theme')
  if (saved === 'light' || saved === 'dark') return saved
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function getInitialPalette(): PaletteId {
  const saved = localStorage.getItem('tpm-palette') as PaletteId | null
  if (saved && PALETTES.some((p) => p.id === saved)) return saved
  return 'telo'
}

export default function App() {
  const [theme, setTheme] = useState<'light' | 'dark'>(getInitialTheme)
  const [palette, setPalette] = useState<PaletteId>(getInitialPalette)
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [tab, setTab] = useState<NavTab>('dashboard')
  const [running, setRunning] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const [promos, setPromos] = useState<PromoItem[]>([])
  const [rules, setRules] = useState<RuleGroup[]>([])
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [settings, setSettings] = useState<AppSettings>(EMPTY_SETTINGS)

  // Filters
  const [promoFilter, setPromoFilter] = useState<string>('all')
  const [promoChannelFilter, setPromoChannelFilter] = useState<string>('all')
  const [promoSearch, setPromoSearch] = useState('')
  const [showPromoFilters, setShowPromoFilters] = useState(false)
  const [promoDateFilter, setPromoDateFilter] = useState<'all' | 'today'>('all')
  const [promoMinDiscount, setPromoMinDiscount] = useState<number>(0)
  const [promoMinPrice, setPromoMinPrice] = useState<number | null>(null)
  const [promoMaxPrice, setPromoMaxPrice] = useState<number | null>(null)

  const [ruleFilter, setRuleFilter] = useState<'all' | 'enabled' | 'disabled' | 'group' | 'channel'>('all')
  const [logFilter, setLogFilter] = useState<'ALL' | 'INFO' | 'WARN' | 'ERROR'>('ALL')
  const [logSearch, setLogSearch] = useState('')
  const [showApiHash, setShowApiHash] = useState(false)

  // Telegram auth state
  const [tgAuthorized, setTgAuthorized] = useState(false)
  const [tgUser, setTgUser] = useState<string | null>(null)
  const [tgPhone, setTgPhone] = useState('')
  const [tgCode, setTgCode] = useState('')
  const [tgPassword, setTgPassword] = useState('')
  const [tgCodeSent, setTgCodeSent] = useState(false)
  const [tgNeedsPassword, setTgNeedsPassword] = useState(false)
  const [tgBusy, setTgBusy] = useState(false)

  // Update check state
  const [updateMsg, setUpdateMsg] = useState<string | null>(null)
  const [updateUrl, setUpdateUrl] = useState<string | null>(null)

  // Rule group modal
  const [modalOpen, setModalOpen] = useState(false)
  const [editingRule, setEditingRule] = useState<RuleGroup | null>(null)
  const [selectedPromo, setSelectedPromo] = useState<PromoItem | null>(null)

  // Onboarding / tutorials modal
  const [tutorialStep, setTutorialStep] = useState<TutorialStep | null>(() =>
    localStorage.getItem('tpm-onboarding-done') === '1' ? null : 0,
  )

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('tpm-theme', theme)
  }, [theme])

  useEffect(() => {
    document.documentElement.setAttribute('data-palette', palette)
    localStorage.setItem('tpm-palette', palette)
  }, [palette])

  useEffect(() => {
    let active = true

    function mapPromos(rows: unknown): PromoItem[] {
      const todayStr = new Date().toISOString().slice(0, 10)
      return (Array.isArray(rows) ? rows : []).map((row: Record<string, unknown>) => {
        const rawText = String(row.text ?? '')
        const firstLine = rawText.split('\n')[0]?.trim() || 'Promoção'
        const createdAt = String(row.created_at ?? '')
        const isToday = createdAt.startsWith(todayStr)
        return {
          id: Number(row.id),
          title: firstLine.slice(0, 120),
          channel: String(row.chat_title ?? ''),
          price: row.price != null ? Number(row.price) : null,
          oldPrice: null,
          keyword: String(row.matched_keywords ?? '').split(',')[0]?.trim() || '',
          url: String(row.url ?? ''),
          timestamp: formatTimestamp(createdAt),
          isToday,
          notified: true,
        }
      })
    }

    async function pollLive() {
      try {
        const [statusRes, promosRes, logsRes] = await Promise.all([
          fetch('/api/status'),
          fetch('/api/promos?limit=100'),
          fetch('/api/logs'),
        ])
        if (!active) return
        if (statusRes.ok) {
          const status = await statusRes.json()
          setRunning(Boolean(status.monitor_running))
        }
        if (promosRes.ok) {
          setPromos(mapPromos(await promosRes.json()))
        }
        if (logsRes.ok) {
          const logRows = await logsRes.json()
          if (Array.isArray(logRows)) setLogs(logRows)
        }
      } catch {
        // Ignore polling errors in standalone UI dev mode
      }
    }

    async function loadInitialData() {
      try {
        const [statusRes, promosRes, configRes, rulesRes, logsRes, tgRes] = await Promise.all([
          fetch('/api/status'),
          fetch('/api/promos?limit=100'),
          fetch('/api/config'),
          fetch('/api/rules'),
          fetch('/api/logs'),
          fetch('/api/telegram/status'),
        ])
        if (!active) return
        if (statusRes.ok) {
          const status = await statusRes.json()
          setRunning(Boolean(status.monitor_running))
        }
        if (promosRes.ok) {
          setPromos(mapPromos(await promosRes.json()))
        }
        if (configRes.ok) {
          const cfg = await configRes.json()
          setSettings((prev) => ({
            ...prev,
            apiId: cfg.TELEGRAM_API_ID ?? '',
            apiHash: cfg.TELEGRAM_API_HASH ?? '',
            ntfyTopic: cfg.NTFY_TOPIC ?? '',
            ntfyServer: cfg.NTFY_SERVER || 'https://ntfy.sh',
            telegramFolder: cfg.TELEGRAM_FOLDER ?? '',
            allowedChats: cfg.ALLOWED_CHATS ?? '',
            autoStart: cfg.AUTO_START === 'true',
            minimizeToTray: cfg.MINIMIZE_TO_TRAY !== 'false',
          }))
        }
        if (rulesRes.ok) {
          const loadedRules = await rulesRes.json()
          if (Array.isArray(loadedRules)) setRules(loadedRules)
        }
        if (logsRes.ok) {
          const logRows = await logsRes.json()
          if (Array.isArray(logRows)) setLogs(logRows)
        }
        if (tgRes.ok) {
          const tg = await tgRes.json()
          setTgAuthorized(Boolean(tg.authorized))
          setTgUser(tg.user ?? null)
        }
      } catch {
        // Ignore fetch errors in standalone UI dev mode
      }
    }

    loadInitialData()
    const timer = window.setInterval(pollLive, 5000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [])

  function notify(msg: string) {
    setToast(msg)
    window.setTimeout(() => setToast(null), 2600)
  }

  async function toggleMonitor() {
    const next = !running
    try {
      const endpoint = next ? '/api/monitor/start' : '/api/monitor/stop'
      const res = await fetch(endpoint, { method: 'POST' })
      if (!res.ok) throw new Error('Falha ao alterar estado do monitor')
      setRunning(next)
      const time = new Date().toLocaleTimeString('pt-BR')
      setLogs((prev) => [
        {
          id: Date.now(),
          time,
          level: 'INFO',
          message: next ? 'Monitor iniciado pelo painel.' : 'Monitor pausado pelo usuário.',
        },
        ...prev,
      ])
      notify(next ? 'Monitor iniciado' : 'Monitor parado')
    } catch {
      notify('Erro ao comunicar com o backend')
    }
  }

  async function saveSettings() {
    try {
      const res = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          TELEGRAM_API_ID: settings.apiId,
          TELEGRAM_API_HASH: settings.apiHash,
          NTFY_TOPIC: settings.ntfyTopic,
          NTFY_SERVER: settings.ntfyServer,
          TELEGRAM_FOLDER: settings.telegramFolder,
          ALLOWED_CHATS: settings.allowedChats,
          AUTO_START: String(settings.autoStart),
          MINIMIZE_TO_TRAY: String(settings.minimizeToTray),
        }),
      })
      if (!res.ok) throw new Error('Falha ao salvar')
      notify('Configurações salvas')
    } catch {
      notify('Erro ao salvar configurações')
    }
  }

  async function testNtfy() {
    const topic = settings.ntfyTopic.trim()
    if (!topic) {
      notify('Informe o tópico ntfy antes de testar')
      return
    }
    const time = new Date().toLocaleTimeString('pt-BR')
    try {
      const res = await fetch('/api/ntfy/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          topic,
          server: settings.ntfyServer.trim(),
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        throw new Error(data.error || `HTTP ${res.status}`)
      }
      setLogs((prev) => [
        {
          id: Date.now(),
          time,
          level: 'INFO',
          message: `Ping de teste enviado para ntfy (${topic})`,
        },
        ...prev,
      ])
      notify('Notificação de teste enviada via ntfy')
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erro desconhecido'
      setLogs((prev) => [
        {
          id: Date.now(),
          time,
          level: 'ERROR',
          message: `Falha ao testar ntfy (${topic}): ${msg}`,
        },
        ...prev,
      ])
      notify(`Falha ao testar ntfy: ${msg}`)
    }
  }

  async function persistRules(next: RuleGroup[]) {
    setRules(next)
    try {
      const res = await fetch('/api/rules', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(next),
      })
      if (!res.ok) throw new Error('Falha ao salvar regras')
    } catch {
      notify('Erro ao salvar regras no backend')
    }
  }

  function toggleRule(id: string) {
    const next = rules.map((r) => (r.id === id ? { ...r, enabled: !r.enabled } : r))
    void persistRules(next)
  }

  function saveRule(rule: RuleGroup) {
    const exists = rules.some((r) => r.id === rule.id)
    const next = exists ? rules.map((r) => (r.id === rule.id ? rule : r)) : [rule, ...rules]
    void persistRules(next)
    setModalOpen(false)
    setEditingRule(null)
    notify(`"${rule.name}" salvo`)
  }

  async function sendTelegramCode() {
    if (!tgPhone.trim()) {
      notify('Informe o telefone com DDI (ex.: +5511999999999)')
      return
    }
    setTgBusy(true)
    try {
      const res = await fetch('/api/telegram/send-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: tgPhone.trim() }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      setTgCodeSent(true)
      setTgNeedsPassword(false)
      notify('Código enviado no Telegram')
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Erro ao enviar código')
    } finally {
      setTgBusy(false)
    }
  }

  async function signInTelegram() {
    setTgBusy(true)
    try {
      const res = await fetch('/api/telegram/sign-in', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          phone: tgPhone.trim(),
          code: tgCode.trim(),
          password: tgPassword || undefined,
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      if (data.needs_password) {
        setTgNeedsPassword(true)
        notify('Conta protegida por 2FA: informe a senha')
        return
      }
      setTgAuthorized(true)
      setTgUser(data.user ?? 'Conectado')
      setTgCodeSent(false)
      setTgNeedsPassword(false)
      setTgCode('')
      setTgPassword('')
      notify(`Telegram conectado (${data.user ?? 'OK'})`)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Erro ao autenticar no Telegram')
    } finally {
      setTgBusy(false)
    }
  }

  async function testTelegramConnection() {
    setTgBusy(true)
    try {
      const res = await fetch('/api/telegram/test', { method: 'POST' })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      const folderMsg = data.folder
        ? ` · pasta "${data.folder}" (${data.folder_chats} chats)`
        : ''
      notify(`OK: ${data.user} (${data.dialogs_count} chats${folderMsg})`)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Erro ao testar conexão')
    } finally {
      setTgBusy(false)
    }
  }

  async function logoutTelegram() {
    setTgBusy(true)
    try {
      const res = await fetch('/api/telegram/logout', { method: 'POST' })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      setTgAuthorized(false)
      setTgUser(null)
      setTgCodeSent(false)
      setTgNeedsPassword(false)
      setRunning(false)
      notify('Sessão do Telegram desconectada')
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Erro ao desconectar')
    } finally {
      setTgBusy(false)
    }
  }

  async function handleImportBackup(file: File | undefined) {
    if (!file) return
    try {
      const buf = await file.arrayBuffer()
      const res = await fetch('/api/backup/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/zip' },
        body: buf,
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      notify('Backup restaurado! Recarregando...')
      window.setTimeout(() => window.location.reload(), 800)
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Erro ao importar backup')
    }
  }

  async function handleCheckUpdate() {
    setUpdateMsg('Verificando...')
    setUpdateUrl(null)
    try {
      const res = await fetch('/api/update')
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`)
      if (data.has_update) {
        setUpdateMsg(`Nova versão disponível: v${data.latest_version} (atual: v${data.current_version})`)
        setUpdateUrl(data.download_url || data.release_url || null)
      } else {
        setUpdateMsg(`Você está na versão mais recente (v${data.current_version}).`)
      }
    } catch (err) {
      setUpdateMsg(err instanceof Error ? `Erro: ${err.message}` : 'Erro ao verificar atualização')
    }
  }

  const activeGroups = rules.filter((r) => r.enabled).length
  const promosToday = promos.filter((p) => p.isToday).length

  const advancedFilterCount =
    (promoDateFilter !== 'all' ? 1 : 0) +
    (promoMinDiscount > 0 ? 1 : 0) +
    (promoMinPrice !== null ? 1 : 0) +
    (promoMaxPrice !== null ? 1 : 0)

  const filteredPromos = useMemo(() => {
    const q = promoSearch.trim().toLowerCase()
    return promos.filter((p) => {
      if (promoFilter === 'today' && !p.isToday) return false
      if (promoFilter === 'discount' && discountPercent(p.price, p.oldPrice) === null) return false
      if (promoFilter !== 'all' && promoFilter !== 'today' && promoFilter !== 'discount') {
        if (p.keyword.toLowerCase() !== promoFilter.toLowerCase()) return false
      }
      if (promoChannelFilter !== 'all' && p.channel !== promoChannelFilter) return false
      if (promoDateFilter === 'today' && !p.isToday) return false
      const pct = discountPercent(p.price, p.oldPrice) ?? 0
      if (promoMinDiscount > 0 && pct < promoMinDiscount) return false
      if (promoMinPrice !== null && (p.price === null || p.price < promoMinPrice)) return false
      if (promoMaxPrice !== null && (p.price === null || p.price > promoMaxPrice)) return false
      if (q && !`${p.title} ${p.channel} ${p.keyword}`.toLowerCase().includes(q)) return false
      return true
    })
  }, [promos, promoFilter, promoChannelFilter, promoSearch, promoDateFilter, promoMinDiscount, promoMinPrice, promoMaxPrice])

  const filteredRules = useMemo(() => {
    return rules.filter((r) => {
      if (ruleFilter === 'enabled') return r.enabled
      if (ruleFilter === 'disabled') return !r.enabled
      if (ruleFilter === 'group') return r.category === 'group'
      if (ruleFilter === 'channel') return r.category === 'channel'
      return true
    })
  }, [rules, ruleFilter])

  const filteredLogs = useMemo(() => {
    const q = logSearch.trim().toLowerCase()
    return logs.filter((l) => {
      if (logFilter !== 'ALL' && l.level !== logFilter) return false
      if (q && !`${l.time} ${l.level} ${l.message}`.toLowerCase().includes(q)) return false
      return true
    })
  }, [logs, logFilter, logSearch])

  const currentNav = NAV_ITEMS.find((n) => n.id === tab)!

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Left Icon Rail */}
      <aside className="flex w-16 shrink-0 flex-col items-center justify-between border-r border-[var(--border)] bg-[var(--bg-rail)] py-4">
        <div className="flex flex-col items-center gap-3">
          {/* Official Telo Brand Mark */}
          <div className="mb-2" title="Telo">
            <svg
              width="38"
              height="38"
              viewBox="0 0 64 64"
              xmlns="http://www.w3.org/2000/svg"
              className="block shrink-0"
            >
              <rect
                x="1"
                y="1"
                width="62"
                height="62"
                rx="16"
                fill="#0B0C0E"
                stroke="#23252A"
                strokeWidth="1.5"
              />
              <circle cx="32" cy="32" r="18" fill="none" stroke="#F7F8F8" strokeWidth="3" />
              <path d="M18 39L39 18" fill="none" stroke="#5E6AD2" strokeWidth="4" strokeLinecap="round" />
              <path
                d="M23 44L44 23"
                fill="none"
                stroke="#5E6AD2"
                strokeWidth="3"
                strokeLinecap="round"
                opacity="0.6"
              />
              <circle cx="43" cy="21" r="3" fill="#F7F8F8" />
            </svg>
          </div>

          {/* Nav Icons */}
          <nav className="flex flex-col items-center gap-1.5">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
              const active = tab === id
              return (
                <button
                  key={id}
                  type="button"
                  title={label}
                  onClick={() => {
                    setSelectedPromo(null)
                    setTab(id)
                  }}
                  className={[
                    'flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl transition-all duration-150',
                    active
                      ? 'bg-[var(--accent-soft)] text-[var(--accent)] ring-1 ring-[var(--accent-border)]'
                      : 'text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]',
                  ].join(' ')}
                >
                  <Icon className="h-5 w-5" strokeWidth={active ? 2.2 : 1.8} />
                </button>
              )
            })}
          </nav>
        </div>

        {/* Bottom Palette Picker + Theme Toggle */}
        <div className="relative flex flex-col items-center gap-1.5">
          <button
            type="button"
            title="Escolher paleta de cores"
            onClick={() => setPaletteOpen((v) => !v)}
            className={[
              'flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl transition-colors',
              paletteOpen
                ? 'bg-[var(--accent-soft)] text-[var(--accent)] ring-1 ring-[var(--accent-border)]'
                : 'text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]',
            ].join(' ')}
          >
            <Palette className="h-5 w-5" />
          </button>

          {paletteOpen && (
            <div className="absolute bottom-12 left-14 z-50 w-52 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-2 shadow-xl">
              <div className="px-2 py-1.5 text-[11px] font-medium tracking-wide text-[var(--text-muted)]">
                Paleta de cores
              </div>
              <div className="space-y-0.5">
                {PALETTES.map((p) => {
                  const active = palette === p.id
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => {
                        setPalette(p.id)
                        setPaletteOpen(false)
                      }}
                      className={[
                        'flex w-full cursor-pointer items-center justify-between rounded-lg px-2.5 py-1.5 text-sm transition-colors',
                        active
                          ? 'bg-[var(--accent-soft)] font-medium text-[var(--accent)]'
                          : 'text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]',
                      ].join(' ')}
                    >
                      <span className="flex items-center gap-2.5">
                        <span
                          className="h-3.5 w-3.5 rounded-full ring-1 ring-black/15"
                          style={{ backgroundColor: p.swatch }}
                        />
                        {p.label}
                      </span>
                      {active && <Check className="h-3.5 w-3.5" />}
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          <button
            type="button"
            title="Tutorial e guias"
            onClick={() => setTutorialStep(0)}
            className="flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            <HelpCircle className="h-5 w-5" />
          </button>

          <button
            type="button"
            title={theme === 'dark' ? 'Mudar para tema claro' : 'Mudar para tema escuro'}
            onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
            className="flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            {theme === 'dark' ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-[var(--border)] bg-[var(--bg-surface)] px-6">
          <div className="flex items-center gap-2 text-sm">
            <span className="font-semibold tracking-tight text-[var(--text-primary)]">Telo</span>
            <ChevronRight className="h-4 w-4 text-[var(--text-muted)]" />
            <span className="font-medium text-[var(--text-secondary)]">{currentNav.label}</span>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Live status badge */}
            <div className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--bg-subtle)] px-3 py-1.5 text-xs font-medium">
              <span
                className={[
                  'h-2 w-2 rounded-full',
                  running ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.65)]' : 'bg-zinc-400',
                ].join(' ')}
              />
              <span className="text-[var(--text-secondary)]">
                {running ? 'Monitorando' : 'Parado'}
              </span>
            </div>

            <button
              type="button"
              onClick={testNtfy}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] px-3 py-1.5 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-surface-hover)]"
            >
              <Bell className="h-4 w-4 text-[var(--text-muted)]" />
              Testar ntfy
            </button>

            <button
              type="button"
              onClick={toggleMonitor}
              className={[
                'inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium text-white shadow-sm transition-colors',
                running
                  ? 'bg-zinc-700 hover:bg-zinc-800 dark:bg-zinc-600 dark:hover:bg-zinc-500'
                  : 'bg-[var(--accent)] hover:bg-[var(--accent-hover)]',
              ].join(' ')}
            >
              {running ? (
                <>
                  <Square className="h-3.5 w-3.5 fill-current" />
                  Parar
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5 fill-current" />
                  Iniciar
                </>
              )}
            </button>
          </div>
        </header>

        {/* Scrollable Screen Container */}
        <main className="flex-1 overflow-y-auto p-6">
          <div className="mx-auto max-w-5xl space-y-6">
            {/* PRODUCT DETAIL VIEW (when a promo is clicked) */}
            {selectedPromo ? (
              <ProductDetailView promo={selectedPromo} onBack={() => setSelectedPromo(null)} />
            ) : (
              <>
            {/* 1. DASHBOARD */}
            {tab === 'dashboard' && (
              <>
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Visão geral</h1>
                  <p className="mt-1 text-sm text-[var(--text-muted)]">
                    Resumo em tempo real dos canais monitorados e ofertas capturadas.
                  </p>
                </div>

                {/* Unified Linear-style telemetry strip */}
                <div className="grid grid-cols-2 divide-y divide-[var(--border)] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] sm:grid-cols-4 sm:divide-x sm:divide-y-0">
                  {[
                    {
                      label: 'HOJE',
                      value: String(promosToday).padStart(2, '0'),
                      meta: 'promoções capturadas hoje',
                      dot: 'bg-[var(--accent)]',
                    },
                    {
                      label: 'HISTÓRICO',
                      value: String(promos.length).padStart(2, '0'),
                      meta: 'total salvo no banco',
                      dot: 'bg-zinc-400',
                    },
                    {
                      label: 'GRUPOS ATIVOS',
                      value: String(activeGroups).padStart(2, '0'),
                      meta: `${rules.length} cadastrados`,
                      dot: activeGroups > 0 ? 'bg-emerald-500' : 'bg-zinc-500',
                    },
                    {
                      label: 'ALERTAS NTFY',
                      value: String(promos.filter((p) => p.notified).length).padStart(2, '0'),
                      meta: 'notificações enviadas',
                      dot: 'bg-[var(--accent)]',
                    },
                  ].map((stat) => (
                    <div
                      key={stat.label}
                      className="group relative flex flex-col justify-between p-5 transition-colors hover:bg-[var(--bg-surface-hover)]"
                    >
                      <div className="flex items-center gap-2">
                        <span className={`h-1.5 w-1.5 rounded-full ${stat.dot}`} />
                        <span className="text-[11px] font-medium tracking-wide text-[var(--text-muted)]">
                          {stat.label}
                        </span>
                      </div>
                      <p className="mt-4 text-3xl font-semibold tracking-tight text-[var(--text-primary)] tabular-nums">
                        {stat.value}
                      </p>
                      <p className="mt-1 text-xs text-[var(--text-secondary)]">{stat.meta}</p>
                    </div>
                  ))}
                </div>

                <section className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-semibold">Promoções recentes</h2>
                    <button
                      type="button"
                      onClick={() => setTab('promos')}
                      className="cursor-pointer text-sm font-medium text-[var(--accent)] hover:underline"
                    >
                      Ver todas
                    </button>
                  </div>
                  <div className="divide-y divide-[var(--border)] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xs">
                    {promos.slice(0, 4).map((p) => {
                      const pct = discountPercent(p.price, p.oldPrice)
                      return (
                        <div
                          key={p.id}
                          onClick={() => setSelectedPromo(p)}
                          className="flex cursor-pointer items-center justify-between gap-4 px-5 py-3.5 transition-colors hover:bg-[var(--bg-surface-hover)]"
                        >
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium">{p.title}</p>
                            <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                              {p.channel} · {p.timestamp}
                            </p>
                          </div>
                          <div className="flex shrink-0 items-center gap-3">
                            {pct !== null && (
                              <span className="rounded-md bg-emerald-500/12 px-2 py-0.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                                -{pct}%
                              </span>
                            )}
                            <span className="text-sm font-semibold tabular-nums">{formatBRL(p.price)}</span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </section>
              </>
            )}

            {/* 2. PROMOÇÕES */}
            {tab === 'promos' && (
              <>
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">
                    Promoções <span className="text-base font-normal text-[var(--text-muted)]">({filteredPromos.length})</span>
                  </h1>
                  <p className="mt-1 text-sm text-[var(--text-muted)]">
                    Filtre ofertas capturadas por data, desconto ou palavra-chave.
                  </p>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <PillFilter
                    value={promoFilter}
                    onChange={setPromoFilter}
                    options={[
                      { value: 'all', label: 'Todos', count: promos.length },
                      { value: 'today', label: 'Hoje', count: promosToday },
                      { value: 'discount', label: 'Com desconto' },
                      ...Array.from(
                        new Set(promos.map((p) => p.keyword.trim()).filter(Boolean)),
                      )
                        .slice(0, 6)
                        .map((kw) => ({ value: kw, label: kw })),
                    ]}
                  />

                  <div className="flex items-center gap-2">
                    <select
                      value={promoChannelFilter}
                      onChange={(e) => setPromoChannelFilter(e.target.value)}
                      className="h-9 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] px-2.5 text-sm text-[var(--text-primary)] outline-none focus:border-[var(--accent)]"
                    >
                      <option value="all">Todos os canais</option>
                      {Array.from(
                        new Set(promos.map((p) => p.channel.trim()).filter(Boolean)),
                      ).map((ch) => (
                        <option key={ch} value={ch}>
                          {ch}
                        </option>
                      ))}
                    </select>
                    <div className="relative w-full sm:w-64">
                      <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
                      <input
                        type="text"
                        value={promoSearch}
                        onChange={(e) => setPromoSearch(e.target.value)}
                        placeholder="Buscar oferta ou canal..."
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] py-1.5 pr-3 pl-9 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowPromoFilters((v) => !v)}
                      title="Filtros avançados"
                      className={[
                        'relative inline-flex h-[34px] w-[34px] shrink-0 cursor-pointer items-center justify-center rounded-lg border transition-colors',
                        showPromoFilters || advancedFilterCount > 0
                          ? 'border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]'
                          : 'border-[var(--border)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]',
                      ].join(' ')}
                    >
                      <SlidersHorizontal className="h-4 w-4" />
                      {advancedFilterCount > 0 && (
                        <span className="absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--accent)] px-1 text-[10px] font-semibold text-white tabular-nums">
                          {advancedFilterCount}
                        </span>
                      )}
                    </button>
                  </div>
                </div>

                {/* Advanced Filters Panel */}
                {showPromoFilters && (
                  <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <span className="text-[11px] font-medium tracking-wide text-[var(--text-muted)]">
                        Filtros avançados
                      </span>
                      <div className="flex items-center gap-3">
                        {advancedFilterCount > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setPromoDateFilter('all')
                              setPromoMinDiscount(0)
                              setPromoMinPrice(null)
                              setPromoMaxPrice(null)
                            }}
                            className="cursor-pointer text-xs font-medium text-[var(--accent)] hover:underline"
                          >
                            Limpar filtros
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setShowPromoFilters(false)}
                          className="cursor-pointer text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                      <div className="space-y-1.5">
                        <span className="text-xs font-medium text-[var(--text-secondary)]">Período</span>
                        <select
                          value={promoDateFilter}
                          onChange={(e) => setPromoDateFilter(e.target.value as 'all' | 'today')}
                          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
                        >
                          <option value="all">Qualquer data</option>
                          <option value="today">Apenas hoje</option>
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <span className="text-xs font-medium text-[var(--text-secondary)]">Desconto mínimo</span>
                        <select
                          value={promoMinDiscount}
                          onChange={(e) => setPromoMinDiscount(Number(e.target.value))}
                          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
                        >
                          <option value={0}>Qualquer desconto</option>
                          <option value={10}>10% ou mais</option>
                          <option value={20}>20% ou mais</option>
                          <option value={30}>30% ou mais</option>
                        </select>
                      </div>

                      <div className="space-y-1.5">
                        <span className="text-xs font-medium text-[var(--text-secondary)]">Preço mínimo</span>
                        <CurrencyInput value={promoMinPrice} onChange={setPromoMinPrice} placeholder="0,00" />
                      </div>

                      <div className="space-y-1.5">
                        <span className="text-xs font-medium text-[var(--text-secondary)]">Preço máximo</span>
                        <CurrencyInput value={promoMaxPrice} onChange={setPromoMaxPrice} placeholder="0,00" />
                      </div>
                    </div>
                  </div>
                )}

                <div className="space-y-2.5">
                  {filteredPromos.map((p) => {
                    const pct = discountPercent(p.price, p.oldPrice)
                    return (
                      <div
                        key={p.id}
                        onClick={() => setSelectedPromo(p)}
                        className="flex cursor-pointer flex-col justify-between gap-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-4 shadow-xs transition-colors hover:border-[var(--accent-border)] sm:flex-row sm:items-center"
                      >
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded-md bg-[var(--accent-soft)] px-2 py-0.5 text-xs font-medium text-[var(--accent)]">
                              {p.keyword}
                            </span>
                            {pct !== null && (
                              <span className="rounded-md bg-emerald-500/12 px-2 py-0.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                                -{pct}%
                              </span>
                            )}
                            <span className="text-xs text-[var(--text-muted)]">
                              {p.channel} · {p.timestamp}
                            </span>
                          </div>
                          <h3 className="truncate text-sm font-semibold">{p.title}</h3>
                        </div>

                        <div className="flex shrink-0 items-center gap-4">
                          <div className="text-right tabular-nums">
                            <p className="text-base font-semibold">{formatBRL(p.price)}</p>
                            {p.oldPrice && (
                              <p className="text-xs text-[var(--text-muted)] line-through">
                                {formatBRL(p.oldPrice)}
                              </p>
                            )}
                          </div>
                          <a
                            href={p.url}
                            target="_blank"
                            rel="noreferrer"
                            onClick={(e) => e.stopPropagation()}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-subtle)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-border)] hover:text-[var(--accent)]"
                          >
                            Abrir
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                          <button
                            type="button"
                            title="Excluir promoção"
                            onClick={async (e) => {
                              e.stopPropagation()
                              try {
                                const res = await fetch(`/api/promos/${p.id}`, { method: 'DELETE' })
                                if (!res.ok) throw new Error()
                                setPromos((prev) => prev.filter((item) => item.id !== p.id))
                                notify('Promoção excluída')
                              } catch {
                                notify('Erro ao excluir promoção')
                              }
                            }}
                            className="inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--bg-subtle)] text-[var(--text-muted)] transition-colors hover:border-red-500/40 hover:text-red-500"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    )
                  })}
                  {filteredPromos.length === 0 && (
                    <div className="rounded-xl border border-dashed border-[var(--border-strong)] p-10 text-center text-sm text-[var(--text-muted)]">
                      Nenhuma promoção encontrada para este filtro.
                    </div>
                  )}
                </div>
              </>
            )}

            {/* 3. REGRAS E FILTROS (Image 3 style card grid + groups) */}
            {tab === 'rules' && (
              <>
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
                  <div>
                    <h1 className="text-2xl font-semibold tracking-tight">
                      Regras e Filtros <span className="text-base font-normal text-[var(--text-muted)]">({rules.length})</span>
                    </h1>
                    <p className="mt-1 text-sm text-[var(--text-muted)]">
                      Crie grupos com vários termos, exclusões e faixa de preço — ative ou pause tudo em um clique.
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setEditingRule(null)
                      setModalOpen(true)
                    }}
                    className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)]"
                  >
                    <Plus className="h-4 w-4" />
                    Novo grupo
                  </button>
                </div>

                <PillFilter
                  value={ruleFilter}
                  onChange={setRuleFilter}
                  options={[
                    { value: 'all', label: 'Todos', count: rules.length },
                    { value: 'enabled', label: 'Ativos', count: rules.filter((r) => r.enabled).length },
                    { value: 'disabled', label: 'Inativos', count: rules.filter((r) => !r.enabled).length },
                  ]}
                />

                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {filteredRules.map((rule) => (
                    <div
                      key={rule.id}
                      className={[
                        'flex flex-col justify-between rounded-xl border bg-[var(--bg-surface)] p-5 shadow-xs transition-all duration-150',
                        rule.enabled
                          ? 'border-[var(--accent-border)]/70'
                          : 'border-[var(--border)] opacity-80',
                      ].join(' ')}
                    >
                      <div>
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-center gap-3">
                            <span
                              className={[
                                'flex h-9 w-9 items-center justify-center rounded-lg border',
                                rule.enabled
                                  ? 'border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]'
                                  : 'border-[var(--border)] bg-[var(--bg-subtle)] text-[var(--text-muted)]',
                              ].join(' ')}
                            >
                              {rule.category === 'group' ? (
                                <Layers className="h-4 w-4" />
                              ) : (
                                <Radio className="h-4 w-4" />
                              )}
                            </span>
                            <div>
                              <h3 className="text-sm font-semibold">{rule.name}</h3>
                              <p className="text-xs text-[var(--text-muted)]">
                                {rule.hits} captura{rule.hits === 1 ? '' : 's'}
                                {rule.minPrice || rule.maxPrice
                                  ? ` · ${rule.minPrice ? formatBRL(rule.minPrice) : 'R$ 0'} – ${rule.maxPrice ? formatBRL(rule.maxPrice) : '∞'}`
                                  : ''}
                              </p>
                            </div>
                          </div>

                          <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-xs font-medium text-[var(--text-secondary)]">
                            {rule.category === 'group'
                              ? rule.matchMode === 'all'
                                ? 'ALL'
                                : 'OR'
                              : 'Canal'}
                          </span>
                        </div>

                        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
                          {rule.description}
                        </p>

                        {rule.category === 'group' && rule.keywords.length > 0 && (
                          <div className="mt-3 flex flex-wrap gap-1.5">
                            {rule.keywords.slice(0, 5).map((kw) => (
                              <span
                                key={kw}
                                className="rounded-md bg-[var(--accent-soft)] px-2 py-0.5 text-xs font-medium text-[var(--accent)]"
                              >
                                {kw}
                              </span>
                            ))}
                            {rule.keywords.length > 5 && (
                              <span className="rounded-md bg-[var(--bg-subtle)] px-2 py-0.5 text-xs font-medium text-[var(--text-muted)]">
                                +{rule.keywords.length - 5}
                              </span>
                            )}
                            {rule.excludeKeywords.length > 0 && (
                              <span className="rounded-md bg-red-500/10 px-2 py-0.5 text-xs font-medium text-red-600 dark:text-red-400">
                                −{rule.excludeKeywords.length} exclusão{rule.excludeKeywords.length === 1 ? '' : 'ões'}
                              </span>
                            )}
                          </div>
                        )}
                      </div>

                      <div className="mt-5 flex items-center justify-between border-t border-[var(--border)] pt-3.5">
                        <div className="flex items-center gap-3">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingRule(rule)
                              setModalOpen(true)
                            }}
                            className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--accent)]"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                            Editar
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              const next = rules.filter((r) => r.id !== rule.id)
                              void persistRules(next)
                              notify(`"${rule.name}" removido`)
                            }}
                            className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-[var(--text-muted)] transition-colors hover:text-red-500"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Remover
                          </button>
                        </div>

                        <div className="flex items-center gap-2.5">
                          <span className="text-xs font-medium text-[var(--text-secondary)]">
                            {rule.enabled ? 'Ativo' : 'Pausado'}
                          </span>
                          <Toggle
                            checked={rule.enabled}
                            onChange={() => toggleRule(rule.id)}
                            label={`Alternar ${rule.name}`}
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}

            {/* 4. LOGS */}
            {tab === 'logs' && (
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Logs</h1>
                    <p className="mt-1 text-sm text-[var(--text-muted)]">
                      Eventos em tempo real do monitor e notificações.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await fetch('/api/logs/clear', { method: 'POST' })
                      } catch {
                        // ignore
                      }
                      setLogs([])
                      notify('Logs limpos')
                    }}
                    className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] px-3 py-1.5 text-sm font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
                  >
                    <Trash2 className="h-4 w-4" />
                    Limpar
                  </button>
                </div>

                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <PillFilter
                    value={logFilter}
                    onChange={setLogFilter}
                    options={[
                      { value: 'ALL', label: 'Todos', count: logs.length },
                      { value: 'INFO', label: 'INFO', count: logs.filter((l) => l.level === 'INFO').length },
                      { value: 'WARN', label: 'WARN', count: logs.filter((l) => l.level === 'WARN').length },
                      { value: 'ERROR', label: 'ERROR', count: logs.filter((l) => l.level === 'ERROR').length },
                    ]}
                  />
                  <div className="relative w-full sm:w-64">
                    <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
                    <input
                      type="text"
                      value={logSearch}
                      onChange={(e) => setLogSearch(e.target.value)}
                      placeholder="Buscar nos logs..."
                      className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] py-1.5 pr-3 pl-9 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/20"
                    />
                  </div>
                </div>

                <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] font-mono text-xs shadow-xs">
                  {filteredLogs.map((log) => (
                    <div
                      key={log.id}
                      className="flex items-start gap-3 border-b border-[var(--border)] px-4 py-2.5 last:border-b-0"
                    >
                      <span className="shrink-0 text-[var(--text-muted)]">{log.time}</span>
                      <span
                        className={[
                          'w-12 shrink-0 font-semibold',
                          log.level === 'INFO'
                            ? 'text-[var(--accent)]'
                            : log.level === 'WARN'
                              ? 'text-amber-500'
                              : 'text-red-500',
                        ].join(' ')}
                      >
                        {log.level}
                      </span>
                      <span className="text-[var(--text-primary)]">{log.message}</span>
                    </div>
                  ))}
                  {filteredLogs.length === 0 && (
                    <div className="p-8 text-center font-sans text-sm text-[var(--text-muted)]">
                      Nenhum log registrado.
                    </div>
                  )}
                </div>
              </>
            )}

            {/* 5. CONFIGURAÇÕES */}
            {tab === 'settings' && (
              <>
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Configurações</h1>
                  <p className="mt-1 text-sm text-[var(--text-muted)]">
                    Credenciais do Telegram, notificações ntfy e comportamento do app.
                  </p>
                </div>

                <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5 shadow-xs">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold">Telegram API</h2>
                    <button
                      type="button"
                      onClick={() => setTutorialStep(2)}
                      className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-[var(--accent)] hover:underline"
                    >
                      <HelpCircle className="h-3.5 w-3.5" />
                      Como obter?
                    </button>
                  </div>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">API ID</span>
                      <input
                        type="text"
                        value={settings.apiId}
                        onChange={(e) => setSettings({ ...settings, apiId: e.target.value })}
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm focus:border-[var(--accent)] focus:outline-none"
                      />
                    </label>
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">API Hash</span>
                      <div className="relative">
                        <input
                          type={showApiHash ? 'text' : 'password'}
                          value={settings.apiHash}
                          onChange={(e) => setSettings({ ...settings, apiHash: e.target.value })}
                          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] py-2 pr-10 pl-3 text-sm focus:border-[var(--accent)] focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={() => setShowApiHash((v) => !v)}
                          title={showApiHash ? 'Ocultar API Hash' : 'Mostrar API Hash'}
                          className="absolute top-1/2 right-2.5 -translate-y-1/2 cursor-pointer text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
                        >
                          {showApiHash ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                        </button>
                      </div>
                    </label>
                  </div>
                </div>

                <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5 shadow-xs">
                  <div>
                    <h2 className="text-sm font-semibold">Escopo de escuta</h2>
                    <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                      Define de onde o Telo lê mensagens. Deixe vazio para escutar todos os canais da conta.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">
                        Pasta do Telegram <span className="font-normal text-[var(--text-muted)]">(opcional)</span>
                      </span>
                      <input
                        type="text"
                        value={settings.telegramFolder}
                        onChange={(e) => setSettings({ ...settings, telegramFolder: e.target.value })}
                        placeholder="Ex: Promo"
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm focus:border-[var(--accent)] focus:outline-none"
                      />
                    </label>
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">
                        Canais permitidos <span className="font-normal text-[var(--text-muted)]">(opcional)</span>
                      </span>
                      <input
                        type="text"
                        value={settings.allowedChats}
                        onChange={(e) => setSettings({ ...settings, allowedChats: e.target.value })}
                        placeholder="@canal1, @canal2 (vazio = todos)"
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm focus:border-[var(--accent)] focus:outline-none"
                      />
                    </label>
                  </div>
                </div>

                <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5 shadow-xs">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold">Notificações (ntfy)</h2>
                    <button
                      type="button"
                      onClick={() => setTutorialStep(3)}
                      className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-[var(--accent)] hover:underline"
                    >
                      <HelpCircle className="h-3.5 w-3.5" />
                      Como configurar?
                    </button>
                  </div>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">Tópico</span>
                      <input
                        type="text"
                        value={settings.ntfyTopic}
                        onChange={(e) => setSettings({ ...settings, ntfyTopic: e.target.value })}
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm focus:border-[var(--accent)] focus:outline-none"
                      />
                    </label>
                    <label className="space-y-1.5 text-sm">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">Servidor</span>
                      <input
                        type="text"
                        value={settings.ntfyServer}
                        onChange={(e) => setSettings({ ...settings, ntfyServer: e.target.value })}
                        className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg-canvas)] px-3 py-2 text-sm focus:border-[var(--accent)] focus:outline-none"
                      />
                    </label>
                  </div>
                </div>

                <div className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-xs">
                  <div className="flex items-center justify-between px-5 py-4">
                    <div>
                      <p className="text-sm font-medium">Iniciar monitor automaticamente</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Começa a escutar os canais assim que o aplicativo abrir.
                      </p>
                    </div>
                    <Toggle
                      checked={settings.autoStart}
                      onChange={(v) => setSettings({ ...settings, autoStart: v })}
                      label="Iniciar monitor automaticamente"
                    />
                  </div>
                  <div className="flex items-center justify-between px-5 py-4">
                    <div>
                      <p className="text-sm font-medium">Descarregar WebView ao minimizar</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Fecha a janela da UI na bandeja para manter RAM em ~35–50 MB.
                      </p>
                    </div>
                    <Toggle
                      checked={settings.minimizeToTray}
                      onChange={(v) => setSettings({ ...settings, minimizeToTray: v })}
                      label="Descarregar WebView ao minimizar"
                    />
                  </div>
                </div>

                <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5 shadow-xs">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium">Autenticação Telegram</p>
                      <p className="text-xs text-[var(--text-muted)]">
                        {tgAuthorized
                          ? `Conectado como ${tgUser ?? 'usuário'}.`
                          : 'Salve API ID e API Hash acima antes de autenticar.'}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        tgAuthorized
                          ? 'bg-emerald-500/10 text-emerald-500'
                          : 'bg-amber-500/10 text-amber-500'
                      }`}
                    >
                      {tgAuthorized ? 'Conectado' : 'Não conectado'}
                    </span>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
                    <input
                      type="text"
                      value={tgPhone}
                      onChange={(e) => setTgPhone(e.target.value)}
                      placeholder="+5511999999999"
                      className="h-9 rounded-lg border border-[var(--border)] bg-[var(--bg-base)] px-3 text-sm outline-none focus:border-[var(--accent)]"
                    />
                    <button
                      type="button"
                      disabled={tgBusy}
                      onClick={sendTelegramCode}
                      className="h-9 cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)] disabled:opacity-50"
                    >
                      Enviar código
                    </button>
                  </div>

                  {(tgCodeSent || tgNeedsPassword) && (
                    <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                      <input
                        type="text"
                        value={tgCode}
                        onChange={(e) => setTgCode(e.target.value)}
                        placeholder="Código recebido"
                        className="h-9 rounded-lg border border-[var(--border)] bg-[var(--bg-base)] px-3 text-sm outline-none focus:border-[var(--accent)]"
                      />
                      <input
                        type="password"
                        value={tgPassword}
                        onChange={(e) => setTgPassword(e.target.value)}
                        placeholder={tgNeedsPassword ? 'Senha 2FA (obrigatória)' : 'Senha 2FA (opcional)'}
                        className="h-9 rounded-lg border border-[var(--border)] bg-[var(--bg-base)] px-3 text-sm outline-none focus:border-[var(--accent)]"
                      />
                      <button
                        type="button"
                        disabled={tgBusy}
                        onClick={signInTelegram}
                        className="h-9 cursor-pointer rounded-lg bg-[var(--accent)] px-3.5 text-sm font-medium text-white transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
                      >
                        Confirmar login
                      </button>
                    </div>
                  )}

                  {tgAuthorized && (
                    <div className="flex flex-wrap items-center gap-2.5 pt-1">
                      <button
                        type="button"
                        disabled={tgBusy}
                        onClick={testTelegramConnection}
                        className="h-9 cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)] disabled:opacity-50"
                      >
                        Testar conexão
                      </button>
                      <button
                        type="button"
                        disabled={tgBusy}
                        onClick={logoutTelegram}
                        className="h-9 cursor-pointer rounded-lg border border-red-500/30 bg-red-500/10 px-3.5 text-sm font-medium text-red-500 transition-colors hover:bg-red-500/20 disabled:opacity-50"
                      >
                        Desconectar
                      </button>
                    </div>
                  )}
                </div>

                <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] p-5 shadow-xs">
                  <div>
                    <p className="text-sm font-medium">Backup e Atualizações</p>
                    <p className="text-xs text-[var(--text-muted)]">
                      Exporte ou restaure banco, regras, `.env` e sessão do Telegram em um arquivo `.zip`.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => {
                        window.location.href = '/api/backup'
                      }}
                      className="h-9 cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)]"
                    >
                      Exportar Backup (.zip)
                    </button>
                    <label className="inline-flex h-9 cursor-pointer items-center rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)]">
                      Importar Backup (.zip)
                      <input
                        type="file"
                        accept=".zip"
                        className="hidden"
                        onChange={(e) => {
                          void handleImportBackup(e.target.files?.[0])
                          e.target.value = ''
                        }}
                      />
                    </label>
                    <button
                      type="button"
                      onClick={handleCheckUpdate}
                      className="h-9 cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)]"
                    >
                      Verificar atualização
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const res = await fetch('/api/data-dir/open', { method: 'POST' })
                          if (!res.ok) throw new Error()
                          notify('Pasta de dados aberta')
                        } catch {
                          notify('Erro ao abrir pasta de dados')
                        }
                      }}
                      className="h-9 cursor-pointer rounded-lg border border-[var(--border)] bg-[var(--bg-elevated)] px-3.5 text-sm font-medium transition-colors hover:border-[var(--accent)]"
                    >
                      Abrir pasta de dados
                    </button>
                  </div>
                  {updateMsg && (
                    <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--text-secondary)]">
                      <span>{updateMsg}</span>
                      {updateUrl && (
                        <a
                          href={updateUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="font-medium text-[var(--accent)] underline"
                        >
                          Baixar release
                        </a>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={saveSettings}
                    className="cursor-pointer rounded-lg bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)]"
                  >
                    Salvar alterações
                  </button>
                </div>
              </>
            )}
              </>
            )}
          </div>
        </main>
      </div>

      {/* Rule Group Modal */}
      {modalOpen && (
        <RuleGroupModal
          initial={editingRule}
          onClose={() => {
            setModalOpen(false)
            setEditingRule(null)
          }}
          onSave={saveRule}
        />
      )}

      {/* Onboarding & Setup Tutorials */}
      {tutorialStep !== null && (
        <OnboardingModal
          initialStep={tutorialStep}
          onNavigate={setTab}
          onClose={() => {
            localStorage.setItem('tpm-onboarding-done', '1')
            setTutorialStep(null)
          }}
        />
      )}

      {/* Toast */}
      {toast && (
        <div className="fixed right-5 bottom-5 rounded-xl border border-[var(--border)] bg-[var(--bg-surface)] px-4 py-2.5 text-sm font-medium text-[var(--text-primary)] shadow-lg">
          {toast}
        </div>
      )}
    </div>
  )
}
