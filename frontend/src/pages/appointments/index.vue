<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import BookingCard from '../../components/BookingCard.vue'
import LoadState from '../../components/LoadState.vue'
import PageIntro from '../../components/PageIntro.vue'
import UiButton from '../../components/UiButton.vue'
import { type Booking, type BookingStatus, cancelBooking, demoEnabled, getProfile, listMyBookings } from '../../services/booking'
import { lastSubmittedBooking, openSchedule } from '../../services/booking-session'
import { brand } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

const filters = ['全部', '待服务', '已完成', '已取消'] as const
const filter = ref<'全部' | BookingStatus>('全部')
const signedIn = ref(false)
const busy = ref('')
let lastSeenBooking: Booking | null = null
const highlightedId = ref('')
const { data, loading, error, load } = useLoad<readonly Booking[]>([])
const visible = computed(() => filter.value === '全部' ? data.value : data.value.filter(item => item.status === filter.value))

function refresh() { return load(listMyBookings) }
function login() { uni.navigateTo({ url: '/pages/login/index' }) }
function advisors() { uni.navigateTo({ url: '/pages/advisors/index' }) }
function start() { openSchedule() }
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
    uni.showToast({ title: cause instanceof Error ? cause.message : '取消失败，请重试。', icon: 'none' })
  } finally {
    busy.value = ''
  }
}

onShow(() => {
  const profile = getProfile()
  signedIn.value = !!profile
  const latest = lastSubmittedBooking()
  highlightedId.value = latest?.ownerId === profile?.id ? latest?.id ?? '' : ''
  if (highlightedId.value && latest !== lastSeenBooking) {
    lastSeenBooking = latest
    filter.value = '全部'
  }
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-stack">
    <PageIntro title="我的预约" subtitle="查看到店时间与服务安排" />
    <view class="appointment-quick">
      <UiButton :disabled="!demoEnabled" @press="start">预约到店</UiButton>
      <UiButton variant="secondary" @press="advisors">美容顾问</UiButton>
    </view>
    <view v-if="!signedIn" class="ui-surface ui-stack">
      <text class="ui-section-title">登录后查看预约记录</text>
      <UiButton variant="secondary" :disabled="!demoEnabled" @press="login">{{ demoEnabled ? '微信登录' : '登录暂未开放' }}</UiButton>
    </view>
    <template v-else>
      <view class="appointment-filters">
        <button v-for="item in filters" :key="item" class="ui-choice" :class="{ 'ui-choice--selected': item === filter }"
          @tap="filter = item">{{ item }}</button>
      </view>
      <LoadState :loading="loading" :error="error" :empty="!visible.length" empty-title="暂无此类预约" @retry="refresh">
        <view class="ui-stack">
          <BookingCard v-for="booking in visible" :key="booking.id" :booking="booking"
            :highlighted="booking.id === highlightedId && booking.status === '待服务'"
            :busy="booking.id === busy" @edit="edit(booking)" @map="navigate" @cancel="cancel(booking)" />
        </view>
      </LoadState>
    </template>
  </view>
</template>

<style scoped>
.appointment-quick { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.appointment-filters { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
</style>
