<script setup lang="ts">
import { onShow } from '@dcloudio/uni-app'
import { ref } from 'vue'
import BookingForm from '../../components/BookingForm.vue'
import { openBookingResult } from '../../services/booking-session'

const activation = ref(0)
onShow(() => { activation.value += 1 })
</script>

<template>
  <BookingForm tab-entry :activation="activation" @completed="openBookingResult(true)" />
</template>
