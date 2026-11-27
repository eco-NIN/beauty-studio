<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad } from '@dcloudio/uni-app'
import ActionBar from '../../components/ActionBar.vue'
import LoadState from '../../components/LoadState.vue'
import PageIntro from '../../components/PageIntro.vue'
import UiButton from '../../components/UiButton.vue'
import { formatBookingDate } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { formatPrice } from '../../services/catalog'
import { type Order, getOrder } from '../../services/orders'
import { useLoad } from '../../services/use-load'

let id = ''
const { data, loading, error, load } = useLoad<Order | null>(null)
function refresh() { return load(() => getOrder(id)) }
function reserve() { if (data.value) openSchedule({ projectId: data.value.service.id }) }
onLoad(query => {
  id = typeof query?.id === 'string' ? query.id : ''
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-page--action ui-stack">
    <PageTop back />
    <PageIntro title="订单详情" />
    <LoadState :loading="loading" :error="error" :empty="!data" empty-title="找不到该订单" @retry="refresh">
      <view v-if="data" class="order-fields">
        <view class="ui-row"><text class="ui-section-title order-name">{{ data.service.name }}</text><text class="ui-chip">{{ data.status }}</text></view>
        <view class="ui-row"><text class="ui-caption">订单号</text><text>{{ data.number }}</text></view>
        <view class="ui-row"><text class="ui-caption">到店时间</text><text>{{ formatBookingDate(data.date) }} {{ data.time }}</text></view>
        <view class="ui-row"><text class="ui-caption">技师</text><text>{{ data.therapist }}</text></view>
        <view class="ui-row"><text class="ui-caption">门店</text><text>{{ data.storeName }}</text></view>
        <view class="ui-row"><text class="ui-caption">订单金额</text><text class="ui-money">{{ formatPrice(data.service.priceCents) }} 元</text></view>
      </view>
    </LoadState>
    <ActionBar v-if="data && !loading && !error"><UiButton @press="reserve">再次预约 ›</UiButton></ActionBar>
  </view>
</template>

<style scoped>
.order-fields .ui-row { min-height: 44px; padding: var(--space-1) 0; }
.order-fields .ui-row + .ui-row { border-top: 1px solid var(--color-border); }
.order-name { margin: 0; }
</style>
