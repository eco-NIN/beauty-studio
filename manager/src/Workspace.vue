<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { api, dayInStore, message, timeRange, type Booking, type Customer, type Membership,
  type Service, type ServiceInput, type Slot, type StoreAccount, type AccountRole } from './api'

const props = defineProps<{ membership: Membership; accountId: string }>()
type Panel = 'bookings' | 'slots' | 'services' | 'accounts' | 'customers'
const tabs: { id: Panel; label: string }[] = [
  { id: 'bookings', label: '预约与日历' }, { id: 'services', label: '项目管理' },
  { id: 'customers', label: '顾客档案' }, { id: 'accounts', label: '账号权限' },
]
const active = ref<Panel>('bookings')
const owner = computed(() => props.membership.role === 'owner')
const availableTabs = computed(() => tabs.filter(tab => !['accounts', 'customers'].includes(tab.id) || owner.value))
const schedulePage = computed(() => active.value === 'bookings' || active.value === 'slots')
const heading = computed(() => tabs.find(tab => tab.id === (schedulePage.value ? 'bookings' : active.value))?.label)
const base = computed(() => '/manage/stores/' + props.membership.store_id)
const date = ref('')
const storeName = ref('')
const error = ref('')
const success = ref('')
const loading = ref(false)
const saving = ref(false)
const uploading = ref(false)
const bookings = ref<Booking[]>([])
const services = ref<Service[]>([])
const accounts = ref<StoreAccount[]>([])
const accountQuery = ref('')
const accountRole = ref<AccountRole | ''>('')
const roleDrafts = ref<Record<string, AccountRole>>({})
const roleLabels: Record<AccountRole, string> = { owner: '店主', staff: '店员', customer: '顾客' }
const visibleAccounts = computed(() => {
  const query = accountQuery.value.trim().toLowerCase()
  return accounts.value.filter(item =>
    (!accountRole.value || item.role === accountRole.value)
    && (item.name.toLowerCase().includes(query) || item.id.toLowerCase().includes(query)),
  )
})
const customers = ref<Customer[]>([])
const customerQuery = ref('')
const customerHistory = ref<Booking[]>([])
const viewingCustomer = ref('')
const customerLoading = ref(false)
const grouping = ref<'time' | 'customer'>('time')
const visibleCustomers = computed(() => {
  const query = customerQuery.value.trim().toLowerCase()
  return customers.value.filter(item => item.name.toLowerCase().includes(query) || item.id.toLowerCase().includes(query))
})
const bookingGroups = computed(() => {
  const groups = new Map<string, { id: string; title: string; records: Booking[] }>()
  for (const item of bookings.value) {
    if (slotFilter.value && item.slot_id !== slotFilter.value) continue
    const key = grouping.value === 'time' ? item.slot_id : item.customer_id
    if (!groups.has(key)) groups.set(key, { id: key, records: [],
      title: grouping.value === 'time' ? timeRange(item.starts_at, item.ends_at) : item.customer_name })
    groups.get(key)?.records.push(item)
  }
  return [...groups.values()]
})
const bookingSummary = computed(() => [
  { label: '当天预约', count: bookings.value.length },
  { label: '待服务', count: bookings.value.filter(item => item.status === 'scheduled').length },
  { label: '已完成', count: bookings.value.filter(item => item.status === 'completed').length },
  { label: '已取消', count: bookings.value.filter(item => item.status === 'cancelled').length },
])
const slots = ref<Slot[]>([])
const capacityDrafts = ref<Record<string, number>>({})
const editingSlot = ref('')
const savedSlots = ref<string[]>([])
const slotFilter = ref('')
const change = ref<{ id: string; kind: 'move' | 'cancel'; date: string; slotId: string; reason: string } | null>(null)
const changeSlots = ref<Slot[]>([])
const historyId = ref('')
const historyText = ref('')
const eventLabels: Record<string, string> = {
  slot_created: '开放时段', slot_updated: '更新时段',
  booking_moved: '改期', booking_cancelled: '取消预约', booking_completed: '完成服务',
}
let loadVersion = 0

