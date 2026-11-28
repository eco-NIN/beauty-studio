<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad } from '@dcloudio/uni-app'
import ActionBar from '../../components/ActionBar.vue'
import LoadState from '../../components/LoadState.vue'
import UiButton from '../../components/UiButton.vue'
import { getService } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Service, formatPrice, workflowSymbols } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

let id = ''
const processIcons = [1, 2, 3, 4].map(number => '/static/v3/step-' + number + '.jpg')
const { data, loading, error, load } = useLoad<Service | null>(null)
function stepImage(index: number) {
  return data.value?.stepImages ? (data.value.stepImages[index] || '') : (processIcons[index] || '')
}
function refresh() { return load(() => getService(id)) }
function reserve() { if (data.value) openSchedule({ projectId: data.value.id }) }
onLoad(query => {
  id = typeof query?.id === 'string' ? query.id : ''
  void refresh()
})
</script>

<template>
  <view class="ui-page ui-page--action detail-page">
    <PageTop back :overlay="!!data && !loading && !error" />
    <LoadState :loading="loading" :error="error" :empty="!data" empty-title="此项目暂不可用" @retry="refresh">
      <view v-if="data" class="ui-stack">
        <view class="detail-hero">
          <image :src="data.heroCover || data.cover" class="detail-hero__image" mode="aspectFill" />
          <view class="detail-hero__shade" aria-hidden="true" />
        </view>
        <view class="detail-summary">
          <text class="ui-heading detail-title">{{ data.name }}</text>
          <text class="ui-money detail-price">{{ formatPrice(data.priceCents) }} 元</text>
          <view class="detail-meta">
            <text class="ui-chip">{{ data.durationMinutes }} 分钟</text>
          </view>
        </view>
        <view v-if="data.summary" class="detail-section">
          <text class="ui-section-title">项目介绍</text>
          <text class="ui-caption">{{ data.summary }}</text>
        </view>
        <view v-if="data.steps.length" class="detail-section">
          <text class="ui-section-title">服务流程</text>
          <view class="process">
            <view v-for="(step, index) in data.steps" :key="index" class="process__step">
              <text class="process__index">{{ index < 9 ? '0' : '' }}{{ index + 1 }}</text>
              <text v-if="workflowSymbols[stepImage(index)]" class="process__glyph" aria-hidden="true">{{ workflowSymbols[stepImage(index)] }}</text>
              <image v-else-if="stepImage(index)" class="process__icon" :src="stepImage(index)" mode="aspectFit" aria-hidden="true" />
              <text>{{ step }}</text>
            </view>
          </view>
        </view>
      </view>
    </LoadState>
    <ActionBar v-if="data && !loading && !error">
      <UiButton variant="gold" @press="reserve">立即预约 ›</UiButton>
    </ActionBar>
  </view>
</template>

<style scoped>
.detail-page { position: relative; }
.detail-hero {
  position: relative; overflow: hidden; height: clamp(196px, 59vw, 300px);
  margin: 0 calc(-1 * var(--space-4));
  background: var(--color-blush);
}
.detail-hero__image { width: 100%; height: 100%; }
.detail-hero__shade {
  position: absolute; top: 0; bottom: 0; left: 0; right: 0;
  background: linear-gradient(180deg, #42281a29, transparent 28%, transparent 55%, var(--color-background));
}
.detail-summary { position: relative; margin-top: -12px; }
.detail-section { border-top: 1px solid var(--color-border); padding: var(--space-4) 0 0; }
.detail-title { font-size: var(--text-page-title); font-weight: 700; }
.detail-price { display: block; font-family: var(--font-brand); font-size: 28px; margin: var(--space-1) 0; }
.detail-meta { display: flex; flex-wrap: wrap; gap: var(--space-2); }
.process { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.process__step {
  min-width: 0; padding: var(--space-1) 3px var(--space-2); text-align: center; font-size: 12px;
}
.process__index {
  display: block; width: 22px; height: 22px; margin: 0 auto 4px; border-radius: 50%;
  background: var(--gold-gradient); font-family: var(--font-brand); color: var(--color-text); line-height: 22px;
}
.process__icon { display: block; width: 32px; height: 32px; margin: 0 auto 4px; mix-blend-mode: multiply; }
.process__glyph { display: block; line-height: 32px; font-size: 22px; color: var(--color-brand); }
</style>
