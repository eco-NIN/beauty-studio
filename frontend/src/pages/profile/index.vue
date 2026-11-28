<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onShow } from '@dcloudio/uni-app'
import { ref } from 'vue'
import RoleBadge from '../../components/RoleBadge.vue'
import UiButton from '../../components/UiButton.vue'
import { type Profile, demoEnabled, getProfile, signOut } from '../../services/booking'
import { type OrderStatus, filterOrderRecords, listOrderRecords, openOrders, orderStatuses } from '../../services/orders'
import { apiProfile, approveManager, backendEnabled, refreshApiProfile } from '../../services/api'

const profile = ref<Profile | null>(null)
const memberImageReady = ref(false)
const needsName = ref(false)
const upcoming = ref<number | null>(null)
const statusShortcuts = backendEnabled ? orderStatuses.filter(item => item === '待服务' || item === '已完成') : orderStatuses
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
const approving = ref(false)
const approvalCode = ref('')
const showApproval = ref(false)

function openLogin() { uni.navigateTo({ url: '/pages/login/index' }) }
function orders() { openOrders('全部') }
function support(id: 'ai' | 'human') { uni.navigateTo({ url: '/pages/support/index?type=' + id }) }
function showBenefit(benefit: typeof benefits[number]) {
  uni.showModal({ title: benefit.label, content: benefit.description, showCancel: false, confirmText: '知道了' })
}
async function logout() {
  try {
    await signOut()
    refreshVersion += 1
    profile.value = null
    needsName.value = false
    upcoming.value = null
    showApproval.value = false
    approvalCode.value = ''
  } catch (cause) {
    uni.showToast({ title: cause instanceof Error ? cause.message : '退出失败，请重试。', icon: 'none' })
  }
}

function copyAccount() {
  if (profile.value) uni.setClipboardData({ data: profile.value.id })
}

async function authorizeBrowser() {
  if (approving.value) return
  const code = approvalCode.value.replace(/\s/g, '')
  if (!/^[a-f0-9]{12}$/i.test(code)) {
    uni.showToast({ title: '请输入网页上的 12 位登录码。', icon: 'none' })
    return
  }
  approving.value = true
  try {
    await approveManager(code)
    showApproval.value = false
    approvalCode.value = ''
    uni.showToast({ title: '已确认，请返回网页登录。', icon: 'none' })
  } catch (cause) {
    uni.showToast({ title: cause instanceof Error ? cause.message : '确认失败，请重试。', icon: 'none' })
  } finally { approving.value = false }
}

