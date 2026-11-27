<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onLoad } from '@dcloudio/uni-app'
import { ref } from 'vue'
import PageIntro from '../../components/PageIntro.vue'
import StatusPanel from '../../components/StatusPanel.vue'

const title = ref('我的顾问（AI）')
onLoad(query => { if (query?.type === 'human') title.value = '在线客服（人工）' })
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <PageIntro :title="title" />
    <StatusPanel title="暂未开放" description="此服务将在后续版本接入。" />
  </view>
</template>