const editing = ref<string | null>(null)
function emptyDraft() {
  return { name: '', description: '', cover: '', price: 0, duration_minutes: 60, active: true,
    workflow: [] as { label: string; image: string }[], featured_enabled: false,
    featured_title: '', featured_description: '', featured_image: '' }
}
const draft = ref(emptyDraft())
const batch = ref({ starts_at: '10:00', ends_at: '12:00', capacity: 3, days: 1 })
const statusText = { scheduled: '待服务', completed: '已完成', cancelled: '已取消' }
const stepIcons = [
  { value: 'icon:consult', label: '◇ 咨询' }, { value: 'icon:cleanse', label: '◌ 清洁' },
  { value: 'icon:hydrate', label: '♧ 补水' }, { value: 'icon:care', label: '✿ 护理' },
  { value: 'icon:finish', label: '✓ 收尾' },
]

function edit(service?: Service) {
  editing.value = service?.id ?? 'new'
  draft.value = service ? { name: service.name, description: service.description, cover: service.cover,
    price: service.price_cents / 100, duration_minutes: service.duration_minutes, active: service.active,
    workflow: service.steps.map((label, index) => ({ label, image: service.step_images[index] || '' })),
    featured_enabled: service.featured_enabled, featured_title: service.featured_title,
    featured_description: service.featured_description, featured_image: service.featured_image }
    : emptyDraft()
}

async function uploadImage(event: Event, assign: (path: string) => void) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || uploading.value) return
  error.value = ''
  if (file.size > 5 * 1024 * 1024) { error.value = '图片不能超过 5 MB。'; return }
  uploading.value = true
  try {
    const result = await api<{ url: string }>(base.value + '/images', 'POST', file)
    assign(result.url)
  } catch (cause) { error.value = message(cause) }
  finally { uploading.value = false }
}

function moveStep(index: number, offset: number) {
  const other = index + offset
  const steps = draft.value.workflow
  if (other < 0 || other >= steps.length) return
  const moved = steps[index]
  steps[index] = steps[other]
  steps[other] = moved
}

async function viewCustomer(id: string) {
  viewingCustomer.value = viewingCustomer.value === id ? '' : id
  customerHistory.value = []
  error.value = ''
  customerLoading.value = !!viewingCustomer.value
  if (!viewingCustomer.value) return
  try {
    const result = await api<Booking[]>(base.value + '/customers/' + id + '/bookings')
    if (viewingCustomer.value === id) customerHistory.value = result
  } catch (cause) {
    if (viewingCustomer.value === id) error.value = message(cause)
  } finally {
    if (viewingCustomer.value === id) customerLoading.value = false
  }
}

