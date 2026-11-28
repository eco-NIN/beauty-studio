<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ApiError, api, message, type Profile } from './api'
import ManagerLogin from './ManagerLogin.vue'
import Workspace from './Workspace.vue'

const profile = ref<Profile | null>(null)
const checked = ref(false)
const error = ref('')
const storeId = ref('')
const membership = computed(() => profile.value?.memberships.find(item => item.store_id === storeId.value))

function signedIn(user: Profile) {
  profile.value = user
  storeId.value = user.memberships[0]?.store_id ?? ''
}

async function refresh() {
  error.value = ''
  try { signedIn(await api<Profile>('/auth/me')) }
  catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 401)) error.value = message(cause)
  } finally { checked.value = true }
}

async function logout() {
  error.value = ''
  try { await api('/auth/logout', 'POST') }
  catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 401)) { error.value = message(cause); return }
  }
  profile.value = null
}

onMounted(refresh)
</script>

<template>
  <p v-if="!checked" class="standalone">正在检查登录…</p>
  <template v-else-if="profile">
    <header class="site-header">
      <div class="brand site-brand"><span>素颜堂</span><small>门店管理</small></div>
      <div class="account-bar toolbar">
        <label v-if="profile.memberships.length > 1">门店
          <select v-model="storeId">
            <option v-for="item in profile.memberships" :key="item.store_id" :value="item.store_id">{{ item.slug }}</option>
          </select>
        </label>
        <span class="account-name">{{ profile.name }}</span>
        <span class="account-role">{{ membership?.role === 'owner' ? '店主' : membership ? '店员' : '权限已取消' }}</span>
        <button class="muted-button" @click="logout">退出</button>
      </div>
    </header>
    <p v-if="error" class="standalone notice error" role="alert">{{ error }}</p>
    <Workspace v-if="membership" :key="membership.store_id" :membership="membership" :account-id="profile.id" />
    <main v-else class="standalone"><p>当前账号没有可管理的门店。请联系店主。</p></main>
  </template>
  <template v-else>
    <div v-if="error" class="standalone" role="alert"><p class="error">{{ error }}</p><button @click="refresh">重试</button></div>
    <ManagerLogin @login="signedIn" />
  </template>
</template>
