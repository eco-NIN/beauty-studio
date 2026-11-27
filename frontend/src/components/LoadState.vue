<script setup lang="ts">
import StatusPanel from './StatusPanel.vue'
import UiButton from './UiButton.vue'

withDefaults(defineProps<{
  loading: boolean
  error: string
  empty?: boolean
  emptyTitle?: string
}>(), {
  empty: false,
  emptyTitle: '暂无内容',
})

const emit = defineEmits<{ (event: 'retry'): void }>()
</script>

<template>
  <StatusPanel v-if="loading" title="正在加载…" />
  <StatusPanel v-else-if="error" title="加载失败" :description="error" tone="error">
    <view class="load-action">
      <UiButton variant="secondary" @press="emit('retry')">重新加载</UiButton>
    </view>
  </StatusPanel>
  <StatusPanel v-else-if="empty" :title="emptyTitle">
    <slot name="empty-action" />
  </StatusPanel>
  <slot v-else />
</template>

<style scoped>
.load-action {
  margin-top: var(--space-4);
}
</style>