async function load() {
  const version = ++loadVersion
  const panel = active.value
  const requiresDate = panel === 'bookings' || panel === 'slots'
  if (panel === 'bookings') bookings.value = []
  if (panel === 'slots') slots.value = []
  if (requiresDate && !date.value) {
    loading.value = false
    error.value = ''
    return
  }
  loading.value = true
  error.value = ''
  const range = '?first=' + date.value + '&last=' + date.value
  try {
    if (panel === 'bookings') {
      const result = await api<Booking[]>(base.value + '/bookings' + range)
      if (version === loadVersion) bookings.value = result
    } else if (panel === 'slots') {
      const result = await api<Slot[]>(base.value + '/slots' + range)
      if (version === loadVersion) {
        slots.value = result
        capacityDrafts.value = Object.fromEntries(result.map(slot => [slot.id, slot.capacity]))
      }
    } else if (panel === 'services') {
      const result = await api<Service[]>(base.value + '/services')
      if (version === loadVersion) services.value = result
    } else if (panel === 'customers') {
      const result = await api<Customer[]>(base.value + '/customers')
      if (version === loadVersion) customers.value = result
    } else {
      const result = await api<StoreAccount[]>(base.value + '/accounts')
      if (version === loadVersion) {
        const previousRoles = new Map(accounts.value.map(item => [item.id, item.role]))
        roleDrafts.value = Object.fromEntries(result.map(item => [
          item.id, previousRoles.get(item.id) === item.role ? (roleDrafts.value[item.id] ?? item.role) : item.role,
        ]))
        accounts.value = result
      }
    }
  } catch (cause) {
    if (version === loadVersion) error.value = message(cause)
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

async function boot() {
  loading.value = true
  error.value = ''
  try {
    const store = await api<{ name: string; timezone: string }>('/stores/' + props.membership.slug)
    storeName.value = store.name
    date.value = dayInStore(store.timezone)
  } catch (cause) { error.value = message(cause); loading.value = false }
}

async function save(action: () => Promise<unknown>, confirmation: string) {
  if (saving.value) return
  saving.value = true
  error.value = ''
  success.value = ''
  try {
    await action()
    await load()
    success.value = confirmation
    return true
  } catch (cause) { error.value = message(cause); return false }
  finally { saving.value = false }
}

function saveService() {
  if (uploading.value) return
  const { price, workflow, ...fields } = draft.value
  const steps = workflow.map(step => step.label.trim())
  if (steps.some(step => !step)) { error.value = '请填写每个步骤的内容，或删除空白步骤。'; return }
  const body: ServiceInput = { ...fields, steps, step_images: workflow.map(step => step.image), price_cents: Math.round(price * 100) }
  const id = editing.value
  void save(async () => {
    await api(base.value + '/services' + (id === 'new' ? '' : '/' + id), id === 'new' ? 'POST' : 'PUT', body)
    editing.value = null
  }, '项目已保存。')
}

async function createSlots() {
  const first = new Date(date.value + 'T00:00:00Z')
  const dates = Array.from({ length: batch.value.days }, (_, offset) =>
    new Date(first.getTime() + offset * 86_400_000).toISOString().slice(0, 10))
  const { starts_at, ends_at, capacity } = batch.value
  if (await save(async () => {
    const result = await api<{ ids: string[] }>(base.value + '/slots', 'POST', { dates, starts_at, ends_at, capacity })
    savedSlots.value = result.ids
  }, '时段已开放。')) {
    await nextTick()
    document.querySelector('.slot-record--saved')?.scrollIntoView({ block: 'nearest' })
  }
}

function editSlot(item: Slot) {
  editingSlot.value = item.id
  capacityDrafts.value[item.id] = item.capacity
  savedSlots.value = []
}

function updateSlot(item: Slot, capacity: number, is_open: boolean) {
  if (!is_open && item.is_open && item.booked &&
    !window.confirm(`将停止接收新预约，现有 ${item.booked} 位顾客的预约保留。确认关闭？`)) return
  void save(async () => {
    await api(base.value + '/slots/' + item.id, 'PUT', { capacity, is_open })
    editingSlot.value = ''
    savedSlots.value = [item.id]
  }, '时段已更新。')
}

function startChange(id: string, kind: 'move' | 'cancel') {
  change.value = { id, kind, date: '', slotId: '', reason: '' }
  changeSlots.value = []
}
async function loadChangeSlots() {
  const draft = change.value
  if (!draft) return
  const day = draft.date
  draft.slotId = ''
  changeSlots.value = []
  if (!day) return
  try {
    const result = await api<Slot[]>(base.value + '/slots?first=' + day + '&last=' + day)
    const current = bookings.value.find(item => item.id === draft.id)
    if (change.value === draft && draft.date === day) {
      changeSlots.value = result.filter(slot => slot.is_open && !slot.ended && slot.id !== current?.slot_id)
    }
  } catch (cause) { error.value = message(cause) }
}
function saveChange() {
  const draft = change.value
  if (!draft || !draft.reason.trim() || (draft.kind === 'move' && !draft.slotId)) return
  void save(async () => {
    await api(base.value + '/bookings/' + draft.id + '/change', 'POST', {
      reason: draft.reason, slot_id: draft.kind === 'move' ? draft.slotId : null,
    })
    change.value = null
  }, draft.kind === 'move' ? '预约已改期。' : '预约已取消。')
}
async function showHistory(id: string) {
  historyId.value = historyId.value === id ? '' : id
  if (!historyId.value) return
  historyText.value = '正在读取历史…'
  try {
    const events = await api<{ action: string; actor: string; created_at: string; reason: string; details: Record<string, unknown> }[]>(
      base.value + '/schedule-history/' + id,
    )
    if (historyId.value !== id) return
    historyText.value = events.map(event => {
      const date = new Date(event.created_at).toLocaleString('zh-CN')
      const before = event.details.before
      const after = event.details.after
      function summary(value: unknown) {
        if (!value || typeof value !== 'object') return ''
        const state = value as { capacity?: number; is_open?: boolean; starts_at?: string; ends_at?: string }
        if (state.starts_at && state.ends_at) return state.starts_at.slice(0, 10) + ' ' + timeRange(state.starts_at, state.ends_at)
        if (state.capacity !== undefined) return (state.is_open === false ? '已关闭' : '开放中') + ' / 上限 ' + state.capacity
        return ''
      }
      const updates = [summary(before), summary(after)].filter(Boolean).join(' → ')
      return [date, event.actor, eventLabels[event.action], updates, event.reason].filter(Boolean).join(' · ')
    }).join('\n') || '暂无变更记录。'
  } catch (cause) {
    if (historyId.value === id) historyText.value = message(cause)
  }
}

function complete(item: Booking) {
  if (window.confirm('确认该顾客已完成服务？')) {
    void save(() => api(base.value + '/bookings/' + item.id + '/complete', 'POST'), '预约已标记为完成。')
  }
}

function saveAccountRole(item: StoreAccount) {
  const role = roleDrafts.value[item.id]
  if (!role || role === item.role || item.id === props.accountId) return
  const confirmation = role === 'owner'
    ? `将「${item.name}」设为店主？该账号可管理门店账号权限。`
    : `确认将「${item.name}」的角色由${roleLabels[item.role]}改为${roleLabels[role]}？`
  if (window.confirm(confirmation)) {
    void save(() => api(base.value + '/accounts/' + item.id + '/role', 'PUT', { role }), '账号角色已更新。')
  }
}

watch([active, date], load)
watch(date, () => { editingSlot.value = ''; savedSlots.value = []; slotFilter.value = ''; change.value = null; historyId.value = '' })
void boot()
</script>

<template>
  <div class="workspace">
    <nav class="tabs" aria-label="管理功能">
      <button v-for="tab in availableTabs" :key="tab.id" type="button"
        :aria-current="active === tab.id || (tab.id === 'bookings' && schedulePage) ? 'page' : undefined" :disabled="saving || uploading"
        @click="active = tab.id; error = ''; success = ''; editing = null; viewingCustomer = ''; slotFilter = ''; change = null">{{ tab.label }}</button>
    </nav>
    <main class="workspace-content">
      <header class="workspace-heading">
        <h1>{{ heading }}</h1>
        <p v-if="storeName" class="store-name">{{ storeName }}</p>
      </header>
      <div v-if="storeName && schedulePage" class="schedule-tools">
        <label>到店日期<input v-model="date" type="date" required :disabled="saving" /></label>
        <div class="segments" role="group" aria-label="预约和时段">
          <button :aria-pressed="active === 'bookings'" :disabled="saving" @click="active = 'bookings'; slotFilter = ''; success = ''">查看预约</button>
          <button :aria-pressed="active === 'slots'" :disabled="saving" @click="active = 'slots'; success = ''">时段管理</button>
        </div>
      </div>
      <div v-if="error" class="notice error" role="alert">
        {{ error }} <button @click="storeName ? load() : boot()">重新加载</button>
      </div>
      <p v-if="success" class="notice success" role="status">{{ success }}</p>
      <p v-if="loading" class="notice loading" role="status">正在读取门店数据…</p>
      <p v-else-if="storeName && !date && (active === 'bookings' || active === 'slots')" class="empty">请选择到店日期。</p>
      <template v-else-if="storeName">
        <section v-if="active === 'bookings'" aria-label="预约记录">
          <dl v-if="!error" class="booking-summary">
            <div v-for="metric in bookingSummary" :key="metric.label">
              <dt>{{ metric.label }}</dt><dd>{{ metric.count }}</dd>
            </div>
          </dl>
          <div class="section-bar">
            <h2>预约记录</h2>
            <div class="segments" role="group" aria-label="排列预约">
              <button :aria-pressed="grouping === 'time'" @click="grouping = 'time'">按时段</button>
              <button :aria-pressed="grouping === 'customer'" @click="grouping = 'customer'">按顾客</button>
            </div>
          </div>
          <p v-if="slotFilter" class="toolbar">正在查看选中时段 <button class="muted-button" @click="slotFilter = ''">查看全部</button></p>
          <p v-if="!bookingGroups.length && !error" class="empty">{{ slotFilter ? '该时段没有预约。' : '当天还没有预约。' }}</p>
          <section v-for="group in bookingGroups" :key="group.id" class="record-group">
            <h2>{{ group.title }}</h2>
            <article v-for="item in group.records" :key="item.id" class="record">
              <div>
                <p v-if="grouping === 'customer'" class="record-time">{{ timeRange(item.starts_at, item.ends_at) }}</p>
                <h3>{{ item.service_name }}</h3>
                <p>{{ item.customer_name }} · 编号 {{ item.id.slice(0, 8) }}</p>
                <p v-if="item.arrive_by && item.status === 'scheduled'">最晚 {{ item.arrive_by.slice(11, 16) }} 到店</p>
                <p v-if="item.note" class="note">{{ item.note }}</p>
              </div>
              <div class="record-actions">
                <span class="status" :class="'status--' + item.status">{{ statusText[item.status] }}</span>
                <template v-if="item.status === 'scheduled'">
                  <button :disabled="saving" @click="complete(item)">标记完成</button>
                  <button :disabled="saving" @click="startChange(item.id, 'move')">改期</button>
                  <button class="danger-button" :disabled="saving" @click="startChange(item.id, 'cancel')">取消预约</button>
                </template>
                <button @click="showHistory(item.id)">变更记录</button>
              </div>
              <form v-if="change?.id === item.id" class="editor booking-change" @submit.prevent="saveChange">
                <h3>{{ change.kind === 'move' ? '确认改期' : '确认取消预约' }}</h3>
                <div v-if="change.kind === 'move'" class="fields">
                  <label>新到店日期<input v-model="change.date" type="date" required @change="loadChangeSlots" /></label>
                  <label>新到店时段<select v-model="change.slotId" required>
                    <option value="">{{ changeSlots.length ? '请选择时段' : '暂无可选时段' }}</option>
                    <option v-for="slot in changeSlots" :key="slot.id" :value="slot.id">{{ timeRange(slot.starts_at, slot.ends_at) }}</option>
                  </select></label>
                </div>
                <p v-if="error" class="error">{{ error }}</p>
                <label>变更原因<textarea v-model="change.reason" required maxlength="200" rows="2" /></label>
                <div class="toolbar">
                  <button class="primary" :disabled="saving">{{ change.kind === 'move' ? '确认改期' : '确认取消预约' }}</button>
                  <button type="button" @click="change = null">返回</button>
                </div>
              </form>
              <p v-if="historyId === item.id" class="record-history">{{ historyText }}</p>
            </article>
          </section>
        </section>

        <section v-else-if="active === 'slots'" aria-label="开放时段">
          <form v-if="owner" class="editor" @submit.prevent="createSlots">
            <h2>开放到店时段</h2>
            <div class="fields">
              <label>开始时间<input v-model="batch.starts_at" type="time" required /></label>
              <label>结束时间<input v-model="batch.ends_at" type="time" required /></label>
              <label>接待上限<input v-model.number="batch.capacity" type="number" min="1" max="1000" required /></label>
              <label>从所选日期起连续开放天数<input v-model.number="batch.days" type="number" min="1" max="31" required /></label>
            </div>
            <button class="primary" :disabled="saving || !date">开放时段</button>
          </form>
          <p v-if="!slots.length && !error" class="empty">当天暂无时段。</p>
          <article v-for="item in slots" :key="item.id" class="record slot-record" :class="{ 'slot-record--saved': savedSlots.includes(item.id) }">
            <div><h2>{{ timeRange(item.starts_at, item.ends_at) }}</h2>
              <p>{{ item.ended ? '已结束' : !item.is_open ? '已关闭' : item.upcoming ? '开放中' : '进行中' }} · 待服务 {{ item.booked }} / {{ item.capacity }} 位</p>
              <p v-if="savedSlots.includes(item.id)" class="saved-label" role="status">已保存</p>
            </div>
            <div class="record-actions">
              <template v-if="owner && !item.ended && editingSlot !== item.id">
                <button :disabled="saving" @click="editSlot(item)">编辑上限</button>
                <button :disabled="saving" @click="updateSlot(item, item.capacity, !item.is_open)">{{ item.is_open ? '关闭' : '重新开放' }}</button>
              </template>
              <button :disabled="saving" @click="slotFilter = item.id; active = 'bookings'; success = ''">查看本时段预约</button>
              <button @click="showHistory(item.id)">变更记录</button>
            </div>
            <form v-if="owner && !item.ended && editingSlot === item.id" class="toolbar slot-actions" @submit.prevent="updateSlot(item, capacityDrafts[item.id], item.is_open)">
              <label>接待上限<input v-model.number="capacityDrafts[item.id]" type="number" :min="Math.max(1, item.booked)" max="1000" required /></label>
              <button class="primary" :disabled="saving || capacityDrafts[item.id] === item.capacity">{{ saving ? '保存中…' : '保存上限' }}</button>
              <button type="button" :disabled="saving" @click="editingSlot = ''">取消编辑</button>
              <p v-if="error" class="error">{{ error }}</p>
            </form>
            <p v-if="historyId === item.id" class="record-history">{{ historyText }}</p>
          </article>
        </section>

        <section v-else-if="active === 'services'" aria-label="护理项目">
          <div v-if="editing === null" class="section-bar">
            <h2>护理项目 <span class="list-count">{{ services.length }} 项</span></h2>
            <button v-if="owner" class="primary" @click="edit()">新增项目</button>
          </div>
          <form v-if="editing !== null" class="editor project-editor" @submit.prevent="saveService">
            <h2>{{ editing === 'new' ? '新增项目' : '编辑项目' }}</h2>
            <div class="fields">
              <label class="project-name">项目名称<input v-model.trim="draft.name" required maxlength="100" /></label>
              <label>价格（元）<input v-model.number="draft.price" type="number" min="0" max="21474836.47" step="0.01" required /></label>
              <label>时长（分钟）<input v-model.number="draft.duration_minutes" type="number" min="1" max="1440" required /></label>
              <label class="wide">项目封面（选填）<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="uploading || saving"
                @change="uploadImage($event, path => draft.cover = path)" /></label>
              <label class="wide">封面地址（也可填网址）<input v-model.trim="draft.cover" maxlength="500" /></label>
              <img v-if="draft.cover" :src="draft.cover" class="service-preview" alt="项目封面预览" />
              <label class="wide">项目介绍<textarea v-model="draft.description" maxlength="2000" rows="3" /></label>
              <label class="checkbox"><input v-model="draft.active" type="checkbox" /> 上架展示</label>
            </div>
            <fieldset class="editor-section">
              <legend>服务流程</legend>
              <div v-for="(step, index) in draft.workflow" :key="index" class="workflow-step">
                <span class="step-index">第 {{ index + 1 }} 步</span>
                <label>步骤内容<input v-model.trim="step.label" required maxlength="100" /></label>
                <label>流程图标<select :value="step.image.startsWith('icon:') ? step.image : ''"
                  @change="step.image = ($event.target as HTMLSelectElement).value">
                  <option value="">{{ step.image && !step.image.startsWith('icon:') ? '已上传图片' : '不使用图标' }}</option>
                  <option v-for="icon in stepIcons" :key="icon.value" :value="icon.value">{{ icon.label }}</option>
                </select></label>
                <label>流程图片<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="saving || uploading"
                  @change="uploadImage($event, path => step.image = path)" /></label>
                <img v-if="step.image && !step.image.startsWith('icon:')" :src="step.image" class="service-preview" alt="流程图片预览" />
                <div class="toolbar">
                  <button v-if="step.image" type="button" :disabled="uploading" @click="step.image = ''">清除图片或图标</button>
                  <button type="button" :disabled="index === 0 || uploading" @click="moveStep(index, -1)">上移</button>
                  <button type="button" :disabled="index === draft.workflow.length - 1 || uploading" @click="moveStep(index, 1)">下移</button>
                  <button type="button" :disabled="uploading" @click="draft.workflow.splice(index, 1)">删除步骤</button>
                </div>
              </div>
              <button type="button" :disabled="draft.workflow.length >= 12 || uploading" @click="draft.workflow.push({ label: '', image: '' })">添加步骤</button>
            </fieldset>
            <fieldset class="editor-section">
              <legend>首页展示</legend>
              <label class="checkbox"><input v-model="draft.featured_enabled" type="checkbox" /> 设为首页主推</label>
              <template v-if="draft.featured_enabled">
                <label>首页主推标题（选填）<input v-model.trim="draft.featured_title" maxlength="60" /></label>
                <label>首页主推说明<textarea v-model="draft.featured_description" maxlength="200" rows="2" /></label>
                <label>首页活动图（选填）<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="uploading || saving"
                  @change="uploadImage($event, path => draft.featured_image = path)" /></label>
                <img v-if="draft.featured_image" :src="draft.featured_image" class="service-preview" alt="首页活动图预览" />
              </template>
            </fieldset>
            <div class="toolbar">
              <button class="primary" :disabled="saving || uploading">{{ uploading ? '正在上传图片…' : '保存项目' }}</button>
              <button type="button" :disabled="saving || uploading" @click="editing = null">取消</button>
            </div>
          </form>
          <p v-if="!services.length && !error" class="empty">还没有护理项目。</p>
          <article v-for="item in services" :key="item.id" class="record">
            <div class="service-identity">
              <img v-if="item.cover" :src="item.cover" alt="" loading="lazy" class="service-thumbnail" />
              <div><h2>{{ item.name }}</h2><p>¥{{ (item.price_cents / 100).toFixed(2) }} · {{ item.duration_minutes }} 分钟</p></div>
            </div>
            <div class="record-actions">
              <span class="status" :class="item.active ? 'status--completed' : 'status--cancelled'">{{ item.active ? '已上架' : '未上架' }}</span>
              <span v-if="item.active && item.featured_enabled" class="status">首页主推</span>
              <button v-if="owner" :disabled="saving || uploading" @click="edit(item)">编辑</button>
            </div>
          </article>
        </section>

        <section v-else-if="active === 'customers'" aria-label="顾客档案">
          <div class="section-bar customer-bar">
            <label class="customer-search">搜索顾客<input v-model="customerQuery" type="search" placeholder="输入姓名或账号 ID" /></label>
            <span class="list-count">{{ visibleCustomers.length }} 位顾客</span>
          </div>
          <p v-if="!visibleCustomers.length && !error" class="empty">暂无匹配顾客。</p>
          <div v-for="item in visibleCustomers" :key="item.id" class="customer-entry">
            <article class="record">
              <div><h2>{{ item.name }}</h2><p class="note account-id">账号 ID：{{ item.id }}</p>
                <p>首次登记 {{ item.joined_at.slice(0, 10) }} · {{ item.booking_count }} 条预约</p>
                <p v-if="item.latest_booking">最近预约日期 {{ item.latest_booking.slice(0, 10) }}</p>
              </div>
              <button :aria-expanded="viewingCustomer === item.id" @click="viewCustomer(item.id)">
                {{ viewingCustomer === item.id ? '收起预约' : '查看预约' }}
              </button>
            </article>
            <div v-if="viewingCustomer === item.id" class="customer-history">
              <p v-if="customerLoading">正在读取预约…</p>
              <p v-else-if="!customerHistory.length">暂无预约记录。</p>
              <ul v-else><li v-for="record in customerHistory" :key="record.id">
                {{ record.starts_at.slice(0, 10) }} · {{ timeRange(record.starts_at, record.ends_at) }} · {{ record.service_name }} · {{ statusText[record.status] }}
              </li></ul>
            </div>
          </div>
        </section>

        <section v-else aria-label="门店账号">
          <div class="section-bar account-filters">
            <label class="customer-search">搜索账号<input v-model="accountQuery" type="search" placeholder="输入姓名或账号 ID" /></label>
            <label>按角色筛选
              <select v-model="accountRole">
                <option value="">全部角色</option>
                <option v-for="(label, role) in roleLabels" :key="role" :value="role">{{ label }}</option>
              </select>
            </label>
            <span class="list-count">{{ visibleAccounts.length }} 个账号</span>
          </div>
          <p v-if="!visibleAccounts.length && !error" class="empty">暂无匹配账号。</p>
          <article v-for="item in visibleAccounts" :key="item.id" class="record">
            <div class="account-identity">
              <h2>{{ item.name }}</h2>
              <span class="status" :class="'role--' + item.role">{{ roleLabels[item.role] }}</span>
              <span v-if="item.id === accountId" class="list-count">当前账号</span>
              <p class="note account-id">账号 ID：{{ item.id }}</p>
            </div>
            <form v-if="item.id !== accountId" class="record-actions" @submit.prevent="saveAccountRole(item)">
              <select v-model="roleDrafts[item.id]" :aria-label="'为' + item.name + '选择角色'" :disabled="saving">
                <option v-for="(label, role) in roleLabels" :key="role" :value="role">{{ label }}</option>
              </select>
              <button :disabled="saving || roleDrafts[item.id] === item.role">保存角色</button>
            </form>
          </article>
        </section>
      </template>
    </main>
  </div>
</template>
