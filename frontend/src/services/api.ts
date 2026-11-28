const baseUrl = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, '') || ''
const storeSlug = import.meta.env.VITE_STORE_SLUG?.trim() || 'suyantang'
export const backendEnabled = import.meta.env.VITE_BOOKING_MODE === 'api'
export const storePath = '/stores/' + encodeURIComponent(storeSlug)
export const bookingStorageScope = baseUrl + ':' + storeSlug
export const mediaUrl = (path: string) => path.startsWith('/api/media/') ? baseUrl + path : path
const sessionKey = 'suyantang:api-session:v1:' + baseUrl
export const trialMediaOrigin = /^https:\/\/[a-z0-9-]+\.ngrok-free\.(?:dev|app)$/i.test(baseUrl) ? baseUrl : ''
type Membership = { slug: string; store_id: string; role: 'owner' | 'staff' }
type ApiProfile = { id: string; name: string; needs_name?: boolean; memberships: Membership[] }
type StoredSession = { token: string; profile: ApiProfile }

export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

function session(): StoredSession | null {
  return uni.getStorageSync(sessionKey) || null
}

function publicProfile(profile: ApiProfile) {
  return { id: profile.id, name: profile.name,
    needsName: !!profile.needs_name,
    role: profile.memberships.find(item => item.slug === storeSlug)?.role ?? 'customer' as const }
}

export function apiProfile() {
  const current = session()
  return current ? publicProfile(current.profile) : null
}

export async function api<T>(path: string, method: 'GET' | 'POST' = 'GET', data?: Record<string, unknown>,
  authenticated = false): Promise<T> {
  if (!baseUrl) throw new ApiError(0, '请配置预约服务地址。')
  const token = authenticated ? session()?.token : undefined
  if (authenticated && !token) throw new ApiError(401, '请先登录。')

  const header: Record<string, string> = { Accept: 'application/json' }
  if (token) header.Authorization = 'Bearer ' + token
  if (trialMediaOrigin) header['ngrok-skip-browser-warning'] = 'true'

  return new Promise<T>((resolve, reject) => {
    uni.request({
      url: baseUrl + '/api' + path, method, data, timeout: 8000,
      header,
      success(response) {
        const status = response.statusCode
        if (token && session()?.token !== token) {
          reject(new ApiError(401, '登录身份已变更，请重试。'))
          return
        }
        if (status >= 200 && status < 300) {
          if (typeof response.data === 'string' && response.data.trimStart().startsWith('<')) {
            reject(new ApiError(status, '服务器返回了网页，请检查试用转发地址。'))
            return
          }
          resolve(response.data as T)
          return
        }
        if (status === 401 && token && session()?.token === token) uni.removeStorageSync(sessionKey)
        const body = response.data as { detail?: unknown } | null
        reject(new ApiError(status, typeof body?.detail === 'string' ? body.detail : '请求失败，请稍后重试。'))
      },
      fail() { reject(new ApiError(0, '暂时无法连接服务器，请检查网络后重试。')) },
    })
  })
}

export async function signInWithWechat() {
  const code = await new Promise<string>((resolve, reject) => {
    uni.login({
      provider: 'weixin',
      success(result) { result.code ? resolve(result.code) : reject(new Error('无法获取微信登录凭证。')) },
      fail() { reject(new Error('微信登录暂时不可用，请重试。')) },
    })
  })
  const result = await api<StoredSession>('/auth/wechat', 'POST', { code, store_slug: storeSlug })
  uni.setStorageSync(sessionKey, result)
  return publicProfile(result.profile)
}

export async function refreshApiProfile() {
  const current = session()
  if (!current) return null
  try {
    const profile = await api<ApiProfile>('/auth/me', 'GET', undefined, true)
    if (session()?.token !== current.token) return null
    uni.setStorageSync(sessionKey, { token: current.token, profile })
    return publicProfile(profile)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export async function saveRealName(name: string) {
  const current = session()
  const profile = await api<ApiProfile>('/auth/me/name', 'POST', { name, store_slug: storeSlug }, true)
  if (!current || session()?.token !== current.token) throw new ApiError(401, '请重新登录。')
  uni.setStorageSync(sessionKey, { token: current.token, profile })
  return publicProfile(profile)
}

export async function apiSignOut() {
  const token = session()?.token
  if (!token) return
  try { await api('/auth/logout', 'POST', {}, true) }
  catch (error) { if (!(error instanceof ApiError && error.status === 401)) throw error }
  if (session()?.token === token) uni.removeStorageSync(sessionKey)
}

export async function approveManager(code: string) {
  await api('/auth/manager/approve', 'POST', { code }, true)
}
