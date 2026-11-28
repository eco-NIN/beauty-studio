<script setup lang="ts">
import { computed } from 'vue'
import { type Booking, formatBookingDate } from '../services/booking'
import { brand, formatStoreName } from '../services/catalog'
import UiButton from './UiButton.vue'

const props = withDefaults(defineProps<{ booking: Booking; highlighted?: boolean; busy?: boolean; locked?: boolean; showActions?: boolean }>(), {
  showActions: true,
})
const emit = defineEmits<{ (event: 'edit'): void; (event: 'map'): void; (event: 'cancel'): void }>()
const canUpdate = computed(() => {
  const deadline = props.booking.changesUntil || props.booking.startsAt
  return props.booking.status === '待服务' && (!deadline || Date.parse(deadline) > Date.now())
})
const canNavigate = computed(() => props.booking.status === '待服务'
  && (!props.booking.startsAt || !!brand.location))
</script>

<template>
  <view class="booking-card" :class="{ 'booking-card--new': highlighted }">
    <view class="ui-row">
      <text class="ui-caption">到店预约</text>
      <text class="ui-chip">{{ booking.status }}</text>
    </view>
    <view class="ui-row">
      <text class="booking-card__time">{{ formatBookingDate(booking.date) }} · {{ booking.slot.label }}</text>
      <text v-if="booking.arriveBy && booking.status === '待服务'" class="ui-caption">请于 {{ booking.arriveBy }} 前到店</text>
    </view>
    <view class="booking-card__body">
      <image :src="booking.service.cover" class="booking-card__image" mode="aspectFill" lazy-load />
      <view>
        <text class="booking-card__service">{{ booking.service.name }}</text>
        <text class="ui-caption">{{ formatStoreName(booking.storeName) }} · {{ booking.therapist.name }}</text>
      </view>
    </view>
    <view v-if="showActions && (canUpdate || canNavigate)" class="booking-card__actions" :class="{ 'booking-card__actions--two': !canNavigate }">
      <UiButton v-if="canUpdate" variant="secondary" :disabled="locked" @press="emit('edit')">改约</UiButton>
      <UiButton v-if="canNavigate" variant="secondary" :disabled="locked" @press="emit('map')">导航</UiButton>
      <UiButton v-if="canUpdate" variant="secondary" :disabled="locked" :loading="busy" @press="emit('cancel')">取消</UiButton>
    </view>
  </view>
</template>

<style scoped>
.booking-card { padding: var(--space-4) 0; }
.booking-card--new .booking-card__time { color: var(--color-brand); }
.booking-card--new .ui-chip { background: var(--gold-gradient); color: var(--color-text); }
.booking-card__time { flex: 1; font-weight: 700; }
.booking-card__body { display: flex; align-items: center; gap: var(--space-3); margin-top: var(--space-3); }
.booking-card__image { width: 54px; height: 54px; border-radius: 8px; flex-shrink: 0; }
.booking-card__service { display: block; font-family: var(--font-brand); font-weight: 700; font-size: 17px; }
.booking-card__actions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-2); margin-top: var(--space-3); }
.booking-card__actions--two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
</style>
