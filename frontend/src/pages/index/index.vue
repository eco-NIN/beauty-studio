<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app'
import HomeActivity from '../../components/HomeActivity.vue'
import HomeBrand from '../../components/HomeBrand.vue'
import HomeFeatured from '../../components/HomeFeatured.vue'
import LoadState from '../../components/LoadState.vue'
import { listActivities, listServices } from '../../services/booking'
import { openSchedule } from '../../services/booking-session'
import { type Activity, type Service } from '../../services/catalog'
import { resolveHomeLayout } from '../../services/home-layout'
import { useLoad } from '../../services/use-load'

const modules = resolveHomeLayout()
const dev = import.meta.env.DEV
const { data, loading, error, load } = useLoad<{ activities: readonly Activity[]; services: readonly Service[] }>({
  activities: [], services: [],
})

function refresh() {
  return load(async () => {
    const [activities, services] = await Promise.all([listActivities(), listServices()])
    return { activities, services }
  })
}
function detail(id: string) {
  uni.navigateTo({ url: '/pages/service-detail/index?id=' + encodeURIComponent(id) })
}
function showAll() { uni.navigateTo({ url: '/pages/catalog/index' }) }
function reserve(projectId: string) { openSchedule({ projectId }) }
onShow(refresh)
</script>

<template>
  <view class="ui-page ui-stack home">
    <!-- Static component branches keep the module registry compatible with WeChat builds. -->
    <view v-for="module in modules" :key="module.id">
      <HomeBrand v-if="module.type === 'brand'" :module="module" />
      <LoadState
        v-else-if="module.type === 'activity'"
        :loading="loading && !data.activities.length"
        :error="error"
        :empty="!data.activities.length"
        empty-title="暂无门店活动"
        @retry="refresh"
      >
        <HomeActivity v-if="data.activities[0]" :module="module" :activity="data.activities[0]" @select="detail" />
      </LoadState>
      <LoadState
        v-else-if="module.type === 'featured'" :loading="loading && !data.services.length"
        :error="error"
        :empty="!data.services.length"
        empty-title="暂无可预约项目"
        @retry="refresh"
      >
        <HomeFeatured :title="module.title" :services="data.services" @all="showAll" @select="detail" @reserve="reserve" />
      </LoadState>
    </view>
    <navigator v-if="dev" url="/pages/diagnostics/index" class="ui-link">开发检查</navigator>
  </view>
</template>

<style scoped>
.home {
  min-height: 100vh;
  background:
    radial-gradient(ellipse at 106% 4%, #e8bdbd9c 1%, #fffaf3a8 23%, transparent 42%),
    radial-gradient(ellipse at -6% 58%, #efc2c6a1 2%, #fffdf9a6 24%, transparent 46%),
    linear-gradient(137deg, #fff9f6 10%, #fcf4ed 59%, #f6e7e4 100%);
}
</style>
