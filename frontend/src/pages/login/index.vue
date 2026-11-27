<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { ref } from 'vue'
import HomeBrand from '../../components/HomeBrand.vue'
import StatusPanel from '../../components/StatusPanel.vue'
import UiButton from '../../components/UiButton.vue'
import { type Role, demoEnabled, roleLabels, signIn } from '../../services/booking'
import { backendEnabled, signInWithWechat } from '../../services/api'

const choices: readonly Role[] = ['customer', 'staff', 'owner']
const role = ref<Role>('customer')
const signingIn = ref(false)
const error = ref('')

async function enter() {
  if ((!demoEnabled && !backendEnabled) || signingIn.value) return
  signingIn.value = true
  error.value = ''
  try {
    if (backendEnabled) await signInWithWechat()
    else await signIn(role.value)
    uni.navigateBack({ fail: () => uni.switchTab({ url: '/pages/profile/index' }) })
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '暂时无法登录，请重试。'
  } finally {
    signingIn.value = false
  }
}
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <HomeBrand :module="{ id: 'login', type: 'brand', visible: true }" />
    <view v-if="demoEnabled" class="login-options">
      <text class="ui-section-title">选择身份</text>
      <view class="login-options__roles">
        <button
          v-for="option in choices"
          :key="option"
          class="ui-choice"
          :class="{ 'ui-choice--selected': role === option }"
          :aria-label="roleLabels[option] + (role === option ? '，已选' : '')"
          :disabled="signingIn"
          hover-class="ui-choice--pressed"
          @tap="role = option"
        >{{ roleLabels[option] }}</button>
      </view>
      <UiButton :loading="signingIn" @press="enter">{{ signingIn ? '正在登录' : '登录' }}</UiButton>
    </view>
    <UiButton v-else-if="backendEnabled" :loading="signingIn" @press="enter">{{ signingIn ? '正在登录' : '微信登录' }}</UiButton>
    <StatusPanel v-else title="微信登录暂未开放" />
    <StatusPanel v-if="error" title="登录失败" :description="error" tone="error" />
  </view>
</template>

<style scoped>
.login-options {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.login-options .ui-section-title {
  margin-bottom: 0;
}

.login-options__roles {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-2);
}
</style>
