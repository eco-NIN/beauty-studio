const assert = require('node:assert/strict')
const { resolve } = require('node:path')
const { bindings, component, until } = require('./mini-program-view.cjs')

const [build, origin] = process.argv.slice(2)
if (!build || !origin) throw new Error('Pass the mini program build directory and the smoke server origin.')
const root = resolve(build)
const vendor = require.resolve(resolve(root, 'common/vendor.js'))
const storage = new Map()
const navigation = []
let identity = 'owner'
let loseBookingResponse = false
require.cache[vendor] = {
  exports: {
    ...bindings,
    index: {
      getStorageSync: key => storage.get(key),
      setStorageSync: (key, value) => storage.set(key, value),
      removeStorageSync: key => storage.delete(key),
      login: options => options.success({ code: identity }),
      navigateTo: options => navigation.push(options.url),
      redirectTo: options => navigation.push('redirect:' + options.url),
      navigateBack: () => navigation.push('back'),
      showToast() {},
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

function formProps(page) {
  page.show()
  const props = Object.values(page.read()).find(value => value && typeof value.activation === 'number')
  assert(props, 'Booking page must render its form')
  return Object.fromEntries(Object.entries(props).map(([name, value]) =>
    [name.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase()), value]))
}

async function selectDay(form, today, date) {
  const week = calendar.liveWeekOffset(today, date)
  for (let offset = 0; offset < week; offset++) {
    const next = await until(() => form.button('下一周 ›'), 'next calendar week')
    next.press()
  }
  const day = await until(() => form.row('date-choice', date), 'arrival date ' + date)
  day.tap()
}

async function verifyBookingPages(project, today, firstDay, firstSlot, secondDay, secondSlot, manage, cookie) {
  const tabs = require(resolve(root, 'app.json')).tabBar.list
  assert.deepEqual(tabs.map(tab => tab.pagePath), ['pages/index/index', 'pages/appointments/index', 'pages/profile/index'])
  await booking.signOut()
  const detail = component(root, 'pages/service-detail/index')
  detail.load({ id: project.id })
  const reserve = await until(() => detail.button('立即预约 ›'), 'service details')
  reserve.press()
  const destination = new URL(navigation.at(-1), 'https://mini.invalid')
  assert.equal(destination.pathname, '/pages/schedule/index')
  assert.equal(destination.searchParams.get('projectId'), project.id)

  const schedule = component(root, 'pages/schedule/index')
  schedule.load(Object.fromEntries(destination.searchParams))
  const props = formProps(schedule)
  const form = component(root, 'components/BookingForm', props, event => {
    if (event === 'completed') session.openBookingResult(false)
  })
  const selectedProject = await until(() => form.row('project-choice', project.id), 'preselected project')
  assert.equal(selectedProject.selected, true)
  await selectDay(form, today, firstDay)
  const slot = await until(() => form.row('slot-choice', firstSlot), 'arrival window')
  slot.tap()
  await form.button('确认预约').press()
  assert.equal(navigation.at(-1), '/pages/login/index')
  const login = component(root, 'pages/login/index')
  await login.button('微信登录').press()
  assert.equal(navigation.at(-1), 'back')
  Object.assign(props, formProps(schedule))
  form.show()
  const confirm = await until(() => {
    const button = form.button('确认预约')
    return button && !button.props.disabled ? button : null
  }, 'enabled confirmation after login')
  assert.equal(form.row('slot-choice', firstSlot).selected, true)
  loseBookingResponse = true
  await confirm.press()
  assert.equal(form.button('确认预约').props.disabled, true)
  await form.button('重试上次提交').press()
  assert.equal(navigation.at(-1), 'redirect:/pages/confirm/index')
  assert.equal(session.lastSubmittedBooking().slot.id, firstSlot)

  const tab = component(root, 'pages/appointments/index')
  const tabForm = component(root, 'components/BookingForm', formProps(tab), event => {
    if (event === 'completed') session.openBookingResult(true)
  })
  const blankProject = await until(() => tabForm.row('project-choice', project.id), 'unselected project')
  assert.equal(blankProject.selected, false)
  blankProject.tap()
  await selectDay(tabForm, today, secondDay)
  const nextSlot = await until(() => tabForm.row('slot-choice', secondSlot), 'second arrival window')
  assert.equal(nextSlot.disabled, false)
  await request(manage + '/slots/' + secondSlot, 'PUT', { capacity: 1, is_open: false }, cookie)
  await tabForm.button('刷新时段').press()
  assert.equal(tabForm.row('slot-choice', secondSlot).disabled, true)
  await request(manage + '/slots/' + secondSlot, 'PUT', { capacity: 1, is_open: true }, cookie)
  await tabForm.button('刷新时段').press()
  assert.equal(tabForm.row('slot-choice', secondSlot).disabled, false)
  tabForm.row('slot-choice', secondSlot).tap()
  await tabForm.button('确认预约').press()
  assert.equal(navigation.at(-1), '/pages/confirm/index')
  assert.equal(session.lastSubmittedBooking().slot.id, secondSlot)
  assert.equal(tabForm.row('project-choice', project.id).selected, false)
}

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
  await auth.saveRealName('测试店主')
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
  await auth.saveRealName('测试顾客')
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
  await verifyBookingPages(project, today, first, slots.ids[0], second, slots.ids[1], store, cookie)
  const board = await request(store + '/bookings' + range, 'GET', undefined, cookie)
  assert.equal(board.data.filter(row => row.status === 'scheduled').length, 2)
  console.log('Mini program build ↔ FastAPI ↔ PostgreSQL: manager login, publish, book, replay, reschedule, cancel.')
  console.log('Compiled page bindings: detail preselection, login return, retry, tab booking and confirmation navigation.')
}

verify().catch(error => { console.error(error); process.exitCode = 1 })
