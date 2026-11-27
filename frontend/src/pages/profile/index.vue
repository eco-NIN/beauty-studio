<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import PageIntro from '../../components/PageIntro.vue'
import RoleBadge from '../../components/RoleBadge.vue'
import UiButton from '../../components/UiButton.vue'
import { type Profile, demoEnabled, getProfile, signOut } from '../../services/booking'
import { type OrderStatus, filterOrderRecords, listOrderRecords, openOrders, orderStatuses } from '../../services/orders'

const profile = ref<Profile | null>(null)
const upcoming = ref<number | null>(null)
const initials = computed(() => profile.value?.name.slice(-2) ?? '悦颜')
const artwork = '/static/v3/'
const serviceLinks = [
  { id: 'ai', name: '我的顾问', tag: 'AI', description: '美容护理问题', portrait: 'consultant.png' },
  { id: 'human', name: '在线客服', tag: '人工', description: '门店与预约咨询', portrait: 'support.png' },
] as const
const orderIcons: Partial<Record<OrderStatus, string>> = {
  待评价: 'status-review.png',
  已完成: 'status-completed.png',
  退款售后: 'status-refund.png',
}
const benefits = [
  { label: '生日双积分', description: '展示生日活动的积分权益。' },
  { label: '专属折扣分', description: '展示会员积分兑换折扣的方式。' },
  { label: '免费肌肤测', description: '展示会员肌肤检测权益的入口。' },
]
let refreshVersion = 0

function openLogin() { uni.navigateTo({ url: '/pages/login/index' }) }
function pendingOrders() { openOrders('待服务') }
function orders() { openOrders('全部') }
function support(id: 'ai' | 'human') { uni.navigateTo({ url: '/pages/support/index?type=' + id }) }
function showBenefit(benefit: typeof benefits[number]) {
  uni.showModal({ title: benefit.label + '（演示）', content: benefit.description, showCancel: false, confirmText: '知道了' })
}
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
    const records = await listOrderRecords()
    if (version === refreshVersion) upcoming.value = filterOrderRecords(records, '待服务').length
  } catch {
    // The full list exposes retry; the account summary omits an unavailable count.
  }
})
</script>

<template>
  <view class="ui-page ui-stack profile">
    <image class="profile-background" :src="artwork + 'profile-floral.jpg'" mode="aspectFill" aria-hidden="true" />
    <view class="ui-stack profile-content">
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
        <image :src="artwork + 'member-ribbon.png'" class="member__asset" mode="aspectFit" aria-hidden="true" />
        <view class="member__content">
          <text class="member__title">悦颜黑金卡</text>
          <template v-if="demoEnabled">
            <text class="member__demo">演示数据</text>
            <view class="member__metrics">
              <view><text class="member__amount">2680</text><text class="member__label">储值余额</text></view>
              <view><text class="member__amount">3200</text><text class="member__label">积分</text></view>
            </view>
          </template>
          <text v-else class="member__label">会员权益待门店配置</text>
        </view>
      </view>

      <view class="ui-surface profile-shortcuts">
        <view><text class="profile-shortcuts__label">收藏</text><text class="ui-caption">暂无收藏</text></view>
        <button class="ui-link profile-shortcuts__link" @tap="pendingOrders">
          <text class="profile-shortcuts__label">待服务</text>
          <text class="ui-caption">{{ upcoming === null ? '查看订单 ›' : upcoming + ' 项 ›' }}</text>
        </button>
      </view>

      <view class="ui-surface">
        <view class="ui-row"><text class="ui-section-title inline-title">我的订单</text><button class="ui-link" @tap="orders">全部订单 ›</button></view>
        <view class="profile-order-grid">
          <button v-for="item in orderStatuses" :key="item" class="ui-choice order-shortcut" @tap="openOrders(item)">
            <view class="order-shortcut__art" aria-hidden="true">
              <image v-if="orderIcons[item]" :src="artwork + orderIcons[item]" class="order-shortcut__icon" mode="aspectFit" />
              <view v-else class="order-shortcut__clock" />
            </view>
            <text>{{ item }}</text>
            <text v-if="item === '待服务' && upcoming" class="order-shortcut__badge" :aria-label="upcoming + ' 项待服务'">{{ upcoming > 99 ? '99+' : upcoming }}</text>
          </button>
        </view>
      </view>

      <view class="ui-surface">
        <text class="ui-section-title">我的服务</text>
        <view v-for="item in serviceLinks" :key="item.id" class="service-row">
          <view class="service-row__identity">
            <image class="service-row__portrait" :src="artwork + item.portrait" mode="aspectFill" aria-hidden="true" />
            <view>
              <text class="service-row__name">{{ item.name }}</text><text class="ui-chip" :class="{ 'human-tag': item.id === 'human' }">{{ item.tag }}</text>
              <text class="ui-caption">{{ item.description }}</text>
            </view>
          </view>
          <view class="service-row__action"><UiButton variant="secondary" @press="support(item.id)">咨询 ›</UiButton></view>
        </view>
      </view>

      <view class="ui-surface">
        <view class="ui-row"><text class="ui-section-title inline-title">我的权益</text><text v-if="demoEnabled" class="ui-chip">演示</text></view>
        <template v-if="demoEnabled">
          <button v-for="benefit in benefits" :key="benefit.label" class="ui-link benefit-row" @tap="showBenefit(benefit)">
            <text><text class="benefit-row__mark" aria-hidden="true">◇</text>{{ benefit.label }}</text><text aria-hidden="true">›</text>
          </button>
        </template>
        <text v-else class="ui-caption">权益内容以门店后续公布为准。</text>
      </view>
      <UiButton v-if="profile" variant="secondary" @press="logout">退出登录</UiButton>
    </view>
  </view>
