<script setup lang="ts">
import ServiceCard from './ServiceCard.vue'
import { type Service } from '../services/catalog'

defineProps<{ services: readonly Service[]; title?: string }>()
const emit = defineEmits<{
  (event: 'all'): void
  (event: 'select', id: string): void
  (event: 'reserve', id: string): void
}>()
</script>

<template>
  <view class="featured">
    <view class="ui-row">
      <text class="ui-heading">{{ title || '热门项目' }}</text>
      <button class="ui-link" @tap="emit('all')">查看全部 ›</button>
    </view>
    <view class="featured__grid">
      <ServiceCard v-for="item in services" :key="item.id" :service="item" featured
        @select="emit('select', $event)" @reserve="emit('reserve', $event)" />
    </view>
  </view>
</template>

<style scoped>
.featured__grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-2); }
</style>
