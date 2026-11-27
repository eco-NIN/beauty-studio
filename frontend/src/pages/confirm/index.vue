<script setup lang="ts">
import PageTop from '../../components/PageTop.vue'
import { computed } from 'vue'
import BookingCard from '../../components/BookingCard.vue'
import PageIntro from '../../components/PageIntro.vue'
import StatusPanel from '../../components/StatusPanel.vue'
import UiButton from '../../components/UiButton.vue'
import { getProfile } from '../../services/booking'
import { lastSubmittedBooking } from '../../services/booking-session'
import { openOrdersFromBooking } from '../../services/orders'

const result = computed(() => {
  const latest = lastSubmittedBooking()
  return latest && latest.ownerId === getProfile()?.id ? latest : null
})

</script>

<template>
  <view class="ui-page ui-stack">
    <PageTop back />
    <PageIntro :title="result ? '预约成功' : '预约结果'" />
    <StatusPanel v-if="!result" title="没有可展示的预约结果" description="可以在我的订单查看已保存的记录。" />
    <BookingCard v-else :booking="result" :highlighted="true" :show-actions="false" />
    <UiButton @press="openOrdersFromBooking">查看我的订单 ›</UiButton>
  </view>
</template>
