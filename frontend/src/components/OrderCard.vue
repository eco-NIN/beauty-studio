<script setup lang="ts">
import { formatBookingDate } from '../services/booking'
import { type Order } from '../services/orders'
import UiButton from './UiButton.vue'

defineProps<{ order: Order }>()
const emit = defineEmits<{ (event: 'detail'): void; (event: 'reserve'): void }>()
</script>

<template>
  <view class="order-card">
    <view class="ui-row order-card__type">
      <text class="ui-caption">交易订单</text>
      <text class="ui-chip">{{ order.status }}</text>
    </view>
    <view class="order-card__summary">
      <image :src="order.service.cover" class="order-card__cover" mode="aspectFill" lazy-load />
      <view class="order-card__info">
        <text class="order-card__title">{{ order.service.name }}</text>
        <text class="ui-caption">{{ formatBookingDate(order.date) }} {{ order.time }}</text>
        <text class="ui-caption">技师 {{ order.therapist }}</text>
      </view>
    </view>
    <view class="order-card__actions">
      <UiButton variant="secondary" @press="emit('reserve')">再次预约</UiButton>
      <UiButton variant="secondary" @press="emit('detail')">查看详情</UiButton>
    </view>
  </view>
</template>

<style scoped>
.order-card { padding: var(--space-4) 0; }
.order-card__summary { display: flex; align-items: flex-start; gap: var(--space-2); }
.order-card__cover { width: 55px; height: 55px; border-radius: 50%; flex-shrink: 0; }
.order-card__info { flex: 1; min-width: 0; }
.order-card__title { display: block; font-family: var(--font-brand); font-weight: 650; font-size: 17px; }
.order-card__type { margin-bottom: var(--space-2); }
.order-card__actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); margin-top: var(--space-3); }
</style>
