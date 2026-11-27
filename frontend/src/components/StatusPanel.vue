<script setup lang="ts">
withDefaults(defineProps<{
  title: string
  description?: string
  tone?: 'neutral' | 'success' | 'error'
}>(), {
  tone: 'neutral',
})
</script>

<template>
  <view class="status-panel" :class="'status-panel--' + tone">
    <view aria-role="status" aria-live="polite">
      <text class="status-panel__title">{{ title }}</text>
      <text v-if="description" class="status-panel__description">{{ description }}</text>
    </view>
    <slot />
  </view>
</template>

<style scoped>
.status-panel {
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-surface);
  background-color: var(--color-surface);
}

.status-panel__title {
  display: block;
  font-size: var(--text-body);
  font-weight: 600;
  line-height: var(--line-title);
}

.status-panel__description {
  display: block;
  margin-top: var(--space-2);
  color: var(--color-muted);
  font-size: var(--text-caption);
}

.status-panel--success {
  color: var(--color-success);
  background-color: var(--color-success-bg);
}

.status-panel--error {
  color: var(--color-error);
  background-color: var(--color-error-bg);
}
</style>