onShow(async () => {
  const version = ++refreshVersion
  const cached = backendEnabled ? apiProfile() : null
  profile.value = backendEnabled ? cached : getProfile()
  needsName.value = !!cached?.needsName
  upcoming.value = null
  if (!profile.value) return
  try {
    if (backendEnabled) {
      const verified = await refreshApiProfile()
      if (version !== refreshVersion) return
      profile.value = verified
      needsName.value = !!verified?.needsName
      if (!verified || verified.needsName) return
    }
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
    <PageTop />
    <view class="ui-stack profile-content">
      <view v-if="profile" class="profile-account">
        <text class="profile-account__name">{{ profile.name }}</text>
        <RoleBadge :role="profile.role" />
        <button v-if="backendEnabled" class="ui-link" @tap="copyAccount">复制账号 ID</button>
      </view>
      <button v-else class="ui-link profile-account__login" :disabled="!demoEnabled && !backendEnabled" @tap="openLogin">
        {{ demoEnabled || backendEnabled ? '登录账号 ›' : '登录暂未开放' }}
      </button>
      <view v-if="backendEnabled && profile" class="profile-section">
        <text class="ui-caption">账号 ID：{{ profile.id }}</text>
        <button v-if="needsName" class="ui-link" @tap="openLogin">完善真实姓名 ›</button>
      </view>
      <view v-if="backendEnabled && profile && !needsName && profile.role !== 'customer'" class="profile-section ui-stack">
        <button class="ui-link profile-account__login" :disabled="approving" @tap="showApproval = !showApproval">
          {{ showApproval ? '收起网页登录' : '确认网页登录 ›' }}
        </button>
        <view v-if="showApproval" class="ui-stack">
          <input v-model="approvalCode" class="manager-code" :maxlength="14" aria-label="网页登录码" placeholder="输入网页生成的登录码" />
          <UiButton variant="secondary" :loading="approving" @press="authorizeBrowser">确认此网页登录</UiButton>
        </view>
      </view>

      <view class="member">
        <view v-if="!memberImageReady" class="member__fallback" aria-hidden="true" />
        <image src="/static/v3/member-ribbon.png" class="member__asset" mode="aspectFit" aria-hidden="true"
          @load="memberImageReady = true" @error="memberImageReady = false" />
        <view class="member__content">
          <text class="member__title">悦颜黑金卡</text>
          <view v-if="demoEnabled" class="member__metrics">
            <view><text class="member__amount">2680</text><text class="member__label">储值余额</text></view>
            <view><text class="member__amount">3200</text><text class="member__label">积分</text></view>
          </view>
          <text v-else class="member__label">会员权益待门店配置</text>
        </view>
      </view>

      <view class="profile-section">
        <view class="ui-row profile-section__heading">
          <text class="ui-section-title profile-section__title">我的订单</text>
          <button class="ui-link profile-section__link" @tap="orders">全部订单 ›</button>
        </view>
        <view class="profile-order-grid" :class="{ 'profile-order-grid--live': backendEnabled }">
          <button v-for="item in statusShortcuts" :key="item" class="ui-link order-shortcut"
            hover-class="profile-row--pressed" @tap="openOrders(item)">
            <view class="order-shortcut__art" aria-hidden="true">
              <image v-if="orderIcons[item]" :src="artwork + orderIcons[item]" class="order-shortcut__icon" mode="aspectFit" />
              <view v-else class="order-shortcut__clock" />
            </view>
            <text>{{ item }}</text>
            <text v-if="item === '待服务' && upcoming" class="order-shortcut__badge" :aria-label="upcoming + ' 项待服务'">{{ upcoming > 99 ? '99+' : upcoming }}</text>
          </button>
        </view>
      </view>

      <view class="profile-section">
        <view class="profile-section__heading">
          <text class="ui-section-title profile-section__title">我的服务</text>
        </view>
        <button v-for="item in serviceLinks" :key="item.id" class="ui-link profile-row service-row"
          hover-class="profile-row--pressed" @tap="support(item.id)">
          <view class="service-row__identity">
            <image class="service-row__portrait" :src="artwork + item.portrait" mode="aspectFill" aria-hidden="true" />
            <view>
              <text class="service-row__name">{{ item.name }}</text><text class="ui-chip" :class="{ 'human-tag': item.id === 'human' }">{{ item.tag }}</text>
              <text class="ui-caption">{{ item.description }}</text>
            </view>
          </view>
          <text class="service-row__action">咨询 ›</text>
        </button>
      </view>

      <view class="profile-section">
        <view class="profile-section__heading">
          <text class="ui-section-title profile-section__title">我的权益</text>
        </view>
        <template v-if="demoEnabled">
          <button v-for="benefit in benefits" :key="benefit.label" class="ui-link profile-row benefit-row"
            hover-class="profile-row--pressed" @tap="showBenefit(benefit)">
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
.profile-account { display: flex; align-items: center; flex-wrap: wrap; gap: var(--space-2); min-height: var(--touch-target); padding: 0 var(--space-2); }
.profile-account__name, .profile-account__login { font-size: var(--text-body); font-weight: 700; }
.profile-account__login { align-self: flex-start; }
.manager-code { min-height: var(--touch-target); padding: 0 var(--space-2); border: 1px solid var(--color-border); border-radius: 8px; }
.profile-section { padding: 0 var(--space-2); }
.profile-section__heading { display: flex; align-items: center; min-height: var(--touch-target); }
.profile-section__title { margin: 0; }
.profile-section__link { padding: 0 0 0 var(--space-2); }
.member { position: relative; aspect-ratio: 720 / 316; min-height: 135px; }
.member__fallback {
  position: absolute; top: 16%; right: 7%; bottom: 8%; left: 7%; border-radius: 14px;
  background: linear-gradient(135deg, #342a22, #171310 66%, #3d2f20);
}
.member__asset { position: absolute; width: 100%; height: 100%; left: 0; top: 0; }
.member__content { position: absolute; top: 24%; left: 12%; right: 12%; display: grid; gap: var(--space-2); }
.member__title {
  display: block; color: #f8dfb8; font-family: var(--font-brand);
  font-size: var(--text-title); font-weight: 700; line-height: var(--line-title);
}
.member__label { display: block; color: #f6e8d7; font-size: 12px; line-height: 1.35; }
.member__metrics { display: grid; grid-template-columns: repeat(2, minmax(0, 74px)); gap: var(--space-3); }
.member__amount {
  display: block; color: #fae7c9; font-family: var(--font-brand); font-variant-numeric: tabular-nums;
  font-size: 22px; line-height: 1.2; margin-bottom: 2px;
}
.profile-order-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.profile-order-grid--live { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.order-shortcut {
  position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 5px; min-height: 64px; padding: 4px 0; color: var(--color-text); line-height: var(--line-title);
}
.order-shortcut__art, .order-shortcut__icon { display: block; width: 26px; height: 26px; }
.order-shortcut__clock { position: relative; width: 20px; height: 20px; margin: 2px; box-sizing: border-box; border: 1.5px solid; border-radius: 50%; }
.order-shortcut__clock::after { content: ''; position: absolute; left: 8px; top: 3px; width: 5px; height: 7px; border-left: 1.5px solid; border-bottom: 1.5px solid; }
.order-shortcut__badge {
  position: absolute; top: 2px; right: 6px; min-width: 16px; padding: 0 2px;
  border-radius: 12px; background: #a22e46; color: white; font-size: 10px; line-height: 16px;
}
.profile-row {
  display: flex; width: 100%; justify-content: space-between; gap: var(--space-2); padding: 0;
  box-sizing: border-box; border-radius: 0; text-align: left; line-height: var(--line-body);
}
.profile-row + .profile-row { border-top: 1px solid var(--color-border); }
.profile-row--pressed { background: var(--color-selection); }
.service-row { min-height: 62px; padding: var(--space-2) 0; }
.service-row__name { color: var(--color-text); font-size: var(--text-body); font-weight: 700; margin-right: 8px; }
.service-row__identity { display: flex; align-items: center; gap: var(--space-2); }
.service-row__portrait { width: 42px; height: 42px; border-radius: 50%; flex-shrink: 0; }
.human-tag { color: var(--color-error); background: var(--color-error-bg); }
.service-row__action { flex-shrink: 0; }
.benefit-row { color: var(--color-text); font-size: var(--text-body); }
.benefit-row__mark { margin-right: var(--space-2); color: var(--color-brand); }
</style>
