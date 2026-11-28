<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import ActionBar from './ActionBar.vue'
import LoadState from './LoadState.vue'
import PageIntro from './PageIntro.vue'
import PageTop from './PageTop.vue'
import StatusPanel from './StatusPanel.vue'
import UiButton from './UiButton.vue'
import {
  type BookingDraft, type Slot, BookingError, getBooking, getBookingWeeks, getDateOptions, getProfile, listServices, listSlots, listTherapists, submitBooking,
} from '../services/booking'
import { type ScheduleOptions, finishBooking, newRequestId } from '../services/booking-session'
import { type Service, type Therapist, formatPrice } from '../services/catalog'
import { useLoad } from '../services/use-load'
import { backendEnabled } from '../services/api'
import { liveToday, liveWeek, liveWeekOffset, pendingLiveBooking } from '../services/live-booking'

const props = defineProps<{ options?: ScheduleOptions; tabEntry?: boolean; activation: number }>()
const emit = defineEmits<{ (event: 'completed'): void }>()

const dates = getDateOptions()
const weeks = getBookingWeeks()
const week = ref(0)
const storeToday = ref('')
const date = ref(backendEnabled ? '' : dates[0].id)
const visibleDays = computed(() => backendEnabled && storeToday.value ? liveWeek(storeToday.value, week.value) : weeks[week.value])
const projectId = ref(props.options?.projectId ?? '')
const therapistId = ref(backendEnabled ? '' : props.options?.therapistId ?? '')
const originalSlotId = ref('')
const slotId = ref('')
const note = ref('')
const noteExpanded = ref(false)
const noteFocused = ref(false)
const submitting = ref(false)
const submissionError = ref('')
const pendingSubmission = ref(backendEnabled ? pendingLiveBooking() : null)
const bookingId = props.options?.bookingId
let requestId = newRequestId()
let submittedSelection = ''
let editingLoaded = false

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
const ready = computed(() => !!project.value && !!selectedSlot.value && usable(selectedSlot.value)
  && (backendEnabled || (matchingTherapists.value.length > 0 && (!therapistId.value || matchingTherapists.value.some(item => item.id === therapistId.value))))
  && !slotsLoading.value && !slotsError.value)

function usable(slot: Slot) {
  if (backendEnabled) return slot.id === originalSlotId.value || slot.status === 'available'
  return !!slot.remaining && (therapistId.value ? slot.therapistIds.includes(therapistId.value) : !!slot.therapistIds.length)
}

function slotCaption(slot: Slot) {
  if (backendEnabled && slot.id === originalSlotId.value) return '当前预约'
  if (slot.status === 'closed') return slot.closedReason || '不可约'
  if (!slot.remaining) return '已满'
  return usable(slot) ? (slot.inProgress ? '进行中 · ' : '') + '余 ' + slot.remaining + ' 位' : '不可约'
}

async function refreshSlots() {
  const requestedDate = date.value
  const requestedProject = projectId.value
  await loadSlots(() => listSlots(requestedDate, requestedProject, bookingId))
  if (date.value !== requestedDate || projectId.value !== requestedProject || slotsLoading.value || slotsError.value) return
  if (slotId.value && (!selectedSlot.value || !usable(selectedSlot.value))) slotId.value = ''
}

