<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <view class="page-intro">
    <text class="ui-heading page-intro__title">{{ title }}</text>
    <text v-if="subtitle" class="ui-caption page-intro__subtitle">{{ subtitle }}</text>
  </view>
</template>

<style scoped>
.page-intro {
  padding: var(--space-2) 0 var(--space-3);
  text-align: left;
  background: var(--page-intro-blush);
}
.page-intro__title { font-size: var(--text-page-title); font-weight: 700; }
.page-intro__subtitle { margin-top: var(--space-1); }
</style>
