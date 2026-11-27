import { type Booking, getProfile, demoEnabled, listMyBookings } from './booking'
import { type Service, brand, services } from './catalog'

export const orderStatuses = ['待服务', '待评价', '已完成', '退款售后'] as const
export type OrderStatus = typeof orderStatuses[number]
export const orderFilters = ['全部', ...orderStatuses, '已取消'] as const
export type OrderFilter = typeof orderFilters[number]

export interface Order {
  id: string
  number: string
  service: Service
  date: string
  time: string
  therapist: string
  storeName: string
  status: OrderStatus
}

const examples: readonly Order[] = [
  { id: 'demo-order-1', number: 'YY20261125-01', service: services[0], date: '2026-11-25', time: '14:00–16:00',
    therapist: '小雅', storeName: brand.storeName, status: '待服务' },
  { id: 'demo-order-2', number: 'YY20261116-02', service: services[1], date: '2026-11-16', time: '10:00–12:00',
    therapist: '阿美', storeName: brand.storeName, status: '待评价' },
  { id: 'demo-order-3', number: 'YY20261112-03', service: services[2], date: '2026-11-12', time: '10:00–12:00',
    therapist: '阿美', storeName: brand.storeName, status: '已完成' },
]

export function openOrders(filter: OrderFilter) {
  uni.navigateTo({ url: '/pages/orders/index?filter=' + encodeURIComponent(filter) })
}

export function openOrdersFromBooking() {
  uni.switchTab({ url: '/pages/profile/index', success: () => openOrders('全部') })
}

export function parseOrderFilter(value: unknown): OrderFilter {
  return orderFilters.find(status => value === status || value === encodeURIComponent(status)) ?? '全部'
}

async function listOrders() {
  return demoEnabled && getProfile()?.role === 'customer' ? examples : []
}

export async function getOrder(id: string) {
  return (await listOrders()).find(order => order.id === id) ?? null
}

export type OrderRecord = { kind: 'booking'; item: Booking } | { kind: 'purchase'; item: Order }

export async function listOrderRecords(): Promise<OrderRecord[]> {
  const ownerId = getProfile()?.id
  if (!ownerId) return []
  const [bookings, orders] = await Promise.all([listMyBookings(), listOrders()])
  if (getProfile()?.id !== ownerId) return []
  return [
    ...bookings.map(item => ({ kind: 'booking' as const, item })),
    ...orders.map(item => ({ kind: 'purchase' as const, item })),
  ]
}

export function filterOrderRecords(records: readonly OrderRecord[], filter: OrderFilter) {
  return filter === '全部' ? records : records.filter(record => record.item.status === filter)
}