async function refresh() {
  if (submitting.value) return
  await load(async () => {
    const [services, therapists, booking, today] = await Promise.all([
      listServices(), listTherapists(), bookingId ? getBooking(bookingId) : Promise.resolve(null),
      backendEnabled ? liveToday() : Promise.resolve(''),
    ])
    storeToday.value = today
    if (!date.value) date.value = today
    if (bookingId && booking?.status !== '待服务') throw new Error('此预约已无法改约。')
    const changeDeadline = booking?.changesUntil || booking?.startsAt
    if (changeDeadline && Date.parse(changeDeadline) <= Date.now()) throw new Error('时段已开始，请联系门店。')
    if (booking && (!backendEnabled || !editingLoaded)) {
      date.value = booking.date
      week.value = backendEnabled ? liveWeekOffset(today, booking.date)
        : Math.max(0, weeks.findIndex(days => days.some(day => day.id === booking.date)))
      projectId.value = booking.service.id
      therapistId.value = booking.therapist.id
      slotId.value = booking.slot.id
      if (backendEnabled) originalSlotId.value = booking.slot.id
      note.value = booking.note
      editingLoaded = true
    }
    if (backendEnabled && booking) return { services: [booking.service], therapists }
    if (backendEnabled && date.value < today) {
      date.value = today
      week.value = 0
      slotId.value = ''
    }
    if (backendEnabled && !services.some(item => item.id === projectId.value)) projectId.value = ''
    return { services, therapists }
  })
  if (!error.value && data.value.services.length) await refreshSlots()
}

