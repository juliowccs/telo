import { useState } from 'react'
import {
  Bell,
  Check,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  KeyRound,
  Layers,
  Sparkles,
  X,
} from 'lucide-react'
import type { NavTab } from '../types'

export type TutorialStep = 0 | 1 | 2 | 3

interface OnboardingModalProps {
  initialStep?: TutorialStep
  onClose: (completed?: boolean) => void
  onNavigate: (tab: NavTab) => void
}

const STEPS = [
  {
    id: 0,
    title: 'Bem-vindo ao Telo',
    subtitle: 'Seu monitor de promoções do Telegram com alertas em tempo real.',
    icon: Sparkles,
  },
  {
    id: 1,
    title: 'Tour pelo app',
    subtitle: 'Conheça rapidamente as 5 áreas principais do painel.',
    icon: Layers,
  },
  {
    id: 2,
    title: 'Configurar Telegram API',
    subtitle: 'Como obter seu API ID e API Hash em menos de 2 minutos.',
    icon: KeyRound,
  },
  {
    id: 3,
    title: 'Configurar o ntfy',
    subtitle: 'Receba notificações push instantâneas no celular ou desktop.',
    icon: Bell,
  },
] as const

export function OnboardingModal({
  initialStep = 0,
  onClose,
  onNavigate,
}: OnboardingModalProps) {
  const [step, setStep] = useState<number>(initialStep)
  const current = STEPS[step]
  const Icon = current.icon
  const isFirst = step === 0
  const isLast = step === STEPS.length - 1

  function goToSettings() {
    onNavigate('settings')
    onClose(true)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label={current.title}
    >
      <div className="flex w-full max-w-xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--bg-surface)] shadow-2xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-[var(--border)] px-6 py-5">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]">
              <Icon className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
                {current.title}
              </h2>
              <p className="mt-0.5 text-xs text-[var(--text-muted)]">{current.subtitle}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onClose(false)}
            title="Fechar tutorial"
            className="cursor-pointer rounded-lg p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[65vh] overflow-y-auto px-6 py-5 text-sm text-[var(--text-secondary)]">
          {step === 0 && (
            <div className="space-y-4">
              <p className="leading-relaxed text-[var(--text-primary)]">
                O <span className="font-semibold">Telo</span> monitora grupos e canais do Telegram
                que você escolher, filtra apenas as ofertas que batem com suas regras e dispara
                alertas via <span className="font-medium">ntfy</span>.
              </p>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                {[
                  { label: '1. Conecte', desc: 'Informe API ID e Hash do Telegram.' },
                  { label: '2. Filtre', desc: 'Crie grupos de palavras e faixa de preço.' },
                  { label: '3. Receba', desc: 'Notificação push via ntfy na hora.' },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] p-3.5"
                  >
                    <p className="text-xs font-semibold text-[var(--text-primary)]">{item.label}</p>
                    <p className="mt-1 text-xs leading-relaxed text-[var(--text-muted)]">
                      {item.desc}
                    </p>
                  </div>
                ))}
              </div>
              <p className="text-xs text-[var(--text-muted)]">
                Você pode reabrir este guia a qualquer momento pelo botão{' '}
                <span className="font-medium text-[var(--text-primary)]">?</span> na barra lateral
                ou pelos links em <span className="font-medium text-[var(--text-primary)]">Configurações</span>.
              </p>
            </div>
          )}

          {step === 1 && (
            <div className="space-y-2.5">
              {[
                {
                  name: 'Início',
                  desc: 'Resumo em tempo real: promoções de hoje, grupos ativos, canais escutados e últimos alertas.',
                },
                {
                  name: 'Promoções',
                  desc: 'Histórico pesquisável com filtros por data, desconto mínimo, palavra-chave e preço.',
                },
                {
                  name: 'Regras e Filtros',
                  desc: 'Cadastre canais e crie grupos de termos (OR/ALL), exclusões e faixa de preço.',
                },
                {
                  name: 'Logs',
                  desc: 'Acompanhe eventos do monitor e disparos do ntfy em tempo real.',
                },
                {
                  name: 'Configurações',
                  desc: 'Credenciais do Telegram, tópico/servidor ntfy e opções de inicialização.',
                },
              ].map((item) => (
                <div
                  key={item.name}
                  className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-4 py-3"
                >
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[var(--accent)]" />
                  <div>
                    <p className="text-xs font-semibold text-[var(--text-primary)]">{item.name}</p>
                    <p className="mt-0.5 text-xs text-[var(--text-muted)]">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <ol className="space-y-2.5">
                {[
                  {
                    n: 1,
                    content: (
                      <>
                        Acesse{' '}
                        <a
                          href="https://my.telegram.org"
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-[var(--accent)] hover:underline"
                        >
                          my.telegram.org
                          <ExternalLink className="h-3 w-3" />
                        </a>{' '}
                        e faça login com o número do seu Telegram (com código do país, ex:{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          +55...
                        </code>
                        ).
                      </>
                    ),
                  },
                  {
                    n: 2,
                    content: (
                      <>
                        Digite o código de confirmação enviado pelo próprio{' '}
                        <span className="font-medium text-[var(--text-primary)]">Telegram</span> (no
                        app, não por SMS).
                      </>
                    ),
                  },
                  {
                    n: 3,
                    content: (
                      <>
                        Clique em{' '}
                        <span className="font-medium text-[var(--text-primary)]">
                          API development tools
                        </span>
                        .
                      </>
                    ),
                  },
                  {
                    n: 4,
                    content: (
                      <>
                        Se for a primeira vez, preencha{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          App title
                        </code>{' '}
                        e{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          Short name
                        </code>{' '}
                        (ex: <span className="font-medium">TeloMonitor</span>) e clique em{' '}
                        <span className="font-medium text-[var(--text-primary)]">
                          Create application
                        </span>
                        .
                      </>
                    ),
                  },
                  {
                    n: 5,
                    content: (
                      <>
                        Copie{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          App api_id
                        </code>{' '}
                        e{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          App api_hash
                        </code>{' '}
                        e cole na aba{' '}
                        <button
                          type="button"
                          onClick={goToSettings}
                          className="cursor-pointer font-medium text-[var(--accent)] hover:underline"
                        >
                          Configurações
                        </button>
                        .
                      </>
                    ),
                  },
                ].map((s) => (
                  <li
                    key={s.n}
                    className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-4 py-3 text-xs leading-relaxed"
                  >
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[11px] font-semibold text-[var(--accent)]">
                      {s.n}
                    </span>
                    <span className="text-[var(--text-secondary)]">{s.content}</span>
                  </li>
                ))}
              </ol>

              <div className="rounded-xl border border-amber-500/30 bg-amber-500/8 px-4 py-3 text-xs text-amber-700 dark:text-amber-300">
                Nunca compartilhe seu <span className="font-semibold">API Hash</span>. Ele dá acesso
                à sua conta do Telegram junto com o arquivo de sessão.
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <ol className="space-y-2.5">
                {[
                  {
                    n: 1,
                    content: (
                      <>
                        Instale o app <span className="font-medium text-[var(--text-primary)]">ntfy</span>{' '}
                        no celular (Android / iOS) ou acesse{' '}
                        <a
                          href="https://ntfy.sh"
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-[var(--accent)] hover:underline"
                        >
                          ntfy.sh
                          <ExternalLink className="h-3 w-3" />
                        </a>{' '}
                        no navegador.
                      </>
                    ),
                  },
                  {
                    n: 2,
                    content: (
                      <>
                        Escolha um <span className="font-medium text-[var(--text-primary)]">nome de tópico único</span>{' '}
                        e difícil de adivinhar (ex:{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          telo-ofertas-seu-nome-9482
                        </code>
                        ).
                      </>
                    ),
                  },
                  {
                    n: 3,
                    content: (
                      <>
                        No app ntfy do celular, toque em{' '}
                        <span className="font-medium text-[var(--text-primary)]">+</span> (Subscribe
                        to topic) e digite exatamente o mesmo nome.
                      </>
                    ),
                  },
                  {
                    n: 4,
                    content: (
                      <>
                        Em <span className="font-medium text-[var(--text-primary)]">Configurações</span>,
                        informe esse tópico e mantenha o servidor como{' '}
                        <code className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-xs">
                          https://ntfy.sh
                        </code>{' '}
                        (ou o endereço do seu servidor próprio).
                      </>
                    ),
                  },
                  {
                    n: 5,
                    content: (
                      <>
                        Salve e clique em{' '}
                        <span className="font-medium text-[var(--text-primary)]">Testar ntfy</span>{' '}
                        no topo da tela para confirmar que a notificação chegou.
                      </>
                    ),
                  },
                ].map((s) => (
                  <li
                    key={s.n}
                    className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-4 py-3 text-xs leading-relaxed"
                  >
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[11px] font-semibold text-[var(--accent)]">
                      {s.n}
                    </span>
                    <span className="text-[var(--text-secondary)]">{s.content}</span>
                  </li>
                ))}
              </ol>

              <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-canvas)] px-4 py-3 text-xs text-[var(--text-muted)]">
                No <code className="rounded bg-[var(--bg-subtle)] px-1 py-0.5">ntfy.sh</code> público,
                qualquer pessoa que souber o nome do tópico consegue ler as mensagens. Use um nome
                aleatório e único.
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-[var(--border)] bg-[var(--bg-canvas)] px-6 py-3.5">
          {/* Step dots */}
          <div className="flex items-center gap-1.5">
            {STEPS.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-label={`Ir para passo ${s.id + 1}`}
                onClick={() => setStep(s.id)}
                className={[
                  'h-1.5 cursor-pointer rounded-full transition-all',
                  step === s.id
                    ? 'w-5 bg-[var(--accent)]'
                    : 'w-1.5 bg-[var(--border-strong)] hover:bg-[var(--text-muted)]',
                ].join(' ')}
              />
            ))}
          </div>

          <div className="flex items-center gap-2">
            {!isFirst && (
              <button
                type="button"
                onClick={() => setStep((s) => s - 1)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Voltar
              </button>
            )}

            {isLast ? (
              <button
                type="button"
                onClick={() => {
                  onNavigate('settings')
                  onClose(true)
                }}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)]"
              >
                <Check className="h-3.5 w-3.5" />
                Concluir e configurar
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setStep((s) => s + 1)}
                className="inline-flex cursor-pointer items-center gap-1 rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-medium text-white shadow-sm transition-colors hover:bg-[var(--accent-hover)]"
              >
                Próximo
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
