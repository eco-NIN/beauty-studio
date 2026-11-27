const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')

function loadTarget(target) {
  const root = path.resolve(__dirname, '..', 'dist', target, 'mp-weixin')
  const vendor = require.resolve(path.join(root, 'common/vendor.js'))
  const storage = new Map([['beauty-studio:booking-demo:v1:bookings', 'legacy snapshot']])
  const navigation = []
  require.cache[vendor] = {
    exports: {
      index: {
        getStorageSync: key => structuredClone(storage.get(key)),
        setStorageSync: (key, value) => storage.set(key, structuredClone(value)),
        removeStorageSync: key => storage.delete(key),
        navigateTo: options => navigation.push(options.url),
        redirectTo: options => navigation.push('redirect:' + options.url),
        switchTab: options => {
          navigation.push('tab:' + options.url)
          options.success?.()
        },
      },
    },
  }

  const app = require(path.join(root, 'app.json'))
  assert.deepEqual(app.tabBar.list.map(item => item.text), ['首页', '预约', '我的'])
  assert(app.pages.includes('pages/orders/index'))
  assert(!app.tabBar.list.some(item => item.pagePath === 'pages/orders/index'))
  assert.equal(app.tabBar.list.some(item => item.pagePath.endsWith('schedule/index')), false)
  for (const tab of app.tabBar.list) {
    assert(fs.existsSync(path.join(root, tab.iconPath)))
    assert(fs.existsSync(path.join(root, tab.selectedIconPath)))
  }

  return {
    booking: require(path.join(root, 'services/booking.js')),
    orders: require(path.join(root, 'services/orders.js')),
    layout: require(path.join(root, 'services/home-layout.js')),
    session: require(path.join(root, 'services/booking-session.js')),
    storage,
    navigation,
  }
}

