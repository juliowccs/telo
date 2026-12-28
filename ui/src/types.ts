export type NavTab = 'dashboard' | 'promos' | 'rules' | 'logs' | 'settings'

export interface PromoItem {
  id: number
  title: string
  channel: string
  price: number | null
  oldPrice: number | null
  keyword: string
  url: string
  timestamp: string
  isToday: boolean
  notified: boolean
}

export interface RuleGroup {
  id: string
  name: string
  category: 'group' | 'channel'
  description: string
  enabled: boolean
  hits: number
  keywords: string[]
  excludeKeywords: string[]
  matchMode: 'any' | 'all'
  minPrice?: number | null
  maxPrice?: number | null
}

export interface LogEntry {
  id: number
  time: string
  level: 'INFO' | 'WARN' | 'ERROR'
  message: string
}

export interface AppSettings {
  apiId: string
  apiHash: string
  ntfyTopic: string
  ntfyServer: string
  telegramFolder: string
  allowedChats: string
  checkIntervalSec: number
  autoStart: boolean
  minimizeToTray: boolean
}
