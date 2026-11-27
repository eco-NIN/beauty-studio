<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionBar from './ActionBar.vue'
import LoadState from './LoadState.vue'
import PageIntro from './PageIntro.vue'
import StatusPanel from './StatusPanel.vue'
import UiButton from './UiButton.vue'
import {
  type Slot, BookingError, getBooking, getDateOptions, getProfile, listServices, listSlots, listTherapists, submitBooking,
} from '../services/booking'
import { type ScheduleOptions, finishBooking, newRequestId } from '../services/booking-session'
import { type Service, type Therapist, formatPrice } from '../services/catalog'
import { useLoad } from '../services/use-load'

const props = defineProps<{ options?: ScheduleOptions; tabEntry?: boolean; activation: number }>()
const emit = defineEmits<{ (event: 'completed'): void }>()

const dates = getDateOptions()
const date = ref(dates[0].id)
const projectId = ref(props.options?.projectId ?? '')
const therapistId = ref(props.options?.therapistId ?? '')
const slotId = ref('')
const note = ref('')
const noteFocused = ref(false)
const submitting = ref(false)
const submissionError = ref('')
const bookingId = props.options?.bookingId
let requestId = newRequestId()

const { data, loading, error, load } = useLoad<{ services: readonly Service[]; therapists: readonly Therapist[] }>({
  services: [], therapists: [],
})
const { data: slots, loading: slotsLoading, error: slotsError, load: loadSlots } = useLoad<readonly Slot[]>([])
const project = computed(() => data.value.services.find(item => item.id === projectId.value))
const selectedSlot = computed(() => slots.value.find(item => item.id === slotId.value))
const matchingTherapists = computed(() => data.value.therapists.filter(item =>
  (!project.value || item.projects.includes(project.value.id))
  && (!selectedSlot.value || selectedSlot.value.therapistIds.includes(item.id)),
))
const ready = computed(() => !!project.value && !!selectedSlot.value?.remaining
  && matchingTherapists.value.length > 0 && (!therapistId.value || matchingTherapists.value.some(item => item.id === therapistId.value))
  && !slotsLoading.value && !slotsError.value)

function usable(slot: Slot) {
  return !!slot.remaining && (therapistId.value ? slot.therapistIds.includes(therapistId.value) : !!slot.therapistIds.length)
}

async function refreshSlots() {
  const requestedDate = date.value
  const requestedProject = projectId.value
  await loadSlots(() => listSlots(requestedDate, requestedProject, bookingId))
  if (date.value !== requestedDate || projectId.value !== requestedProject || slotsLoading.value || slotsError.value) return
  if (selectedSlot.value && !usable(selectedSlot.value)) slotId.value = ''
}

async function refresh() {
  await load(async () => {
    const [services, therapists, booking] = await Promise.all([
      listServices(), listTherapists(), bookingId ? getBooking(bookingId) : Promise.resolve(null),
    ])
    if (bookingId && booking?.status !== '待服务') throw new Error('此预约已无法改约。')
    if (booking) {
      date.value = booking.date
      projectId.value = booking.service.id
      therapistId.value = booking.therapist.id
      slotId.value = booking.slot.id
      note.value = booking.note
    }
    return { services, therapists }
  })
  if (!error.value && data.value.services.length) await refreshSlots()
}

function changeDate(id: string) {
  if (id === date.value) return
  date.value = id
  slotId.value = ''
  submissionError.value = ''
  void refreshSlots()
}
function changeProject(id: string) {
  if (id === projectId.value) return
  projectId.value = id
  const advisor = data.value.therapists.find(item => item.id === therapistId.value)
  if (advisor && !advisor.projects.includes(id)) therapistId.value = ''
  submissionError.value = ''
  void refreshSlots()
}
function chooseSlot(id: string) {
  slotId.value = id
  submissionError.value = ''
}
function changeTherapist(id: string) {
  therapistId.value = id
  submissionError.value = ''
}

async function submit() {
  if (!ready.value || submitting.value) return
  if (!getProfile()) {
    uni.navigateTo({ url: '/pages/login/index' })
    return
  }
  submitting.value = true
  submissionError.value = ''
  try {
    const booking = await submitBooking({
      requestId, bookingId, serviceId: projectId.value, date: date.value, slotId: slotId.value,
      therapistId: therapistId.value, note: note.value,
    })
    finishBooking(booking)
    if (props.tabEntry) {
      date.value = dates[0].id
      projectId.value = ''
      therapistId.value = ''
      slotId.value = ''
      note.value = ''
      requestId = newRequestId()
    }
    emit('completed')
  } catch (cause) {
    submissionError.value = cause instanceof Error ? cause.message : '未能保存预约，请重试。'
    uni.showToast({ title: submissionError.value, icon: 'none' })
    if (cause instanceof BookingError && cause.code === 'conflict') {
      requestId = newRequestId()
      await refreshSlots()
    }
  } finally {
    submitting.value = false
  }
}

function advisors() { uni.navigateTo({ url: '/pages/advisors/index' }) }

void refresh()
watch(() => props.activation, () => {
  if (!loading.value && data.value.services.length && !submitting.value) void refreshSlots()
})
</script>