async function main() {
  const { booking, orders, layout, session, storage, navigation } = loadTarget('dev')
  assert.equal(booking.demoEnabled, true)
  assert.deepEqual(layout.resolveHomeLayout().map(item => item.type), ['brand', 'activity', 'featured'])
  const revised = layout.resolveHomeLayout({
    version: 1,
    modules: [
      { id: 'featured', type: 'featured', visible: true, title: '换个标题' },
      { id: 'brand', type: 'brand', visible: true },
      { id: 'activity', type: 'activity', visible: false },
    ],
  })
  assert.deepEqual(revised.map(item => item.id), ['featured', 'brand'])
  assert.equal(revised[0].title, '换个标题')
  assert.deepEqual(layout.resolveHomeLayout({ version: 7 }).map(item => item.type), ['brand', 'activity', 'featured'])
  assert.deepEqual(
    layout.resolveHomeLayout({ version: 1, modules: [{ id: 'x', type: 'unknown', visible: true }] }).map(item => item.type),
    ['brand', 'activity', 'featured'],
  )

  session.openSchedule({ projectId: 'hydration' })
  session.openSchedule({ therapistId: 'lily' })
  session.openSchedule()
  assert.deepEqual(navigation, [
    '/pages/schedule/index?projectId=hydration',
    '/pages/schedule/index?therapistId=lily',
    '/pages/schedule/index',
  ])
  session.openBookingResult(true)
  assert.equal(navigation.at(-1), '/pages/confirm/index')
  session.openBookingResult(false)
  assert.equal(navigation.at(-1), 'redirect:/pages/confirm/index')
  orders.openOrdersFromBooking()
  assert.deepEqual(navigation.slice(-2), ['tab:/pages/profile/index', '/pages/orders/index?filter=' + encodeURIComponent('全部')])
  const [day, nextDay] = booking.getDateOptions()
  assert.equal(day.id, '2026-11-24')
  assert.equal(nextDay.id, '2026-11-25')
  const weeks = booking.getBookingWeeks()
  assert(weeks.every(week => week.length === 7 && week[0].weekday === '周一' && week[6].weekday === '周日'))
  assert.deepEqual(weeks.flat().filter(day => day.available).map(day => day.id), booking.getDateOptions().map(day => day.id))
  assert.equal(weeks[0][1].lunar, '十六')
  assert.equal(weeks[1][0].lunar, '廿二')
  const hydration = await booking.listSlots(day.id, 'hydration')
  assert.deepEqual(hydration.map(slot => slot.remaining), [3, 0, 5, 1])
  const at14 = slots => slots.find(slot => slot.id === '14:00')
  assert.deepEqual(at14(hydration).therapistIds, [])
  assert.deepEqual(at14(await booking.listSlots(day.id, 'cleansing')).therapistIds, ['lily', 'amy'])

  booking.setDemoScenario('empty')
  assert.deepEqual(await booking.listServices(), [])
  booking.setDemoScenario('network')
  await assert.rejects(booking.listServices(), { code: 'unavailable' })
  assert.equal((await booking.listServices()).length, 3)
  booking.setDemoScenario('full')
  assert((await booking.listSlots(day.id, 'hydration')).every(slot => slot.remaining === 0))
  booking.setDemoScenario('normal')

  const draft = {
    requestId: 'check-create', date: day.id, serviceId: 'hydration',
    therapistId: 'lily', slotId: '10:00', note: ' 演示备注 ',
  }
  await assert.rejects(booking.submitBooking(draft), { code: 'signed-out' })
  await booking.signIn('customer')
  booking.setDemoScenario('conflict')
  await assert.rejects(booking.submitBooking(draft), { code: 'conflict' })
  assert.deepEqual(await booking.listMyBookings(), [])
  assert.equal((await booking.listSlots(day.id, 'hydration'))[0].remaining, 0)
  booking.setDemoScenario('normal')
  const [first, duplicate] = await Promise.all([booking.submitBooking(draft), booking.submitBooking(draft)])
  assert.equal(first.id, duplicate.id)
  assert.equal(first.note, '演示备注')
  assert.equal((await booking.listMyBookings()).length, 1)
  assert.equal((await booking.listSlots(day.id, 'hydration'))[0].remaining, 2)
  assert.equal((await booking.listSlots(day.id, 'hydration', first.id))[0].remaining, 3)
  const edited = await booking.submitBooking({ ...draft, requestId: 'check-edit', bookingId: first.id, date: nextDay.id })
  assert.equal(edited.id, first.id)
  assert.equal((await booking.listMyBookings())[0].date, nextDay.id)
  assert.equal((await booking.listSlots(day.id, 'hydration'))[0].remaining, 3)

  const combined = await orders.listOrderRecords()
  const paidOrders = combined.filter(record => record.kind === 'purchase').map(record => record.item)
  assert(paidOrders.every(order => order.id !== edited.id))
  assert.equal((await orders.getOrder(paidOrders[0].id)).number, paidOrders[0].number)
  assert.deepEqual(combined[0], { kind: 'booking', item: edited })
  assert.equal(combined.length, 4)
  assert.deepEqual(orders.filterOrderRecords(combined, '待服务').map(record => record.kind), ['booking', 'purchase'])
  assert.deepEqual(orders.filterOrderRecords(combined, '待评价').map(record => record.kind), ['purchase'])
  assert.deepEqual(orders.filterOrderRecords(combined, '退款售后'), [])
  for (const status of orders.orderFilters) {
    orders.openOrders(status)
    const url = new URL(navigation.at(-1), 'https://test.invalid')
    assert.equal(url.pathname, '/pages/orders/index')
    assert.equal(url.searchParams.get('filter'), status)
    assert.equal(orders.parseOrderFilter(url.searchParams.get('filter')), status)
    assert.equal(orders.parseOrderFilter(encodeURIComponent(status)), status)
  }
  assert.equal(orders.parseOrderFilter(undefined), '全部')
  assert.equal(orders.parseOrderFilter('unknown'), '全部')
  await booking.signIn('staff')
  assert.deepEqual(await booking.listMyBookings(), [])
  assert.deepEqual(await orders.listOrderRecords(), [])
  await assert.rejects(booking.cancelBooking(edited.id), { code: 'unavailable' })

  // A window with only one remaining space must admit one booking, even with two eligible staff.
  const lastSpace = { serviceId: 'cleansing', date: day.id, slotId: '16:00', note: '' }
  const attempts = await Promise.allSettled([
    booking.submitBooking({ ...lastSpace, requestId: 'capacity-a', therapistId: 'lily' }),
    booking.submitBooking({ ...lastSpace, requestId: 'capacity-b', therapistId: 'amy' }),
  ])
  assert.equal(attempts.filter(result => result.status === 'fulfilled').length, 1)
  assert.equal(attempts.find(result => result.status === 'rejected').reason.code, 'conflict')
  assert.equal((await booking.listSlots(day.id, 'cleansing')).at(-1).remaining, 0)

  await booking.signIn('customer')
  await booking.cancelBooking(edited.id)
  assert.equal((await booking.listMyBookings())[0].status, '已取消')
  assert.deepEqual(orders.filterOrderRecords(await orders.listOrderRecords(), '已取消').map(record => record.item.id), [edited.id])
  assert.equal((await booking.listSlots(nextDay.id, 'hydration'))[0].remaining, 3)
  assert.equal(storage.get('beauty-studio:booking-demo:v1:bookings'), 'legacy snapshot')
  await booking.signIn('owner')
  assert.equal(booking.getProfile().role, 'owner')
  booking.signOut()
  assert.equal(booking.getProfile(), null)
  assert.deepEqual(await orders.listOrderRecords(), [])

  const release = loadTarget('build').booking
  assert.equal(release.demoEnabled, false)
  assert.deepEqual(await release.listServices(), [])
  await assert.rejects(release.signIn('customer'), { code: 'unavailable' })
  console.log('V3 demo verified: tabs, layouts, preselection routes, cascade, errors, capacity, retry, remap, cancellation, separation and release gates.')
}

main().catch(error => {
  console.error(error)
  process.exitCode = 1
})
