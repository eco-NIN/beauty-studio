<script setup lang="ts">
import { onLoad } from '@dcloudio/uni-app'
import ActionBar from '../../components/ActionBar.vue'
import LoadState from '../../components/LoadState.vue'
import UiButton from '../../components/UiButton.vue'
import { getService } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Service, formatPrice } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

let id = ''
const { data, loading, error, load } = useLoad<Service | null>(null)
function refresh() { return load(() => getService(id)) }
function reserve() { if (data.value) openSchedule({ projectId: data.value.id }) }
onLoad(query => {
  id = typeof query?.id === 'string' ? query.id : ''
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-page--action">
    <LoadState :loading="loading" :error="error" :empty="!data" empty-title="此项目暂不可用" @retry="refresh">
      <view v-if="data" class="ui-stack">
        <view class="detail-hero">
          <image :src="data.cover" class="detail-hero__image" mode="aspectFill" />
          <view class="detail-hero__line"><text>唤醒肌肤</text><text>遇见更好的自己</text></view>
        </view>
        <view class="ui-surface detail-summary">
          <text class="ui-heading">{{ data.name }}</text>
          <text class="ui-money detail-price">{{ formatPrice(data.priceCents) }} 元</text>
          <view class="detail-meta">
            <text class="ui-chip">{{ data.durationMinutes }} 分钟</text>
            <text class="ui-chip">演示项目</text>
          </view>
        </view>
        <view class="ui-surface">
          <text class="ui-section-title">项目介绍</text>
          <text class="ui-caption">{{ data.summary }}</text>
        </view>
        <view class="ui-surface">
          <text class="ui-section-title">服务流程</text>
          <view class="process">
            <view v-for="(step, index) in data.steps" :key="step" class="process__step">
              <text class="process__index">0{{ index + 1 }}</text>
              <text>{{ step }}</text>
            </view>
          </view>
        </view>
      </view>
    </LoadState>
    <ActionBar v-if="data && !loading && !error">
      <UiButton @press="reserve">立即预约 ›</UiButton>
    </ActionBar>
  </view>
</template>

<style scoped>
.detail-hero { position: relative; overflow: hidden; height: 196px; border-radius: var(--radius-surface); background: var(--color-blush); }
.detail-hero__image { width: 100%; height: 100%; }
.detail-hero__line {
  position: absolute; left: 0; right: 0; bottom: 0; padding: var(--space-3) var(--space-4);
  color: var(--color-brand); background: #fff8f0ed; font-family: var(--font-brand); font-size: 21px; line-height: 1.15;
}
.detail-hero__line text { display: block; }
.detail-price { display: block; font-family: var(--font-brand); font-size: 28px; margin: var(--space-1) 0; }
.detail-meta { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.process { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.process__step { border-radius: 10px; padding: 8px 4px; background: var(--color-selection); text-align: center; font-size: 12px; }
.process__index { display: block; font-family: var(--font-brand); color: var(--color-brand); font-weight: 650; margin-bottom: 4px; }
</style>
