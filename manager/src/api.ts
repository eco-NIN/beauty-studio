export type Membership = { store_id: string; slug: string; role: 'owner' | 'staff' }
export type Profile = { id: string; name: string; memberships: Membership[] }
export type ServiceInput = {
  name: string; description: string; cover: string; price_cents: number; duration_minutes: number; active: boolean
  steps: string[]; featured_title: string; featured_description: string; featured_image: string
  featured_enabled: boolean; step_images: string[]
}
export type Service = ServiceInput & { id: string }
export type Slot = {
  id: string; starts_at: string; ends_at: string; booked: number; capacity: number; is_open: boolean; upcoming: boolean; ended: boolean
}
export type Booking = {
  id: string; slot_id: string; customer_id: string; customer_name: string; service_name: string; starts_at: string; ends_at: string; note: string; arrive_by?: string | null;
  status: 'scheduled' | 'completed' | 'cancelled'
}
type AccountIdentity = { id: string; name: string }
export type AccountRole = Membership['role'] | 'customer'
export type StoreAccount = AccountIdentity & { role: AccountRole }
export type Customer = AccountIdentity & { joined_at: string; latest_booking: string | null; booking_count: number }

export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const file = body instanceof File ? body : null
  const response = await fetch('/api' + path, {
    method,
    credentials: 'same-origin',
    headers: body === undefined ? undefined : { 'Content-Type': file?.type || 'application/json' },
    body: file ?? (body === undefined ? undefined : JSON.stringify(body)),
  }).catch(() => { throw new ApiError(0, '无法连接后端，请检查网络后重试。') })
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, typeof data?.detail === 'string' ? data.detail : '请求失败，请检查输入或稍后重试。')
  }
  return data as T
}

export function dayInStore(zone: string) {
  const parts = new Intl.DateTimeFormat('en', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date())
  return ['year', 'month', 'day'].map(type => parts.find(part => part.type === type)?.value).join('-')
}

export function timeRange(start: string, end: string) {
  return start.slice(11, 16) + '–' + end.slice(11, 16)
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : '操作失败，请重试。'
}
