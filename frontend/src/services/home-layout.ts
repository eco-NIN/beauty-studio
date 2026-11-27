const moduleTypes = ['brand', 'activity', 'featured'] as const
export type HomeModuleType = typeof moduleTypes[number]

export interface HomeModule {
  id: string
  type: HomeModuleType
  visible: boolean
  title?: string
  subtitle?: string
  image?: string
}

export interface HomeLayout {
  version: 1
  modules: readonly HomeModule[]
}

const defaultLayout: HomeLayout = {
  version: 1,
  modules: [
    { id: 'brand', type: 'brand', visible: true },
    { id: 'seasonal', type: 'activity', visible: true },
    { id: 'featured', type: 'featured', visible: true, title: '热门项目' },
  ],
}

function isModule(value: unknown): value is HomeModule {
  if (!value || typeof value !== 'object') return false
  const row = value as Partial<HomeModule>
  return typeof row.id === 'string' && row.id.length > 0
    && moduleTypes.some(type => type === row.type) && typeof row.visible === 'boolean'
    && [row.title, row.subtitle, row.image].every(field => field === undefined || typeof field === 'string')
}

export function resolveHomeLayout(candidate: unknown = defaultLayout): readonly HomeModule[] {
  const layout = candidate as Partial<HomeLayout> | null
  if (layout?.version !== 1 || !Array.isArray(layout.modules)
    || !layout.modules.every(isModule)
    || new Set(layout.modules.map(row => row.id)).size !== layout.modules.length) {
    return defaultLayout.modules
  }
  return layout.modules.filter(row => row.visible)
}