function changeWeek(offset: number) {
  if (!backendEnabled) { week.value = week.value === 0 ? 1 : 0; return }
  week.value = Math.max(0, week.value + offset)
  if (!visibleDays.value.some(day => day.id === date.value)) {
    const day = visibleDays.value.find(item => item.available)
    if (day) changeDate(day.id)
  }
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

async function submit(retry: BookingDraft | null = null) {
  if (submitting.value || (!retry && (!ready.value || pendingSubmission.value))) return
  if (!getProfile()) {
    uni.navigateTo({ url: '/pages/login/index' })
    return
  }
  submitting.value = true
  submissionError.value = ''
  if (backendEnabled && !retry) {
    const selection = JSON.stringify([projectId.value, date.value, slotId.value, note.value.trim()])
    if (submittedSelection && submittedSelection !== selection) requestId = newRequestId()
    submittedSelection = selection
  }
  try {
    const booking = await submitBooking(retry ?? {
      requestId, bookingId, serviceId: projectId.value, date: date.value, slotId: slotId.value,
      therapistId: therapistId.value, note: note.value,
    })
    finishBooking(booking)
    if (props.tabEntry) {
      date.value = backendEnabled ? storeToday.value : dates[0].id
      week.value = 0
      projectId.value = ''
      therapistId.value = ''
      slotId.value = ''
      note.value = ''
      noteExpanded.value = false
      requestId = newRequestId()
      submittedSelection = ''
    }
    emit('completed')
  } catch (cause) {
    submissionError.value = cause instanceof Error ? cause.message : '未能保存预约，请重试。'
    uni.showToast({ title: submissionError.value, icon: 'none' })
    if (cause instanceof BookingError && cause.code === 'conflict') {
      requestId = newRequestId()
      await refreshSlots()
    } else if (cause instanceof BookingError && cause.code === 'signed-out') {
      uni.navigateTo({ url: '/pages/login/index' })
    }
  } finally {
    if (backendEnabled) pendingSubmission.value = pendingLiveBooking()
    submitting.value = false
  }
}

function advisors() { uni.navigateTo({ url: '/pages/advisors/index' }) }

void refresh()
defineExpose({ refresh })
watch(() => props.activation, () => {
  if (backendEnabled) pendingSubmission.value = pendingLiveBooking()
  if (backendEnabled && !loading.value && !submitting.value) { void refresh(); return }
  if (!loading.value && data.value.services.length && !submitting.value) void refreshSlots()
})
</script>

<template>
  <view class="ui-page ui-page--action ui-stack booking-form">
    <image class="booking-form__background" src="/static/v3/booking-silk.webp" mode="aspectFill" aria-hidden="true" />
    <PageTop :back="!tabEntry" />
    <view class="booking-form__contents">
      <PageIntro :title="bookingId ? '调整到店预约' : '预约到店'" subtitle="BEAUTY APPOINTMENT" />
      <view v-if="pendingSubmission" class="ui-stack">
        <StatusPanel title="上次提交结果待确认" description="重试会使用上次的预约信息。若已经提交成功，就会显示原预约。" />
        <UiButton variant="secondary" :loading="submitting" @press="submit(pendingSubmission)">重试上次提交</UiButton>
      </view>
    </view>
    <LoadState :loading="loading" :error="error" :empty="!data.services.length" empty-title="暂无可预约项目" @retry="refresh">
      <view class="ui-stack booking-form__contents">
        <view class="booking-panel booking-calendar">
          <view class="ui-row section-head">
            <text class="ui-section-title">选择日期</text>
            <view v-if="backendEnabled" class="ui-row">
              <button class="ui-link week-link" :disabled="submitting || !week" @tap="changeWeek(-1)">‹ 上一周</button>
              <button class="ui-link week-link" :disabled="submitting" @tap="changeWeek(1)">下一周 ›</button>
            </view>
            <button v-else class="ui-link week-link" :disabled="submitting" @tap="changeWeek(1)">{{ week === 0 ? '下一周 ›' : '‹ 上一周' }}</button>
          </view>
          <view class="date-strip">
            <button v-for="day in visibleDays" :key="day.id" class="ui-choice date-choice" :disabled="submitting || !day.available"
              :class="{ 'ui-choice--selected': day.id === date }"
              :aria-label="day.weekday + '，' + day.label + (day.lunar ? '，农历十月' + day.lunar : '') + (day.id === date ? '，已选' : '')"
              @tap="changeDate(day.id)">
              <text>{{ day.weekday }}</text><text class="choice-caption">{{ day.label }}</text><text v-if="day.lunar" class="choice-caption lunar">{{ day.lunar }}</text>
            </button>
          </view>
        </view>
        <view class="booking-panel">
          <view class="ui-row section-head">
            <text class="ui-section-title">{{ backendEnabled ? '选择到店时段' : '选择时段' }}</text>
            <button v-if="backendEnabled" class="ui-link" :disabled="submitting || slotsLoading" @tap="refreshSlots">刷新时段</button>
          </view>
          <LoadState :loading="slotsLoading" :error="slotsError" :empty="!slots.length" empty-title="当天暂无可约时段" @retry="refreshSlots">
            <view class="slot-grid">
              <button v-for="slot in slots" :key="slot.id" class="ui-choice slot-choice" :disabled="submitting || !usable(slot)"
                :class="{ 'ui-choice--selected': slot.id === slotId }" :aria-pressed="slot.id === slotId" @tap="chooseSlot(slot.id)">
                <text class="slot-choice__time">{{ slot.label }}</text>
                <text class="slot-choice__availability" :class="{ 'slot-choice__availability--unavailable': !usable(slot) }">{{ slotCaption(slot) }}</text>
              </button>
            </view>
          </LoadState>
          <text v-if="selectedSlot?.inProgress" class="ui-caption">预约成功后请在 15 分钟内到店。</text>
        </view>
        <view class="booking-panel">
          <view class="ui-row section-head"><text class="ui-section-title">{{ backendEnabled && bookingId ? '原预约项目' : '选择项目' }}</text><text v-if="project && (!backendEnabled || !bookingId)" class="ui-caption">可更换</text></view>
          <view class="project-list">
            <button v-for="item in data.services" :key="item.id" class="ui-choice project-choice" :disabled="submitting"
              :class="{ 'ui-choice--selected': item.id === projectId }" :aria-pressed="item.id === projectId" @tap="changeProject(item.id)">
              <text class="project-choice__mark" aria-hidden="true">{{ item.id === projectId ? '●' : '○' }}</text>
              <image :src="item.cover" class="project-choice__image" mode="aspectFill" />
              <text class="project-choice__text">{{ item.name }}</text>
              <text class="ui-money project-choice__price">{{ formatPrice(item.priceCents) }} 元</text>
            </button>
          </view>
        </view>
        <view v-if="backendEnabled" class="booking-panel">
          <view class="ui-row section-head"><text class="ui-section-title">技师</text></view>
          <text class="ui-caption">门店安排</text>
        </view>
        <view v-else class="booking-panel">
          <view class="ui-row section-head">
            <text class="ui-section-title">选择技师</text>
            <button class="ui-link" :disabled="submitting" @tap="advisors">美容顾问 ›</button>
          </view>
          <scroll-view v-if="matchingTherapists.length" scroll-x class="therapist-scroll">
          <view class="therapist-grid">
            <button class="ui-choice therapist-choice" :class="{ 'ui-choice--selected': !therapistId }"
              :disabled="submitting" :aria-pressed="!therapistId" @tap="changeTherapist('')">
              <view class="therapist-avatar"><text class="therapist-symbol" aria-hidden="true">✧</text><text v-if="!therapistId" class="therapist-check" aria-hidden="true">✓</text></view><text>门店安排</text><text class="therapist-status">随机安排</text>
            </button>
            <button v-for="item in matchingTherapists" :key="item.id" class="ui-choice therapist-choice"
              :class="{ 'ui-choice--selected': item.id === therapistId }" :disabled="submitting" :aria-pressed="item.id === therapistId" @tap="changeTherapist(item.id)">
              <view class="therapist-avatar"><image :src="item.portrait" class="therapist-choice__portrait" mode="aspectFill" /><text v-if="item.id === therapistId" class="therapist-check" aria-hidden="true">✓</text></view>
              <text>{{ item.name }}</text>
              <text class="therapist-status">可指定</text>
            </button>
          </view>
          </scroll-view>
          <text v-else class="ui-caption">暂无匹配的技师，可以更换项目或时间。</text>
        </view>
        <view class="booking-panel note-panel">
          <button class="ui-link note-toggle" :disabled="submitting" :aria-expanded="noteExpanded" @tap="noteExpanded = !noteExpanded">
            <text class="note-toggle__label">备注</text>
            <text class="note-toggle__summary" :class="{ 'note-toggle__summary--filled': note }">{{ note || '请填写备注信息（选填）' }}</text>
            <text class="note-toggle__arrow" aria-hidden="true">{{ noteExpanded ? '⌃' : '›' }}</text>
          </button>
          <view v-if="noteExpanded" class="note-editor">
            <textarea v-model="note" class="note" :maxlength="200" placeholder="填写希望门店提前了解的事项（选填）"
              :disabled="submitting" :cursor-spacing="16" @focus="noteFocused = true" @blur="noteFocused = false" />
            <text class="note-count">{{ note.length }}/200</text>
          </view>
        </view>
        <StatusPanel v-if="submissionError && !pendingSubmission" title="预约未完成" :description="submissionError" tone="error" />
      </view>
    </LoadState>
    <ActionBar v-if="!loading && !error && data.services.length && !noteFocused" :above-tab="tabEntry">
      <view class="ui-row">
        <view><text class="ui-caption">合计</text><text class="ui-money total">{{ project ? formatPrice(project.priceCents) + ' 元' : '—' }}</text></view>
        <view class="schedule-submit">
          <UiButton variant="gold" :disabled="!ready || !!pendingSubmission" :loading="submitting" @press="submit()">
            {{ submitting ? '正在提交' : bookingId ? '确认改约' : '确认预约' }}
          </UiButton>
        </view>
      </view>
    </ActionBar>
  </view>
</template>

<style scoped>
.booking-form { position: relative; }
.booking-form__background { position: absolute; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; opacity: .7; }
.booking-form__contents { position: relative; }
.booking-panel { padding: var(--space-2) 0; }
.booking-panel + .booking-panel { border-top: 1px solid var(--color-border); padding-top: var(--space-4); }
.booking-calendar .section-head { margin-bottom: var(--space-1); }
.week-link { flex-shrink: 0; }
.date-strip { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 2px; }
.date-choice.ui-choice { padding: 7px 0; min-height: 68px; border: 0; border-radius: 18px; background: transparent; font-size: 12px; }
.date-choice.ui-choice[disabled] { color: #aaa09c; background: transparent; }
.date-choice.ui-choice--selected { color: var(--color-brand); background: #f3e4d5; }
.choice-caption { display: block; margin-top: var(--space-1); }
.lunar, .therapist-status { color: var(--color-muted); font-size: 11px; }
.slot-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--space-2); }
.slot-choice.ui-choice { display: flex; align-items: center; justify-content: space-between; width: 100%; min-height: 48px; padding: 8px 14px; border: 0; border-radius: 14px; background: rgba(255, 255, 255, .65); text-align: left; }
.slot-choice__time { font-variant-numeric: tabular-nums; font-weight: 600; }
.slot-choice__availability { flex-shrink: 0; padding: 3px 9px; border-radius: 999px; background: #f4e7db; color: #79502e; font-size: 11px; line-height: 1.5; }
.slot-choice__availability--unavailable { background: #e5dfdc; color: #756b67; }
.slot-choice.ui-choice--selected { color: var(--color-brand); background: #f1e0d0; box-shadow: inset 0 0 0 1px #c69c6d; }
.slot-choice.ui-choice[disabled] { color: #aaa09c; background: rgba(230, 225, 223, .55); }
.section-head { margin-bottom: var(--space-3); }
.section-head .ui-section-title { margin: 0; }
.project-choice.ui-choice { display: flex; align-items: center; gap: var(--space-2); width: 100%; min-height: 60px; padding: 8px 0; border: 0; border-radius: 0; background: transparent; text-align: left; }
.project-choice.ui-choice + .project-choice.ui-choice { border-top: 1px solid var(--color-border); }
.project-choice.ui-choice--selected { color: var(--color-text); background: transparent; }
.project-choice__image { width: 46px; height: 40px; flex-shrink: 0; border-radius: 6px; }
.project-choice__text { flex: 1; min-width: 0; }
.project-choice__mark { width: 20px; color: var(--color-brand); text-align: center; font-size: 16px; }
.project-choice__price { flex-shrink: 0; }
.therapist-scroll { width: 100%; white-space: nowrap; }
.therapist-grid { display: inline-flex; gap: var(--space-3); }
.therapist-choice.ui-choice { display: flex; flex: 0 0 76px; flex-direction: column; align-items: center; justify-content: center; gap: 4px; min-height: 100px; padding: 4px 0; border: 0; background: transparent; }
.therapist-choice.ui-choice--selected { color: var(--color-brand); background: transparent; font-weight: 650; }
.therapist-avatar { position: relative; width: 48px; height: 48px; }
.therapist-choice__portrait, .therapist-symbol { display: block; width: 48px; height: 48px; border-radius: 50%; }
.therapist-symbol { background: var(--color-selection); color: var(--color-brand); text-align: center; line-height: 48px; font-size: 22px; }
.therapist-check { position: absolute; right: -2px; bottom: -2px; width: 17px; height: 17px; border: 2px solid #fff8f5; border-radius: 50%; background: #a5754d; color: white; font-size: 11px; line-height: 17px; text-align: center; }
.note-toggle.ui-link { display: flex; width: 100%; min-height: 52px; padding: 0; color: var(--color-text); text-align: left; }
.note-toggle__label { flex-shrink: 0; font-size: var(--text-body); font-weight: 650; }
.note-toggle__summary { flex: 1; min-width: 0; padding: 0 var(--space-3); color: var(--color-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.note-toggle__summary--filled { color: var(--color-text); }
.note-toggle__arrow { color: var(--color-muted); font-size: 20px; }
.note-editor { padding: var(--space-2) var(--space-3); border-radius: 12px; background: rgba(255, 255, 255, .65); }
.note { width: 100%; box-sizing: border-box; height: 68px; padding: 0; background: transparent; color: var(--color-text); font-size: 14px; }
.note-count { display: block; color: var(--color-muted); font-size: 11px; text-align: right; }
.total { display: block; font-size: 17px; }
.schedule-submit { width: 52%; }
</style>
