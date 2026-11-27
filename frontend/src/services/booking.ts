import { type Service, type Therapist, advisors, brand, seasonalActivity, services } from './catalog'
import { ApiError, api, apiProfile, apiSignOut, backendEnabled } from './api'
import { bookingPath, liveServices, liveSlots, readLiveBooking, readLiveBookings, writeLiveBooking } from './live-booking'

export const demoEnabled = !backendEnabled && (import.meta.env.DEV || import.meta.env.VITE_ENABLE_DEMO === 'true')
export type Role = 'owner' | 'staff' | 'customer'
export const roleLabels: Record<Role, string> = { owner: '店主', staff: '店员', customer: '顾客' }
export type DemoScenario = 'normal' | 'empty' | 'network' | 'full' | 'conflict'
export type BookingStatus = '待服务' | '已完成' | '已取消'

export interface Profile {
  id: string
  name: string
  role: Role
}

export interface Slot {
  id: string
  label: string
  remaining: number
  therapistIds: readonly string[]
  status?: 'available' | 'full' | 'closed'
}

export interface BookingDraft {
  requestId: string
  serviceId: string
  date: string
  slotId: string
  therapistId: string
  note: string
  bookingId?: string
}

export interface Booking {
  id: string
  ownerId: string
  service: Service
  date: string
  slot: Slot
  therapist: Therapist
  storeName: string
  status: BookingStatus
  note: string
  startsAt?: string
}

type Ledger = { bookings: Booking[]; requests: Record<string, Booking> }
type BookingErrorCode = 'signed-out' | 'conflict' | 'unavailable'

export class BookingError extends Error {
  constructor(public readonly code: BookingErrorCode, message: string) {
    super(message)
  }
}

const profiles: Record<Role, Profile> = {
  customer: { id: 'customer', name: '顾客账号', role: 'customer' },
  staff: { id: 'staff', name: '店员账号', role: 'staff' },
  owner: { id: 'owner', name: '店主账号', role: 'owner' },
}
const prefix = 'beauty-studio:v3-demo:v1'
const windows = [
  { id: '10:00', label: '10:00–12:00', occupied: 2 },
  { id: '12:00', label: '12:00–14:00', occupied: 5 },
  { id: '14:00', label: '14:00–16:00', occupied: 0 },
  { id: '16:00', label: '16:00–18:00', occupied: 4 },
]
const capacity = 5
const weekdays = ['日', '一', '二', '三', '四', '五', '六']
let scenario: DemoScenario = 'normal'
let blocked: { date: string; slotId: string } | null = null

export function getDemoScenario() { return scenario }
export function setDemoScenario(value: DemoScenario) {
  if (!demoEnabled) return
  scenario = value
  blocked = null
}

function requireDemo() {
  if (!demoEnabled) throw new BookingError('unavailable', '功能暂未开放。')
}

async function request() {
  await new Promise<void>(resolve => setTimeout(resolve, 180))
  if (scenario === 'network') {
    scenario = 'normal'
    throw new BookingError('unavailable', '暂时无法加载，请重试。')
  }
}

export function getProfile(): Profile | null {
  if (backendEnabled) return apiProfile()
  if (!demoEnabled) return null
  const role: unknown = uni.getStorageSync(prefix + ':role')
  return role === 'customer' || role === 'staff' || role === 'owner' ? profiles[role] : null
}

export async function signIn(role: Role) {
  requireDemo()
  await request()
  uni.setStorageSync(prefix + ':role', role)
  return profiles[role]
}

export function signOut() {
  if (backendEnabled) return apiSignOut()
  if (demoEnabled) uni.removeStorageSync(prefix + ':role')
}

function ledger(): Ledger {
  const stored = uni.getStorageSync(prefix + ':ledger')
  return stored && Array.isArray(stored.bookings) && stored.requests
    ? stored : { bookings: [], requests: {} }
}

function currentProfile() {
  const profile = getProfile()
  if (!profile) throw new BookingError('signed-out', '请先登录。')
  return profile
}

async function requestAsCurrentProfile() {
  const profile = currentProfile()
  await request()
  if (getProfile()?.id !== profile.id) {
    throw new BookingError('signed-out', '登录身份已变更，请返回后重试。')
  }
  return profile
}

function save(data: Ledger) {
  uni.setStorageSync(prefix + ':ledger', data)
}

export async function listActivities() {
  if (!demoEnabled) return []
  await request()
  return scenario === 'empty' ? [] : [seasonalActivity]
}

export async function listServices() {
  if (backendEnabled) return liveServices()
  if (!demoEnabled) return []
  await request()
  return scenario === 'empty' ? [] : services
}

export async function getService(id: string) {
  return (await listServices()).find(service => service.id === id) ?? null
}

export async function listTherapists() {
  if (!demoEnabled) return []
  await request()
  return scenario === 'empty' ? [] : advisors
}

export function getDateOptions() {
  return Array.from({ length: 7 }, (_, i) => {
    const day = 24 + i
    const id = '2026-11-' + day
    return { id, label: '11/' + day, weekday: '周' + weekdays[new Date(2026, 10, day).getDay()] }
  })
}

// Demo lunar dates for the two weeks that contain the bookable November fixture.
const demoLunarDays = ['十五', '十六', '十七', '十八', '十九', '二十', '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八']

