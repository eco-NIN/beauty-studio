<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import PageIntro from '../../components/PageIntro.vue'
import RoleBadge from '../../components/RoleBadge.vue'
import UiButton from '../../components/UiButton.vue'
import { type Profile, demoEnabled, getProfile, listMyBookings, signOut } from '../../services/booking'
import { brand } from '../../services/catalog'
import { openOrders, orderStatuses } from '../../services/orders'

const profile = ref<Profile | null>(null)
const upcoming = ref<number | null>(null)
const initials = computed(() => profile.value?.name.slice(-2) ?? '悦颜')
const serviceLinks = [
  { id: 'ai', name: '我的顾问', tag: 'AI', description: '美容护理问题' },
  { id: 'human', name: '在线客服', tag: '人工', description: '门店与预约咨询' },
] as const
let refreshVersion = 0

function openLogin() { uni.navigateTo({ url: '/pages/login/index' }) }
function appointments() { uni.switchTab({ url: '/pages/appointments/index' }) }
function orders() { openOrders('全部') }
function support(id: 'ai' | 'human') { uni.navigateTo({ url: '/pages/support/index?type=' + id }) }
function logout() {
  refreshVersion += 1
  signOut()
  profile.value = null
  upcoming.value = null
}

onShow(async () => {
  const version = ++refreshVersion
  profile.value = getProfile()
  upcoming.value = null
  if (!profile.value) return
  try {
    const records = await listMyBookings()
    if (version === refreshVersion) upcoming.value = records.filter(item => item.status === '待服务').length
  } catch {
    // The full list exposes retry; the account summary omits an unavailable count.
  }
})
</script>

<template>
  <view class="ui-page ui-stack">
    <PageIntro title="我的" subtitle="遇见更美的自己" />
    <view v-if="profile" class="ui-surface profile-account">
      <view class="profile-avatar" aria-hidden="true">{{ initials }}</view>
      <view class="profile-account__text">
        <text class="ui-section-title">{{ profile.name }}</text>
        <RoleBadge :role="profile.role" />
      </view>
    </view>
    <view v-else class="ui-surface ui-stack">
      <text class="ui-section-title auth-title">登录悦颜美学</text>
      <UiButton :disabled="!demoEnabled" @press="openLogin">{{ demoEnabled ? '微信登录' : '微信登录暂未开放' }}</UiButton>
    </view>

    <view class="member">
      <image :src="brand.memberCard" class="member__asset" mode="aspectFill" />
      <view class="member__content">
        <text class="member__title">悦颜黑金卡</text>
        <text class="member__label">会员权益待门店配置</text>
      </view>
    </view>

    <view class="ui-surface profile-shortcuts">
      <view><text class="profile-shortcuts__label">收藏</text><text class="ui-caption">暂无收藏</text></view>
      <button class="ui-link profile-shortcuts__link" @tap="appointments">
        <text class="profile-shortcuts__label">待服务</text>
        <text class="ui-caption">{{ upcoming === null ? '查看预约 ›' : upcoming + ' 项 ›' }}</text>
      </button>
    </view>

    <view class="ui-surface">
      <view class="ui-row"><text class="ui-section-title inline-title">我的订单</text><button class="ui-link" @tap="orders">全部订单 ›</button></view>
      <view class="profile-order-grid">
        <button v-for="item in orderStatuses" :key="item" class="ui-choice" @tap="openOrders(item)">{{ item }}</button>
      </view>
    </view>

    <view class="ui-surface">
      <text class="ui-section-title">我的服务</text>
      <view v-for="item in serviceLinks" :key="item.id" class="service-row">
        <view>
          <text class="service-row__name">{{ item.name }}</text><text class="ui-chip">{{ item.tag }}</text>
          <text class="ui-caption">{{ item.description }}</text>
        </view>
        <view class="service-row__action"><UiButton variant="secondary" @press="support(item.id)">咨询 ›</UiButton></view>
      </view>
    </view>

    <view class="ui-surface">
      <text class="ui-section-title">我的权益</text>
      <text class="ui-caption">权益内容以门店后续公布为准。</text>
    </view>
    <UiButton v-if="profile" variant="secondary" @press="logout">退出登录</UiButton>
  </view>
</template>

<style scoped>
.profile-account { display: flex; align-items: center; gap: var(--space-3); }
.profile-avatar { display: flex; align-items: center; justify-content: center; width: 52px; height: 52px; border-radius: 50%; flex-shrink: 0; color: var(--color-brand); background: var(--color-selection); }
.profile-account__text { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.profile-account__text .ui-section-title, .auth-title, .inline-title { margin: 0; }
.member { position: relative; min-height: 152px; overflow: hidden; border-radius: var(--radius-surface); background: #392822; }
.member__asset { position: absolute; width: 100%; height: 100%; left: 0; top: 0; }
.member__content { position: relative; padding: var(--space-6); background: linear-gradient(90deg, #26170fe8, #26170f66 66%, transparent); min-height: 104px; }
.member__title { display: block; font-family: var(--font-brand); color: #f8dfb8; font-size: 25px; }
.member__label { display: block; color: white; margin-top: 10px; font-size: 13px; }
.profile-shortcuts { display: grid; grid-template-columns: repeat(2, 1fr); text-align: center; align-items: center; }
.profile-shortcuts__label { display: block; color: var(--color-text); font-weight: 650; }
.profile-shortcuts__link { display: block; border-left: 1px solid var(--color-border); }
.profile-order-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.service-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; }
.service-row + .service-row { border-top: 1px solid var(--color-border); }
.service-row__name { font-weight: 650; margin-right: 8px; }
.service-row__action { width: 78px; flex-shrink: 0; }
</style>
