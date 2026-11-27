<script setup lang="ts">
import { computed } from 'vue'
import { getPageInsets } from '../services/page-insets'

const props = defineProps<{ back?: boolean; overlay?: boolean }>()
const { capsuleBottom, backTop } = getPageInsets()
const height = computed(() => Math.max(capsuleBottom, props.back ? backTop + 44 : 0))

function goBack() {
  uni.navigateBack({ fail: () => uni.switchTab({ url: '/pages/index/index' }) })
}
</script>

<template>
  <view class="page-top" :class="{ 'page-top--overlay': overlay }" :style="{ height: height + 'px' }">
    <button v-if="back" class="page-top__back" :style="{ top: backTop + 'px' }" aria-label="返回" @tap="goBack">
      <view class="page-top__arrow" aria-hidden="true" />
    </button>
  </view>
</template>

<style scoped>
.page-top { position: relative; }
.page-top--overlay { position: absolute; top: 0; left: var(--space-4); right: var(--space-4); z-index: 2; pointer-events: none; }
.page-top__back {
  position: absolute; left: 0; width: 44px; height: 44px; display: flex; align-items: center;
  justify-content: center; margin: 0; padding: 0; border-radius: 50%; color: var(--color-text);
  background: var(--color-glass); border: 1px solid var(--color-border); pointer-events: auto;
}
.page-top__back::after { border: 0; }
.page-top__arrow { width: 8px; height: 8px; border-left: 2px solid currentColor; border-bottom: 2px solid currentColor; transform: rotate(45deg); }
</style>
