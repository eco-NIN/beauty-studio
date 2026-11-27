<script setup lang="ts">
import { onLoad, onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import LoadState from '../../components/LoadState.vue'
import OrderCard from '../../components/OrderCard.vue'
import PageIntro from '../../components/PageIntro.vue'
import UiButton from '../../components/UiButton.vue'
import { demoEnabled, getProfile } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Order, type OrderFilter, listOrders, orderStatuses, parseOrderFilter } from '../../services/orders'
import { useLoad } from '../../services/use-load'

const filters: readonly OrderFilter[] = ['全部', ...orderStatuses]
const filter = ref<OrderFilter>('全部')
const signedIn = ref(false)
const { data, loading, error, load } = useLoad<readonly Order[]>([])
const visible = computed(() => filter.value === '全部' ? data.value : data.value.filter(order => order.status === filter.value))
function refresh() { return load(listOrders) }
function details(id: string) { uni.navigateTo({ url: '/pages/order-detail/index?id=' + encodeURIComponent(id) }) }
function reserve(projectId: string) { openSchedule({ projectId }) }
function login() { uni.navigateTo({ url: '/pages/login/index' }) }
onLoad(query => {
  filter.value = parseOrderFilter(query?.filter)
})
onShow(() => {
  signedIn.value = !!getProfile()
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-stack">
    <PageIntro title="我的订单" subtitle="美丽，如期而至" />
    <view class="order-filters">
      <button v-for="item in filters" :key="item" class="order-filter"
        :class="{ 'order-filter--active': filter === item }" @tap="filter = item">{{ item }}</button>
    </view>
    <view v-if="!signedIn" class="ui-surface ui-stack">
      <text class="ui-section-title">登录后查看订单</text>
      <UiButton variant="secondary" :disabled="!demoEnabled" @press="login">{{ demoEnabled ? '微信登录' : '登录暂未开放' }}</UiButton>
    </view>
    <LoadState v-else :loading="loading" :error="error" :empty="!visible.length" empty-title="暂无此类订单" @retry="refresh">
      <view class="ui-stack">
        <OrderCard v-for="order in visible" :key="order.id" :order="order"
          @detail="details(order.id)" @reserve="reserve(order.service.id)" />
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
