<script setup lang="ts">
import { onLoad, onShow } from '@dcloudio/uni-app'
import { ref } from 'vue'
import BookingForm from '../../components/BookingForm.vue'
import { type ScheduleOptions, openBookingResult } from '../../services/booking-session'

const options = ref<ScheduleOptions | null>(null)
const activation = ref(0)

onLoad(query => {
  options.value = {
    projectId: typeof query?.projectId === 'string' ? query.projectId : undefined,
    therapistId: typeof query?.therapistId === 'string' ? query.therapistId : undefined,
    bookingId: typeof query?.bookingId === 'string' ? query.bookingId : undefined,
  }
})
onShow(() => { activation.value += 1 })
</script>

<template>
  <BookingForm v-if="options" :options="options" :activation="activation" @completed="openBookingResult(false)" />
</template>