</template>

<style scoped>
.profile { position: relative; min-height: 100vh; }
.profile-background { position: absolute; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; opacity: .86; }
.profile-content { position: relative; }
.profile-account { display: flex; align-items: center; gap: var(--space-3); }
.profile-avatar { display: flex; align-items: center; justify-content: center; width: 52px; height: 52px; border-radius: 50%; flex-shrink: 0; color: var(--color-brand); background: var(--color-selection); }
.profile-account__text { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.profile-account__text .ui-section-title, .auth-title, .inline-title { margin: 0; }
.member { position: relative; min-height: 154px; }
.member__asset { position: absolute; width: 100%; height: 100%; left: 0; top: 0; }
.member__content { position: relative; padding: 31px 24px 15px; }
.member__title { display: block; font-family: var(--font-brand); color: #f8dfb8; font-size: 25px; }
.member__label { display: block; color: #f6e8d7; font-size: 12px; }
.member__demo { position: absolute; top: 39px; right: 26px; font-size: 11px; color: #f6e8d7; }
.member__metrics { display: flex; gap: 28px; }
.member__amount { display: block; color: #fae7c9; font-family: var(--font-brand); font-size: 25px; line-height: 1.25; }
.profile-shortcuts { display: grid; grid-template-columns: repeat(2, 1fr); text-align: center; align-items: center; }
.profile-shortcuts__label { display: block; color: var(--color-text); font-weight: 650; }
.profile-shortcuts__link { display: block; border-left: 1px solid var(--color-border); }
.profile-order-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.order-shortcut {
  position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 5px; min-height: 69px; padding: 4px 0; border-color: transparent; background: transparent;
}
.order-shortcut__art, .order-shortcut__icon { display: block; width: 26px; height: 26px; }
.order-shortcut__clock { position: relative; width: 20px; height: 20px; margin: 2px; box-sizing: border-box; border: 1.5px solid; border-radius: 50%; }
.order-shortcut__clock::after { content: ''; position: absolute; left: 8px; top: 3px; width: 5px; height: 7px; border-left: 1.5px solid; border-bottom: 1.5px solid; }
.order-shortcut__badge {
  position: absolute; top: 2px; right: 6px; min-width: 16px; padding: 0 2px;
  border-radius: 12px; background: #a22e46; color: white; font-size: 10px; line-height: 16px;
}
.service-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; }
.service-row + .service-row { border-top: 1px solid var(--color-border); }
.service-row__name { font-weight: 650; margin-right: 8px; }
.service-row__identity { display: flex; align-items: center; gap: var(--space-2); }
.service-row__portrait { width: 42px; height: 42px; border-radius: 50%; flex-shrink: 0; }
.human-tag { color: var(--color-error); background: var(--color-error-bg); }
.service-row__action { width: 78px; flex-shrink: 0; }
.benefit-row { display: flex; width: 100%; justify-content: space-between; font-size: var(--text-body); }
.benefit-row + .benefit-row { border-top: 1px solid var(--color-border); }
.benefit-row__mark { margin-right: var(--space-2); color: var(--color-brand); }
</style>
