<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import StatusPanel from '../../components/StatusPanel.vue'
import UiButton from '../../components/UiButton.vue'
import { type DemoScenario, getDemoScenario, setDemoScenario } from '../../services/booking'
import { checkHealth } from '../../services/health'

const checking = ref(false)
const result = ref<'success' | 'error' | 'neutral'>('neutral')
const detail = ref('')
const showScenarios = import.meta.env.DEV
const scenario = ref<DemoScenario>(getDemoScenario())
const scenarios: ReadonlyArray<{ id: DemoScenario; label: string }> = [
  { id: 'normal', label: '正常流程' },
  { id: 'empty', label: '无活动与项目' },
  { id: 'network', label: '下一次演示请求失败' },
  { id: 'full', label: '全部时段已满' },
  { id: 'conflict', label: '确认时时段被占' },
]
const title = computed(() => {
  if (checking.value) return '正在连接'
  if (result.value === 'success') return '连接成功'
  if (result.value === 'error') return '连接失败'
  return '等待检查'
})

async function refresh() {
  if (checking.value) return

  checking.value = true
  result.value = 'neutral'
  detail.value = ''

  try {
    await checkHealth()
    result.value = 'success'
  } catch (error) {
    result.value = 'error'
    detail.value = error instanceof Error ? error.message : '请稍后重试。'
  } finally {
    checking.value = false
  }
}

function selectScenario(id: DemoScenario) {
  scenario.value = id
  setDemoScenario(id)
  uni.showToast({ title: '已设置验收场景', icon: 'none' })
}

onLoad(refresh)
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <StatusPanel :title="title" :description="detail" :tone="result">
      <view class="diagnostics-action">
        <UiButton :loading="checking" @press="refresh">
          {{ checking ? '正在检查' : '重新检查' }}
        </UiButton>
      </view>
    </StatusPanel>
    <view v-if="showScenarios" class="ui-section">
      <text class="ui-section-title">前端验收场景</text>
      <view class="ui-stack">
        <button
          v-for="item in scenarios"
          :key="item.id"
          class="ui-choice scenario-choice"
          :class="{ 'ui-choice--selected': item.id === scenario }"
          hover-class="ui-choice--pressed"
          @tap="selectScenario(item.id)"
        >{{ item.label }}</button>
      </view>
    </view>
  </view>
</template>

<style scoped>
.diagnostics-action {
  margin-top: var(--space-5);
}

.scenario-choice {
  width: 100%;
  text-align: left;
  padding-left: var(--space-4);
}
</style>
