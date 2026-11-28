<script setup lang="ts">
import { type Service, formatPrice } from '../services/catalog'
import UiButton from './UiButton.vue'

defineProps<{ service: Service; featured?: boolean }>()
const emit = defineEmits<{ (event: 'select', id: string): void; (event: 'reserve', id: string): void }>()
</script>

<template>
  <view class="service-card" :class="{ 'service-card--featured': featured }">
    <button class="service-card__target" :aria-label="'查看' + service.name + '详情'" @tap="emit('select', service.id)">
      <image class="service-card__image" :src="service.cover" mode="aspectFill" :lazy-load="!featured" />
      <view class="service-card__copy">
        <text class="service-card__name">{{ service.name }}</text>
        <text v-if="!featured" class="ui-money">{{ formatPrice(service.priceCents) }} 元</text>
      </view>
    </button>
    <view v-if="featured" class="featured-buy">
      <text class="ui-money featured-buy__price">{{ formatPrice(service.priceCents) }}<text class="featured-buy__unit">元</text></text>
      <button class="featured-buy__action" :aria-label="'查看' + service.name + '的预约详情'" @tap="emit('select', service.id)">
        <text class="featured-buy__pill">预约</text>
      </button>
    </view>
    <view v-else class="service-card__action"><UiButton variant="secondary" @press="emit('reserve', service.id)">预约 ›</UiButton></view>
  </view>
</template>

<style scoped>
.service-card { display: flex; align-items: center; gap: var(--space-2); padding: var(--space-3) 0; }
.service-card__target {
  display: flex; align-items: center; flex: 1; min-width: 0; gap: var(--space-3);
  margin: 0; padding: 0; border: 0; background: transparent; color: var(--color-text); text-align: left;
}
.service-card__target::after { border: 0; }
.service-card__image { width: 68px; height: 68px; flex-shrink: 0; border-radius: 10px; background: var(--color-blush); }
.service-card__copy { min-width: 0; line-height: var(--line-body); }
.service-card__name { display: block; font-family: var(--font-brand); font-weight: 700; font-size: 17px; }
.service-card__action { flex: 0 0 74px; }
.service-card--featured {
  display: block;
  overflow: hidden;
  padding: 0;
  border-radius: 12px;
  background: #fffdfbb8;
  box-shadow: 0 3px 9px #79502e13;
}
.service-card--featured .service-card__target { display: block; width: 100%; }
.service-card--featured .service-card__image {
  display: block; width: 100%; height: auto; aspect-ratio: 1 / 1.08; border-radius: 12px 12px 0 0;
}
.service-card--featured .service-card__copy { padding: 8px 6px 2px; }
.service-card--featured .service-card__name {
  min-height: calc(2 * var(--line-title) * var(--text-caption));
  font-size: var(--text-caption); line-height: var(--line-title);
}
.featured-buy {
  display: flex; align-items: center; justify-content: space-between; gap: 2px; padding: 0 4px 2px 6px;
}
.featured-buy__price { font-family: var(--font-brand); font-size: 18px; white-space: nowrap; }
.featured-buy__unit { margin-left: 1px; font-size: 11px; }
.featured-buy__action {
  display: flex; justify-content: center; align-items: center; min-height: 44px; min-width: 44px;
  margin: 0; padding: 0; border: 0; color: var(--color-brand); background: transparent;
}
.featured-buy__action::after { border: 0; }
.featured-buy__pill { padding: 3px 6px; border: 1px solid var(--color-gold-line); border-radius: var(--radius-control); font-size: 12px; }
</style>
