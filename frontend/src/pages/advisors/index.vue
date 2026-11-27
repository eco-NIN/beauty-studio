<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import LoadState from '../../components/LoadState.vue'
import PageIntro from '../../components/PageIntro.vue'
import UiButton from '../../components/UiButton.vue'
import { listTherapists } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Therapist } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

const categories = ['全部', '面部护理', '身体SPA', '半永久']
const selected = ref('全部')
const { data, loading, error, load } = useLoad<readonly Therapist[]>([])
const visible = computed(() => selected.value === '全部' ? data.value : data.value.filter(item => item.categories.includes(selected.value)))
function refresh() { return load(listTherapists) }
function reserve(therapistId: string) { openSchedule({ therapistId }) }
onLoad(refresh)
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <PageIntro title="美容顾问" subtitle="了解技师与擅长方向" />
    <view class="advisor-filters">
      <button v-for="filter in categories" :key="filter" class="ui-choice"
        :class="{ 'ui-choice--selected': selected === filter }" @tap="selected = filter">{{ filter }}</button>
    </view>
    <LoadState :loading="loading" :error="error" :empty="!visible.length" empty-title="暂无该分类的技师" @retry="refresh">
      <view class="ui-stack">
        <view v-for="item in visible" :key="item.id" class="ui-surface advisor-card">
          <image class="advisor-card__portrait" :src="item.portrait" mode="aspectFill" lazy-load />
          <view class="advisor-card__copy">
            <view class="advisor-card__heading"><text class="ui-section-title">{{ item.name }}</text><text class="ui-chip">演示</text></view>
            <text class="ui-caption">从业 {{ item.years }} 年</text>
            <text class="ui-caption">擅长 {{ item.specialty }}</text>
          </view>
          <view class="advisor-card__action"><UiButton @press="reserve(item.id)">预约</UiButton></view>
        </view>
      </view>
    </LoadState>
  </view>
</template>

<style scoped>
.advisor-filters { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.advisor-card { display: flex; align-items: center; gap: var(--space-3); background: linear-gradient(130deg, var(--color-surface), #f8ebe7); }
.advisor-card__portrait { width: 58px; height: 58px; flex-shrink: 0; border-radius: 50%; background: var(--color-blush); }
.advisor-card__copy { flex: 1; min-width: 0; }
.advisor-card__heading { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: var(--space-1); }
.advisor-card__heading .ui-section-title { margin-bottom: 0; }
.advisor-card__action { width: 65px; flex-shrink: 0; }
</style>
