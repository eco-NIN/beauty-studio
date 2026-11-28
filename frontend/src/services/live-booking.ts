import { ApiError, api, apiProfile, bookingStorageScope, storePath } from './api'
import type { Booking, BookingDraft, BookingStatus, Slot } from './booking'
import type { Service } from './catalog'
import { resolveMedia } from './trial-media'

type ServiceRow = {
  id: string; name: string; description: string; cover: string; price_cents: number; duration_minutes: number
  steps?: string[]; step_images?: string[]; featured_enabled?: boolean
  featured_title?: string; featured_description?: string; featured_image?: string
}
type SlotRow = { id: string; starts_at: string; ends_at: string; remaining: number; status: 'available' | 'full' | 'closed'; in_progress?: boolean; closed_reason?: string | null }
type BookingRow = {
  id: string; service_id: string; service_name: string; price_cents: number; duration_minutes: number;
  slot_id: string; starts_at: string; ends_at: string; status: 'scheduled' | 'completed' | 'cancelled';
  store_name: string; note: string; arrive_by?: string | null;
}
const statuses: Record<BookingRow['status'], BookingStatus> = {
  scheduled: '待服务', completed: '已完成', cancelled: '已取消',
}
const fallbackCover = '/static/v3/booking-silk.jpg'
const weekdays = ['日', '一', '二', '三', '四', '五', '六']

function windowLabel(start: string, end: string) {
  return start.slice(11, 16) + '–' + end.slice(11, 16)
}

export async function liveServices(): Promise<Service[]> {
  const rows = await api<ServiceRow[]>(storePath + '/services')
  return Promise.all(rows.map(async row => {
    const isFeatured = row.featured_enabled ?? !!row.featured_title
    const [cover, stepImages, featuredImage] = await Promise.all([
      resolveMedia(row.cover),
      Promise.all((row.step_images || []).map(resolveMedia)),
      isFeatured ? resolveMedia(row.featured_image || row.cover) : '',
    ])
    return {
      id: row.id, name: row.name, summary: row.description, priceCents: row.price_cents,
      durationMinutes: row.duration_minutes, cover: cover || fallbackCover, steps: row.steps || [], stepImages,
      featured: isFeatured ? {
        title: row.featured_title || row.name, description: row.featured_description || row.description || '查看护理内容',
        image: featuredImage || '/static/v3/season-banner.jpg', projectId: row.id,
      } : undefined,
    }
  }))
}

export async function liveSlots(day: string, projectId: string): Promise<Slot[]> {
  if (!day) return []
  const service = projectId ? '&service_id=' + encodeURIComponent(projectId) : ''
  const rows = await api<SlotRow[]>(storePath + '/slots?first=' + encodeURIComponent(day) + '&last=' + encodeURIComponent(day) + service)
  return rows.map(row => ({
    id: row.id, label: windowLabel(row.starts_at, row.ends_at), remaining: row.remaining,
    status: row.status, inProgress: row.in_progress, closedReason: row.closed_reason ?? undefined, therapistIds: [],
  }))
}

export function liveToday() {
  return api<{ today: string }>(storePath).then(store => store.today)
}

const dayMs = 86_400_000

export function liveWeek(today: string, offset: number) {
  const first = new Date(today + 'T00:00:00Z')
  const monday = first.getTime() - (first.getUTCDay() + 6) % 7 * dayMs
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(monday + (offset * 7 + index) * dayMs)
    const id = date.toISOString().slice(0, 10)
    return { id, weekday: '周' + weekdays[date.getUTCDay()], label: (date.getUTCMonth() + 1) + '/' + date.getUTCDate(),
      available: id >= today, lunar: '' }
  })
}

export function liveWeekOffset(today: string, appointmentDay: string) {
  const monday = Date.parse(liveWeek(today, 0)[0].id + 'T00:00:00Z')
  return Math.max(0, Math.floor((Date.parse(appointmentDay + 'T00:00:00Z') - monday) / (7 * dayMs)))
}

export const bookingPath = storePath + '/bookings'

export function bookingFromApi(row: BookingRow, ownerId: string): Booking {
  return {
    id: row.id, ownerId, storeName: row.store_name, note: row.note, status: statuses[row.status],
    date: row.starts_at.slice(0, 10), startsAt: row.starts_at, changesUntil: row.arrive_by || row.starts_at, arriveBy: row.arrive_by?.slice(11, 16),
    service: { id: row.service_id, name: row.service_name, summary: '', priceCents: row.price_cents,
      durationMinutes: row.duration_minutes, cover: fallbackCover, steps: [] },
    slot: { id: row.slot_id, label: windowLabel(row.starts_at, row.ends_at), remaining: 0, therapistIds: [] },
    therapist: { id: '', name: '门店安排', portrait: '', years: 0, specialty: '', categories: [], projects: [] },
  }
}

export async function readLiveBookings(ownerId: string): Promise<Booking[]> {
  const rows = await api<BookingRow[]>(bookingPath, 'GET', undefined, true)
  return rows.map(row => bookingFromApi(row, ownerId))
}

export async function readLiveBooking(id: string, ownerId: string) {
  const row = await api<BookingRow>(bookingPath + '/' + encodeURIComponent(id), 'GET', undefined, true)
  return bookingFromApi(row, ownerId)
}

function pendingKey(ownerId: string) {
  return 'suyantang:pending-booking:v1:' + bookingStorageScope + ':' + ownerId
}

export function pendingLiveBooking(): BookingDraft | null {
  const ownerId = apiProfile()?.id
  return ownerId ? uni.getStorageSync(pendingKey(ownerId)) || null : null
}

export async function writeLiveBooking(draft: BookingDraft, ownerId: string) {
  const key = pendingKey(ownerId)
  const previous: BookingDraft | undefined = uni.getStorageSync(key)
  if (previous && JSON.stringify(previous) !== JSON.stringify(draft)) {
    throw new ApiError(0, '请先确认上次预约的提交结果。')
  }
  uni.setStorageSync(key, draft)
  const body = { request_id: draft.requestId, slot_id: draft.slotId, note: draft.note.trim() }
  const path = draft.bookingId ? bookingPath + '/' + encodeURIComponent(draft.bookingId) + '/move' : bookingPath
  function clearPending() {
    const current: BookingDraft | undefined = uni.getStorageSync(key)
    if (current?.requestId === draft.requestId) uni.removeStorageSync(key)
  }
  try {
    const data = await api<BookingRow>(path, 'POST', draft.bookingId ? body : { ...body, service_id: draft.serviceId }, true)
    const booking = bookingFromApi(data, ownerId)
    clearPending()
    return booking
  } catch (error) {
    // A connection failure or 5xx may happen after the server commits. Replay the same request.
    if (error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 401) {
      clearPending()
    }
    throw error
  }
}