<template>
  <view class="ui-page ui-page--action ui-stack">
    <PageIntro :title="bookingId ? '调整到店预约' : '预约到店'" subtitle="BEAUTY APPOINTMENT" />
    <LoadState :loading="loading" :error="error" :empty="!data.services.length" empty-title="暂无可预约项目" @retry="refresh">
      <view class="ui-stack">
        <view class="ui-surface">
          <text class="ui-section-title">选择日期</text>
          <scroll-view class="date-scroll" scroll-x><view class="date-strip">
            <button v-for="day in dates" :key="day.id" class="ui-choice date-choice" :disabled="submitting"
              :class="{ 'ui-choice--selected': day.id === date }" :aria-label="day.label + (day.id === date ? '，已选' : '')"
              @tap="changeDate(day.id)">
              <text>{{ day.weekday }}</text><text class="choice-caption">{{ day.label }}</text>
            </button>
          </view></scroll-view>
        </view>
        <view>
          <view class="ui-row section-head"><text class="ui-section-title">选择时段</text><text class="ui-caption">每段 2 小时 · 限 5 人</text></view>
          <LoadState :loading="slotsLoading" :error="slotsError" :empty="!slots.length" empty-title="当天暂无可约时段" @retry="refreshSlots">
            <view class="slot-grid">
              <button v-for="slot in slots" :key="slot.id" class="ui-choice slot-choice" :disabled="submitting || !usable(slot)"
                :class="{ 'ui-choice--selected': slot.id === slotId }" @tap="chooseSlot(slot.id)">
                <text>{{ slot.label }}</text>
                <text class="choice-caption">{{ !slot.remaining ? '已满' : !usable(slot) ? '不可约' : '余 ' + slot.remaining + ' 位' }}</text>
              </button>
            </view>
          </LoadState>
        </view>
        <view class="ui-surface">
          <view class="ui-row section-head"><text class="ui-section-title">选择项目</text><text v-if="project" class="ui-caption">可更换</text></view>
          <view class="ui-stack">
            <button v-for="item in data.services" :key="item.id" class="ui-choice project-choice" :disabled="submitting"
              :class="{ 'ui-choice--selected': item.id === projectId }" @tap="changeProject(item.id)">
              <image :src="item.cover" class="project-choice__image" mode="aspectFill" />
              <view class="project-choice__text"><text>{{ item.name }}</text><text class="ui-money choice-caption">{{ formatPrice(item.priceCents) }} 元</text></view>
              <text class="project-choice__mark" aria-hidden="true">{{ item.id === projectId ? '●' : '○' }}</text>
            </button>
          </view>
        </view>
        <view class="ui-surface">
          <view class="ui-row section-head">
            <text class="ui-section-title">选择技师</text>
            <button class="ui-link" :disabled="submitting" @tap="advisors">美容顾问 ›</button>
          </view>
          <view v-if="matchingTherapists.length" class="therapist-grid">
            <button class="ui-choice therapist-choice" :class="{ 'ui-choice--selected': !therapistId }"
              :disabled="submitting" @tap="changeTherapist('')">门店安排</button>
            <button v-for="item in matchingTherapists" :key="item.id" class="ui-choice therapist-choice"
              :class="{ 'ui-choice--selected': item.id === therapistId }" :disabled="submitting" @tap="changeTherapist(item.id)">
              <image :src="item.portrait" class="therapist-choice__portrait" mode="aspectFill" />
              <text>{{ item.name }}</text>
            </button>
          </view>
          <text v-else class="ui-caption">暂无匹配的技师，可以更换项目或时间。</text>
        </view>
        <view class="ui-surface">
          <view class="ui-row section-head"><text class="ui-section-title">备注</text><text class="ui-caption">{{ note.length }}/200</text></view>
          <textarea v-model="note" class="note" :maxlength="200" placeholder="填写希望门店提前了解的事项（选填）"
            :disabled="submitting" :cursor-spacing="16" @focus="noteFocused = true" @blur="noteFocused = false" />
        </view>
        <StatusPanel v-if="submissionError" title="预约未完成" :description="submissionError" tone="error" />
      </view>
    </LoadState>
    <ActionBar v-if="!loading && !error && data.services.length && !noteFocused">
      <view class="ui-row">
        <view><text class="ui-caption">合计</text><text class="ui-money total">{{ project ? formatPrice(project.priceCents) + ' 元' : '—' }}</text></view>
        <view class="schedule-submit">
          <UiButton :disabled="!ready" :loading="submitting" @press="submit">
            {{ submitting ? '正在提交' : bookingId ? '确认改约' : '确认预约' }}
          </UiButton>
        </view>
      </view>
    </ActionBar>
  </view>
</template>

<style scoped>
.date-scroll { width: 100%; white-space: nowrap; }
.date-strip { display: inline-flex; gap: 4px; }
.date-choice { flex: 0 0 46px; width: 46px; padding: 6px 0; font-size: 12px; }
.choice-caption { display: block; margin-top: var(--space-1); }
.slot-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.slot-choice { min-height: 58px; }
.section-head { margin-bottom: var(--space-3); }
.section-head .ui-section-title { margin: 0; }
.project-choice { display: flex; align-items: center; gap: var(--space-3); text-align: left; }
.project-choice__image { width: 46px; height: 40px; flex-shrink: 0; border-radius: 6px; }
.project-choice__text { flex: 1; min-width: 0; }
.project-choice__mark { color: var(--color-brand); }
.therapist-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-2); }
.therapist-choice { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; min-height: 74px; }
.therapist-choice__portrait { width: 30px; height: 30px; border-radius: 50%; }
.note { width: 100%; box-sizing: border-box; min-height: 68px; height: 68px; padding: var(--space-2); border-radius: 8px; background: var(--color-background); font-size: 14px; }
.total { display: block; font-size: 17px; }
.schedule-submit { width: 52%; }
</style>
