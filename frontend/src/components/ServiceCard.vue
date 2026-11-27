<script setup lang="ts">
import { type Service, formatPrice } from '../services/catalog'
import UiButton from './UiButton.vue'

defineProps<{ service: Service; featured?: boolean }>()
const emit = defineEmits<{ (event: 'select', id: string): void; (event: 'reserve', id: string): void }>()
</script>

<template>
  <view class="ui-surface service-card" :class="{ 'service-card--featured': featured }">
    <button class="service-card__target" :aria-label="'查看' + service.name + '详情'" @tap="emit('select', service.id)">
      <image class="service-card__image" :src="service.cover" mode="aspectFill" lazy-load />
      <view class="service-card__copy">
        <text class="service-card__name">{{ service.name }}</text>
        <text class="ui-money">{{ formatPrice(service.priceCents) }} 元</text>
      </view>
    </button>
    <view class="service-card__action"><UiButton variant="secondary" @press="emit('reserve', service.id)">预约 ›</UiButton></view>
  </view>
</template>

<style scoped>
.service-card { display: flex; align-items: center; gap: var(--space-2); padding: var(--space-2); }
.service-card__target {
  display: flex; align-items: center; flex: 1; min-width: 0; gap: var(--space-3);
  margin: 0; padding: 0; border: 0; background: transparent; color: var(--color-text); text-align: left;
}
.service-card__target::after { border: 0; }
.service-card__image { width: 68px; height: 68px; flex-shrink: 0; border-radius: 10px; background: var(--color-blush); }
.service-card__copy { min-width: 0; line-height: var(--line-body); }
.service-card__name { display: block; font-family: var(--font-brand); font-weight: 650; font-size: 17px; }
.service-card__action { flex: 0 0 74px; }
.service-card--featured {
  position: relative;
  display: block;
  overflow: hidden;
  padding: 0;
  background: var(--color-glass);
}
.service-card--featured .service-card__target { display: block; width: 100%; }
.service-card--featured .service-card__image {
  display: block; width: 100%; height: auto; aspect-ratio: 1 / 1.08; border-radius: 0;
}
.service-card--featured .service-card__copy { padding: 8px 8px 2px; }
.service-card--featured .service-card__name {
  min-height: calc(2 * var(--line-title) * var(--text-caption));
  font-size: var(--text-caption); line-height: var(--line-title);
}
.service-card--featured .ui-money {
  display: block; font-family: var(--font-brand); font-weight: 600; font-size: var(--text-title);
}
.service-card--featured .service-card__action { padding: 0 6px 6px; }
</style>
