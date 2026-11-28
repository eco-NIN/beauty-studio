<script setup lang="ts">
import UiButton from './UiButton.vue'
import { type Activity } from '../services/catalog'
import { type HomeModule } from '../services/home-layout'

defineProps<{ activity: Activity; module: HomeModule; actionLabel: string; slide?: boolean }>()
const emit = defineEmits<{ (event: 'select', id: string): void }>()
</script>

<template>
  <view class="activity-banner" :class="{ 'activity-banner--slide': slide }">
    <image class="activity-banner__image" :src="module.image || activity.image" mode="aspectFill" />
    <view class="activity-banner__copy">
      <text class="ui-heading">{{ module.title || activity.title }}</text>
      <text class="ui-caption">{{ module.subtitle || activity.description }}</text>
      <view class="activity-banner__action">
        <UiButton variant="gold" @press="emit('select', activity.projectId)">{{ actionLabel }}</UiButton>
      </view>
    </view>
  </view>
</template>

<style scoped>
.activity-banner { position: relative; overflow: hidden; border-radius: var(--radius-surface); background: var(--color-blush); }
.activity-banner--slide { height: 100%; }
.activity-banner--slide .activity-banner__copy { height: 100%; box-sizing: border-box; }
.activity-banner__image { position: absolute; width: 100%; height: 100%; top: 0; left: 0; }
.activity-banner__copy {
  position: relative;
  padding: var(--space-4);
  background: linear-gradient(90deg, #fff8f3 0%, #fff8f3ed 38%, #fff8f300 82%);
}
.activity-banner__copy .ui-heading { font-size: 24px; }
.activity-banner__copy .ui-caption { margin-top: var(--space-1); max-width: 184px; }
.activity-banner__copy .ui-heading, .activity-banner__copy .ui-caption {
  display: -webkit-box; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 2;
}
.activity-banner__action { margin-top: var(--space-2); width: 124px; }
</style>
