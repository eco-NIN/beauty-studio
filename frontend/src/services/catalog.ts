const artwork = '/static/v3/'

export const brand = {
  name: '素颜堂',
  tagline: '轻奢护肤 · 专业焕颜',
  english: 'BEAUTY FOR A BETTER YOU',
  storeName: '素颜堂',
  location: null as { latitude: number; longitude: number; address: string } | null,
}

export interface Service {
  id: string
  name: string
  summary: string
  durationMinutes: number
  priceCents: number
  cover: string
  heroCover?: string
  steps: readonly string[]
  stepImages?: readonly string[]
  featured?: Activity
}

export const workflowSymbols: Record<string, string> = {
  'icon:consult': '◇', 'icon:cleanse': '◌', 'icon:hydrate': '♧',
  'icon:care': '✿', 'icon:finish': '✓',
}

export interface Activity {
  title: string
  description: string
  image: string
  projectId: string
}

export interface Therapist {
  id: string
  name: string
  portrait: string
  years: number
  specialty: string
  categories: readonly string[]
  projects: readonly string[]
}

export const services: readonly Service[] = [
  {
    id: 'hydration', name: '深层补水焕颜护理', summary: '从肌肤观察和清洁开始，安排保湿精华与面膜护理。',
    durationMinutes: 120, priceCents: 29800, cover: artwork + 'hydration.webp',
    heroCover: artwork + 'hydration-hero.webp',
    steps: ['肌肤观察', '面部清洁', '保湿精华护理', '面膜与护理说明'],
  },
  {
    id: 'cleansing', name: '小气泡清洁', summary: '面部清洁与日常基础护理。',
    durationMinutes: 60, priceCents: 16800, cover: artwork + 'cleansing.webp',
    steps: ['沟通护理需求', '面部清洁', '基础护理', '日常护理说明'],
  },
  {
    id: 'shoulder', name: '精油肩颈护理', summary: '结合精油和轻柔手法安排肩颈护理。',
    durationMinutes: 90, priceCents: 16800, cover: artwork + 'shoulder.webp',
    steps: ['沟通护理需求', '选择护理用品', '肩颈护理', '整理与说明'],
  },
]

export const advisors: readonly Therapist[] = [
  { id: 'lily', name: '小雅', portrait: artwork + 'advisor-lily.webp', years: 8,
    specialty: '面部清洁与保湿护理', categories: ['面部护理'], projects: ['hydration', 'cleansing'] },
  { id: 'amy', name: '阿美', portrait: artwork + 'advisor-amy.webp', years: 6,
    specialty: '面部清洁与肩颈护理', categories: ['面部护理', '身体SPA'], projects: ['cleansing', 'shoulder'] },
]

export const seasonalActivity: Activity = {
  title: '秋冬焕肤季',
  description: '深层补水焕颜护理',
  image: artwork + 'season-banner.webp',
  projectId: 'hydration',
}

export function formatPrice(cents: number) {
  return cents % 100 === 0 ? String(cents / 100) : (cents / 100).toFixed(2)
}

export function formatStoreName(name: string) {
  return name === '悦颜美学演示门店' ? brand.storeName : name
}
