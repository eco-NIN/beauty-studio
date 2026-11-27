<script setup lang="ts">
defineProps<{ aboveTab?: boolean }>()
</script>

<template>
  <view class="action-bar" :class="{ 'action-bar--above-tab': aboveTab }">
    <view class="action-bar__content"><slot /></view>
  </view>
</template>

<style scoped>
.action-bar {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 2;
  padding: var(--space-3) var(--space-5);
  padding-bottom: calc(var(--space-3) + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid var(--color-border);
  background-color: var(--color-surface);
}

.action-bar--above-tab { padding-bottom: var(--space-3); }

.action-bar__content {
  max-width: var(--content-width);
  margin: 0 auto;
}
</style>
