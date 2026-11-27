<script setup lang="ts">
import { computed } from 'vue'
import BookingCard from '../../components/BookingCard.vue'
import PageIntro from '../../components/PageIntro.vue'
import StatusPanel from '../../components/StatusPanel.vue'
import UiButton from '../../components/UiButton.vue'
import { getProfile } from '../../services/booking'
import { lastSubmittedBooking } from '../../services/booking-session'

const result = computed(() => {
  const latest = lastSubmittedBooking()
  return latest && latest.ownerId === getProfile()?.id ? latest : null
})

function viewBookings() { uni.switchTab({ url: '/pages/appointments/index' }) }
</script>

<template>
  <view class="ui-page ui-stack">
    <PageIntro :title="result ? '预约成功' : '预约结果'" />
    <StatusPanel v-if="!result" title="没有可展示的预约结果" description="可以在预约列表查看已保存的记录。" />
    <BookingCard v-else :booking="result" :highlighted="true" :show-actions="false" />
    <UiButton @press="viewBookings">查看我的预约 ›</UiButton>
  </view>
</template>
