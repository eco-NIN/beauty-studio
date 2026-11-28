<script setup lang="ts">
import { onPullDownRefresh, onShow } from '@dcloudio/uni-app'
import { ref } from 'vue'
import BookingForm from '../../components/BookingForm.vue'
import { openBookingResult } from '../../services/booking-session'

const activation = ref(0)
const form = ref<{ refresh: () => Promise<void> } | null>(null)
onShow(() => { activation.value += 1 })
onPullDownRefresh(async () => {
  try { await form.value?.refresh() }
  finally { uni.stopPullDownRefresh() }
})
</script>

<template>
  <BookingForm ref="form" tab-entry :activation="activation" @completed="openBookingResult(true)" />
</template>
