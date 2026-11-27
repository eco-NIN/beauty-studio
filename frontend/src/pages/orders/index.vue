<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import BookingCard from '../../components/BookingCard.vue'
import LoadState from '../../components/LoadState.vue'
import OrderCard from '../../components/OrderCard.vue'
import PageIntro from '../../components/PageIntro.vue'
import UiButton from '../../components/UiButton.vue'
import { type Booking, cancelBooking, demoEnabled, getProfile } from '../../services/booking'
import { backendEnabled } from '../../services/api'
import { lastSubmittedBooking, openSchedule } from '../../services/booking-session'
import { type OrderFilter, type OrderRecord, filterOrderRecords, listOrderRecords, orderFilters, parseOrderFilter } from '../../services/orders'
import { brand } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

const filter = ref<OrderFilter>('全部')
const signedIn = ref(false)
const busy = ref('')
const highlightedId = ref('')
const { data, loading, error, load } = useLoad<readonly OrderRecord[]>([])
const visible = computed(() => filterOrderRecords(data.value, filter.value))
const filters = backendEnabled ? orderFilters.filter(item => item !== '待评价' && item !== '退款售后') : orderFilters
async function refresh() {
  await load(listOrderRecords)
  signedIn.value = !!getProfile()
}
function details(id: string) { uni.navigateTo({ url: '/pages/order-detail/index?id=' + encodeURIComponent(id) }) }
function reserve(projectId: string) { openSchedule({ projectId }) }
function login() { uni.navigateTo({ url: '/pages/login/index' }) }
function edit(booking: Booking) { openSchedule({ bookingId: booking.id }) }

function navigate() {
  const address = brand.location
  if (!address) {
    uni.showToast({ title: '暂未配置门店地址', icon: 'none' })
    return
  }
  uni.openLocation({ ...address, name: brand.storeName, fail: () => uni.showToast({ title: '无法打开地图', icon: 'none' }) })
}

async function cancel(booking: Booking) {
  if (busy.value) return
  busy.value = booking.id
  try {
    const confirmed = await new Promise<boolean>(resolve => {
      uni.showModal({ title: '取消预约？', content: '取消后，这个到店时段将被释放。',
        confirmText: '确认取消', success: result => resolve(result.confirm), fail: () => resolve(false) })
    })
    if (confirmed) {
      await cancelBooking(booking.id)
      await refresh()
    }
  } catch (cause) {
    signedIn.value = !!getProfile()
    uni.showToast({ title: cause instanceof Error ? cause.message : '取消失败，请重试。', icon: 'none' })
  } finally {
    busy.value = ''
  }
}

onLoad(query => {
  const requested = parseOrderFilter(query?.filter)
  filter.value = filters.some(item => item === requested) ? requested : '全部'
})
onShow(() => {
  const profile = getProfile()
  signedIn.value = !!profile
  const latest = lastSubmittedBooking()
  highlightedId.value = latest && latest.ownerId === profile?.id ? latest.id : ''
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <PageIntro title="我的订单" subtitle="美丽，如期而至" />
    <view class="order-filters">
      <button v-for="item in filters" :key="item" class="order-filter"
        :class="{ 'order-filter--active': filter === item }" @tap="filter = item">{{ item }}</button>
    </view>
    <view v-if="!signedIn" class="ui-stack">
      <text class="ui-section-title">登录后查看订单</text>
      <UiButton variant="secondary" :disabled="!demoEnabled && !backendEnabled" @press="login">{{ demoEnabled || backendEnabled ? '登录账号' : '登录暂未开放' }}</UiButton>
    </view>
    <LoadState v-else :loading="loading" :error="error" :empty="!visible.length" empty-title="暂无此类订单" @retry="refresh">
      <view>
        <view v-for="record in visible" :key="record.kind + ':' + record.item.id" class="ui-list-entry">
          <BookingCard v-if="record.kind === 'booking'" :booking="record.item"
            :highlighted="record.item.id === highlightedId && record.item.status === '待服务'" :locked="!!busy"
            :busy="record.item.id === busy" @edit="edit(record.item)" @map="navigate" @cancel="cancel(record.item)" />
          <OrderCard v-else :order="record.item" @detail="details(record.item.id)" @reserve="reserve(record.item.service.id)" />
        </view>
      </view>
    </LoadState>
  </view>
</template>

<style scoped>
.order-filters { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px; border-bottom: 1px solid var(--color-border); }
.order-filter {
  flex: 1 0 auto; min-height: var(--touch-target); padding: 0 4px; margin: 0;
  border: 0; border-bottom: 2px solid transparent; border-radius: 0;
  color: var(--color-muted); background: transparent; font-size: var(--text-caption); line-height: 1.25;
}
.order-filter::after { border: 0; }
.order-filter--active { color: var(--color-brand); border-bottom-color: var(--color-brand); font-weight: 650; }
</style>
