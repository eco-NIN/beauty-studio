import { type Booking } from './booking'

let latest: Booking | null = null
let sequence = 0

export function newRequestId() {
  sequence += 1
  return Date.now().toString(36) + '-' + sequence
}

export function finishBooking(booking: Booking) { latest = booking }
export function lastSubmittedBooking() { return latest }

export function openSchedule(options: { projectId?: string; therapistId?: string; bookingId?: string } = {}) {
  const query = Object.entries(options)
    .filter((entry): entry is [string, string] => !!entry[1])
    .map(([key, value]) => key + '=' + encodeURIComponent(value))
  uni.navigateTo({ url: '/pages/schedule/index' + (query.length ? '?' + query.join('&') : '') })
}