export function getBookingWeeks() {
  const available = new Set(getDateOptions().map(day => day.id))
  return [0, 7].map(offset => Array.from({ length: 7 }, (_, index) => {
    const day = new Date(Date.UTC(2026, 10, 23 + offset + index))
    const id = day.toISOString().slice(0, 10)
    return {
      id,
      label: String(day.getUTCMonth() + 1) + '/' + day.getUTCDate(),
      weekday: '周' + weekdays[day.getUTCDay()],
      lunar: demoLunarDays[offset + index],
      available: available.has(id),
    }
  }))
}

export function formatBookingDate(date: string) {
  const [year, month, day] = date.split('-').map(Number)
  return month + '月' + day + '日 周' + weekdays[new Date(year, month - 1, day).getDay()]
}

function availability(date: string, service: Service | undefined, entries: Booking[], editingId: string | undefined): Slot[] {
  if (!getDateOptions().some(day => day.id === date)) return []
  return windows.map(window => {
    const bookings = entries.filter(item =>
      item.date === date && item.slot.id === window.id && item.id !== editingId && item.status === '待服务',
    )
    const therapistIds = advisors.filter(therapist => {
      const availableMinutes = therapist.id === 'lily' && window.id === '14:00' ? 90 : 120
      return (!service || (therapist.projects.includes(service.id) && service.durationMinutes <= availableMinutes))
        && !bookings.some(item => item.therapist.id === therapist.id)
    }).map(therapist => therapist.id)
    const temporarilyFull = scenario === 'full' || (blocked?.date === date && blocked.slotId === window.id)
    return {
      id: window.id, label: window.label, remaining: temporarilyFull ? 0 : Math.max(0, capacity - window.occupied - bookings.length),
      therapistIds: temporarilyFull ? [] : therapistIds,
    }
  })
}

export async function listSlots(date: string, projectId: string, editingId?: string): Promise<readonly Slot[]> {
  if (backendEnabled) return liveSlots(date)
  if (!demoEnabled) return []
  await request()
  if (scenario === 'empty') return []
  const entries = ledger().bookings
  const owned = entries.find(item => item.id === editingId && item.ownerId === getProfile()?.id && item.status === '待服务')
  return availability(date, services.find(item => item.id === projectId), entries, owned?.id)
}

export async function getBooking(id: string) {
  if (backendEnabled) {
    try { return await readLiveBooking(id, currentProfile().id) }
    catch (error) { if (error instanceof ApiError && error.status === 404) return null; throw error }
  }
  if (!demoEnabled) return null
  await request()
  const ownerId = getProfile()?.id
  return ledger().bookings.find(item => item.id === id && item.ownerId === ownerId) ?? null
}

export async function listMyBookings() {
  const ownerId = getProfile()?.id
  if (!ownerId) return []
  if (backendEnabled) return readLiveBookings(ownerId)
  await request()
  return ledger().bookings.filter(booking => booking.ownerId === ownerId)
}

export async function submitBooking(draft: BookingDraft): Promise<Booking> {
  if (backendEnabled) {
    const { id } = currentProfile()
    const body = { request_id: draft.requestId, slot_id: draft.slotId, note: draft.note.trim() }
    try {
      return await writeLiveBooking(draft.bookingId, draft.bookingId ? body : { ...body, service_id: draft.serviceId }, id)
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) throw new BookingError('conflict', error.message)
      if (error instanceof ApiError && error.status === 401) throw new BookingError('signed-out', error.message)
      throw error
    }
  }
  requireDemo()
  const profile = await requestAsCurrentProfile()
  const data = ledger()
  const key = profile.id + ':' + draft.requestId
  if (data.requests[key]) return data.requests[key]

  const previous = draft.bookingId ? data.bookings.find(item => item.id === draft.bookingId && item.ownerId === profile.id) : undefined
  if (draft.bookingId && previous?.status !== '待服务') {
    throw new BookingError('unavailable', '这条预约已无法改约。')
  }
  if (scenario === 'conflict') {
    scenario = 'normal'
    blocked = { date: draft.date, slotId: draft.slotId }
  }
  const service = services.find(item => item.id === draft.serviceId)
  const slot = availability(draft.date, service, data.bookings, previous?.id).find(item => item.id === draft.slotId)
  const therapist = advisors.find(item => item.id === (draft.therapistId || slot?.therapistIds[0]))
  if (!service || !slot || !slot.remaining || !therapist || !slot.therapistIds.includes(therapist.id)) {
    throw new BookingError('conflict', '时段或技师已不可用，请重新选择。')
  }

  const booking: Booking = {
    id: previous?.id ?? 'booking-' + draft.requestId, ownerId: profile.id, service, date: draft.date, slot,
    therapist, storeName: brand.storeName, status: '待服务', note: draft.note.trim().slice(0, 200),
  }
  data.bookings = [booking, ...data.bookings.filter(item => item.id !== booking.id)]
  data.requests[key] = booking
  save(data)
  return booking
}

export async function cancelBooking(id: string) {
  if (backendEnabled) {
    await api(bookingPath + '/' + encodeURIComponent(id) + '/cancel', 'POST', {}, true)
    return
  }
  requireDemo()
  const { id: ownerId } = await requestAsCurrentProfile()
  const data = ledger()
  const target = data.bookings.find(item => item.id === id && item.ownerId === ownerId)
  if (!target || target.status !== '待服务') throw new BookingError('unavailable', '此预约已无法取消。')
  data.bookings = data.bookings.map(item => item.id === id ? { ...item, status: '已取消' } : item)
  save(data)
}
