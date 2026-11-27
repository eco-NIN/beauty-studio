<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { onShow } from '@dcloudio/uni-app'
import LoadState from '../../components/LoadState.vue'
import PageIntro from '../../components/PageIntro.vue'
import ServiceCard from '../../components/ServiceCard.vue'
import { listServices } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Service } from '../../services/catalog'
import { useLoad } from '../../services/use-load'

const { data, loading, error, load } = useLoad<readonly Service[]>([])
function refresh() { return load(listServices) }
function detail(id: string) { uni.navigateTo({ url: '/pages/service-detail/index?id=' + encodeURIComponent(id) }) }
function reserve(projectId: string) { openSchedule({ projectId }) }
onShow(refresh)
</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <PageIntro title="护理项目" subtitle="挑选适合你的护理" />
    <LoadState :loading="loading" :error="error" :empty="!data.length" empty-title="暂无可预约项目" @retry="refresh">
      <view>
        <view v-for="item in data" :key="item.id" class="ui-list-entry">
          <ServiceCard :service="item" @select="detail" @reserve="reserve" />
        </view>
      </view>
    </LoadState>
  </view>
</template>
