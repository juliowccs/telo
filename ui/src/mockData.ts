import type { AppSettings, LogEntry, PromoItem, RuleGroup } from './types'

export const INITIAL_PROMOS: PromoItem[] = [
  {
    id: 1,
    title: 'SSD NVMe Kingston NV3 1TB M.2 PCIe 4.0',
    channel: '@promohardware',
    price: 349.9,
    oldPrice: 499.9,
    keyword: 'SSD',
    url: 'https://t.me/promohardware/10421',
    timestamp: 'Hoje, 13:10',
    isToday: true,
    notified: true,
  },
  {
    id: 2,
    title: 'Monitor LG UltraGear 27" IPS 180Hz 1ms',
    channel: '@ofertasgamerbr',
    price: 999.0,
    oldPrice: 1399.0,
    keyword: 'Monitor',
    url: 'https://t.me/ofertasgamerbr/8823',
    timestamp: 'Hoje, 11:42',
    isToday: true,
    notified: true,
  },
  {
    id: 3,
    title: 'Teclado Mecânico Keychron K2 Pro Wireless',
    channel: '@perifericospromo',
    price: 589.0,
    oldPrice: 749.0,
    keyword: 'Teclado',
    url: 'https://t.me/perifericospromo/4410',
    timestamp: 'Hoje, 09:15',
    isToday: true,
    notified: true,
  },
  {
    id: 4,
    title: 'Fone Sony WH-1000XM5 Preto (Cupom APP)',
    channel: '@achadosaudio',
    price: 1699.0,
    oldPrice: 2299.0,
    keyword: 'Fone',
    url: 'https://t.me/achadosaudio/2318',
    timestamp: 'Ontem, 21:30',
    isToday: false,
    notified: true,
  },
  {
    id: 5,
    title: 'Cabo USB-C 100W Baseus 2m Trançado',
    channel: '@ofertasdiversas',
    price: 42.5,
    oldPrice: null,
    keyword: 'USB-C',
    url: 'https://t.me/ofertasdiversas/9912',
    timestamp: 'Ontem, 17:08',
    isToday: false,
    notified: false,
  },
  {
    id: 6,
    title: 'Placa de Vídeo RTX 4070 Super 12GB Dual',
    channel: '@promohardware',
    price: 3899.0,
    oldPrice: 4499.0,
    keyword: 'RTX',
    url: 'https://t.me/promohardware/10388',
    timestamp: '26/12, 20:04',
    isToday: false,
    notified: true,
  },
]

export const INITIAL_RULES: RuleGroup[] = [
  {
    id: 'grp-monitor',
    name: 'Monitor Gamer',
    category: 'group',
    description: 'Ofertas de monitores de alta taxa de atualização e resolução 4K/HDR.',
    enabled: true,
    hits: 18,
    keywords: ['Monitor', '300hz', 'TCL', 'HDR', '4K'],
    excludeKeywords: ['suporte', 'cabo', 'película'],
    matchMode: 'any',
    minPrice: 800,
    maxPrice: 3500,
  },
  {
    id: 'grp-ssd',
    name: 'Armazenamento NVMe',
    category: 'group',
    description: 'SSDs M.2 PCIe 4.0 de 1TB ou 2TB de marcas confiáveis.',
    enabled: true,
    hits: 24,
    keywords: ['SSD', 'NVMe', '1TB', '2TB', 'Kingston'],
    excludeKeywords: ['case', 'adaptador', 'SATA'],
    matchMode: 'any',
    minPrice: null,
    maxPrice: 600,
  },
  {
    id: 'grp-rtx',
    name: 'Placas de Vídeo RTX',
    category: 'group',
    description: 'Quedas de preço em GPUs NVIDIA RTX série 40 e 50.',
    enabled: false,
    hits: 9,
    keywords: ['RTX', '4070', '4080', '5070'],
    excludeKeywords: ['cooler', 'usada'],
    matchMode: 'any',
    minPrice: 2500,
    maxPrice: 6500,
  },
]

export const INITIAL_LOGS: LogEntry[] = [
  { id: 1, time: '13:10:02', level: 'INFO', message: 'Promoção detectada: "SSD NVMe Kingston NV3 1TB" (R$ 349,90)' },
  { id: 2, time: '13:10:03', level: 'INFO', message: 'Notificação enviada via ntfy para tópico promo-julio' },
  { id: 3, time: '12:55:19', level: 'INFO', message: 'Conexão Telethon ativa — 2 canais monitorados' },
  { id: 4, time: '11:42:11', level: 'INFO', message: 'Promoção detectada: "Monitor LG UltraGear 27" IPS 180Hz"' },
  { id: 5, time: '10:03:45', level: 'WARN', message: 'Rate limit temporário no canal @ofertasdiversas — aguardando 5s' },
  { id: 6, time: '09:15:08', level: 'INFO', message: 'Promoção detectada: "Teclado Mecânico Keychron K2 Pro Wireless"' },
  { id: 7, time: '08:40:00', level: 'ERROR', message: 'Falha ao enviar ping ntfy: timeout após 10s (reconectado)' },
]

export const INITIAL_SETTINGS: AppSettings = {
  apiId: '24819204',
  apiHash: '••••••••••••••••••••••••',
  ntfyTopic: 'promo-telegram-alertas',
  ntfyServer: 'https://ntfy.sh',
  telegramFolder: 'Promo',
  allowedChats: '@promohardware, @ofertasgamerbr',
  checkIntervalSec: 15,
  autoStart: true,
  minimizeToTray: true,
}

export function formatBRL(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return value.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
}

export function discountPercent(price: number | null, oldPrice: number | null): number | null {
  if (price === null || oldPrice === null || oldPrice <= price) return null
  return Math.round(((oldPrice - price) / oldPrice) * 100)
}
