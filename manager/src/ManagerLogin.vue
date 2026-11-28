<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { api, message, type Profile } from './api'

const emit = defineEmits<{ (event: 'login', profile: Profile): void }>()
const code = ref('')
const error = ref('')
const busy = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
let generation = 0

async function start() {
  const current = ++generation
  clearTimeout(timer)
  busy.value = true
  error.value = ''
  code.value = ''
  try {
    const challenge = await api<{ code: string; browser_key: string; expires_in: number }>('/auth/manager/start', 'POST')
    if (current !== generation) return
    code.value = challenge.code
    const expiresAt = Date.now() + challenge.expires_in * 1000
    const check = async () => {
      if (current !== generation) return
      if (Date.now() >= expiresAt) {
        code.value = ''
        error.value = '登录码已过期，请重新生成。'
        return
      }
      try {
        const result = await api<{ status: 'pending' } | { status: 'signed_in'; profile: Profile }>(
          '/auth/manager/exchange', 'POST', { browser_key: challenge.browser_key },
        )
        if (current !== generation) return
        if (result.status === 'signed_in') { emit('login', result.profile); return }
        timer = setTimeout(check, 2000)
      } catch (cause) {
        if (current !== generation) return
        code.value = ''
        error.value = message(cause)
      }
    }
    timer = setTimeout(check, 1500)
  } catch (cause) {
    if (current === generation) error.value = message(cause)
  } finally {
    if (current === generation) busy.value = false
  }
}

onUnmounted(() => { generation++; clearTimeout(timer) })
</script>

<template>
  <main class="login">
    <div class="login-brand">
      <span class="brand">素颜堂</span>
    </div>
    <div class="login-content">
      <h1>门店管理</h1>
      <p>在微信小程序的「我的」页面打开「确认网页登录」，输入此网页生成的登录码。</p>
      <button class="primary" :disabled="busy" @click="start">{{ code ? '重新生成登录码' : '生成登录码' }}</button>
      <div v-if="code" class="login-code" role="status">
        <code>{{ code.match(/.{1,4}/g)?.join(' ') }}</code>
        <p>等待小程序确认 · 5 分钟内有效</p>
      </div>
      <p v-if="error" role="alert" class="notice error">{{ error }}</p>
    </div>
  </main>
</template>
