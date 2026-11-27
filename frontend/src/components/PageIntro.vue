<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <view class="page-intro">
    <text class="ui-heading">{{ title }}</text>
    <text v-if="subtitle" class="ui-caption page-intro__subtitle">{{ subtitle }}</text>
  </view>
</template>

<style scoped>
.page-intro {
  padding: var(--space-5) var(--space-4);
  text-align: center;
  background: radial-gradient(ellipse at top right, var(--color-blush), transparent 68%);
  border-radius: var(--radius-surface);
}
.page-intro__subtitle { margin-top: var(--space-1); }
</style>
