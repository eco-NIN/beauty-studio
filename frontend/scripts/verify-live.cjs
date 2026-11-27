const assert = require('node:assert/strict')
const { resolve } = require('node:path')

const [build, origin] = process.argv.slice(2)
if (!build || !origin) throw new Error('Pass the mini program build directory and the smoke server origin.')
const root = resolve(build)
const vendor = require.resolve(resolve(root, 'common/vendor.js'))
const storage = new Map()
let identity = 'owner'
let loseBookingResponse = false
require.cache[vendor] = {
  exports: {
    index: {
      getStorageSync: key => storage.get(key),
      setStorageSync: (key, value) => storage.set(key, value),
      removeStorageSync: key => storage.delete(key),
      login: options => options.success({ code: identity }),
      request({ url, method, header, data, success, fail }) {
        assert.equal(new URL(url).origin, origin)
        const headers = { ...header }
        if (method === 'POST') headers['Content-Type'] = 'application/json'
        fetch(url, { method, headers, body: method === 'POST' ? JSON.stringify(data) : undefined })
          .then(async response => {
            if (loseBookingResponse && method === 'POST' && url.endsWith('/bookings') && response.status === 201) {
              loseBookingResponse = false
              await response.text()
              fail()
              return
            }
            success({ statusCode: response.status, data: response.status === 204 ? undefined : await response.json() })
          }, fail)
      },
    },
  },
}

const auth = require(resolve(root, 'services/api.js'))
const booking = require(resolve(root, 'services/booking.js'))
const session = require(resolve(root, 'services/booking-session.js'))
const calendar = require(resolve(root, 'services/live-booking.js'))
const orders = require(resolve(root, 'services/orders.js'))

async function request(path, method = 'GET', body, cookie) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (cookie) headers.Cookie = cookie
  const response = await fetch(origin + '/api' + path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data = response.status === 204 ? undefined : await response.json()
  assert(response.ok, method + ' ' + path + ' ' + JSON.stringify(data))
  return { data, cookie: response.headers.get('set-cookie')?.split(';')[0] }
}

async function verify() {
  assert.equal(auth.backendEnabled, true)
  assert.equal(booking.demoEnabled, false)
  const owner = await auth.signInWithWechat()
  assert.equal(owner.role, 'owner')
  const { data: challenge } = await request('/auth/manager/start', 'POST')
  await auth.approveManager(challenge.code)
  const { data: manager, cookie } = await request('/auth/manager/exchange', 'POST', { browser_key: challenge.browser_key })
  assert.equal(manager.profile.id, owner.id)
  assert(cookie)
  const store = '/manage/stores/' + manager.profile.memberships[0].store_id

  const info = await request('/stores/suyantang-live-smoke')
  const today = await calendar.liveToday()
  assert.equal(today, info.data.today)
  const [first, second] = [2, 3].map(offset =>
    new Date(Date.parse(today + 'T00:00:00Z') + offset * 86_400_000).toISOString().slice(0, 10))
  const week = calendar.liveWeek(today, calendar.liveWeekOffset(today, first))
  assert(week.some(day => day.id === first && day.available))

  const service = { name: '试用护理', duration_minutes: 60, price_cents: 29800 }
  const { data: project } = await request(store + '/services', 'POST', service, cookie)
  const { data: slots } = await request(store + '/slots', 'POST', {
    dates: [first, second], starts_at: '10:00', ends_at: '12:00', capacity: 1,
  }, cookie)
  const range = '?first=' + first + '&last=' + second

  await booking.signOut()
  assert.equal(booking.getProfile(), null)
  identity = 'customer'
  const customer = await auth.signInWithWechat()
  assert.equal(customer.role, 'customer')
  assert.equal((await booking.getService(project.id)).name, service.name)
  const openSlots = await booking.listSlots(first, project.id)
  assert.equal(openSlots[0].remaining, 1)
  const draft = { requestId: session.newRequestId(), serviceId: project.id, date: first,
    slotId: slots.ids[0], therapistId: '', note: '试用验证' }
  loseBookingResponse = true
  await assert.rejects(booking.submitBooking(draft), { status: 0 })
  assert.deepEqual(calendar.pendingLiveBooking(), draft)
  assert.equal((await booking.listSlots(first, project.id))[0].status, 'full')
  await assert.rejects(booking.submitBooking({ ...draft, requestId: session.newRequestId(), slotId: slots.ids[1] }),
    /请先确认上次预约的提交结果/)
  await booking.signOut()
  assert.equal(calendar.pendingLiveBooking(), null)
  identity = 'visitor'
  await auth.signInWithWechat()
  assert.equal(calendar.pendingLiveBooking(), null)
  await booking.signOut()
  identity = 'customer'
  await auth.signInWithWechat()
  const created = await booking.submitBooking(calendar.pendingLiveBooking())
  assert.equal(calendar.pendingLiveBooking(), null)
  assert.equal(created.ownerId, customer.id)
  assert.equal(created.therapist.name, '门店安排')
  assert.equal(created.slot.label, '10:00–12:00')
  assert.equal((await booking.submitBooking(draft)).id, created.id)
  assert.equal((await booking.listSlots(first, project.id))[0].status, 'full')
  assert.equal((await orders.listOrderRecords())[0].item.id, created.id)
  assert.equal((await request(store + '/bookings' + range, 'GET', undefined, cookie)).data[0].id, created.id)

  await request(store + '/services/' + project.id, 'PUT', { ...service, price_cents: 32800 }, cookie)
  assert.equal((await booking.getService(project.id)).priceCents, 32800)
  const moved = await booking.submitBooking({
    ...draft, requestId: session.newRequestId(), bookingId: created.id, date: second, slotId: slots.ids[1],
  })
  assert.equal(moved.id, created.id)
  assert.equal(moved.date, second)
  assert.equal(moved.service.priceCents, 29800)
  assert.equal((await booking.listSlots(first, project.id))[0].remaining, 1)
  await booking.cancelBooking(moved.id)
  assert.equal((await booking.getBooking(moved.id)).status, '已取消')
  assert.equal((await request(store + '/bookings' + range, 'GET', undefined, cookie)).data[0].status, 'cancelled')
  assert.equal((await booking.listSlots(second, project.id))[0].remaining, 1)
  console.log('Mini program build ↔ FastAPI ↔ PostgreSQL: manager login, publish, book, replay, reschedule, cancel.')
}

verify().catch(error => { console.error(error); process.exitCode = 1 })
