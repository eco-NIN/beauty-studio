<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api, dayInStore, message, timeRange, type Booking, type Membership,
  type Service, type ServiceInput, type Slot, type Staff } from './api'

const props = defineProps<{ membership: Membership }>()
type Panel = 'bookings' | 'slots' | 'services' | 'staff'
const tabs: { id: Panel; label: string }[] = [
  { id: 'bookings', label: '预约列表' }, { id: 'slots', label: '门店日历' },
  { id: 'services', label: '项目管理' }, { id: 'staff', label: '店员权限' },
]
const active = ref<Panel>('bookings')
const owner = computed(() => props.membership.role === 'owner')
const availableTabs = computed(() => tabs.filter(tab => tab.id !== 'staff' || owner.value))
const heading = computed(() => tabs.find(tab => tab.id === active.value)?.label)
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
const staff = ref<Staff[]>([])
const slots = ref<Slot[]>([])
const capacityDrafts = ref<Record<string, number>>({})
let loadVersion = 0

const editing = ref<string | null>(null)
function emptyDraft() {
  return { name: '', description: '', cover: '', price: 0, duration_minutes: 60, active: true,
    stepsText: '', featured_title: '', featured_description: '', featured_image: '' }
}
const draft = ref(emptyDraft())
const batch = ref({ starts_at: '10:00', ends_at: '12:00', capacity: 3, days: 1 })
const staffId = ref('')
const statusText = { scheduled: '待服务', completed: '已完成', cancelled: '已取消' }

function edit(service?: Service) {
  editing.value = service?.id ?? 'new'
  draft.value = service ? { name: service.name, description: service.description, cover: service.cover,
    price: service.price_cents / 100, duration_minutes: service.duration_minutes, active: service.active,
    stepsText: service.steps.join('\n'), featured_title: service.featured_title,
    featured_description: service.featured_description, featured_image: service.featured_image }
    : emptyDraft()
}

async function uploadImage(event: Event, field: 'cover' | 'featured_image') {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || uploading.value) return
  error.value = ''
  if (file.size > 5 * 1024 * 1024) { error.value = '图片不能超过 5 MB。'; return }
  uploading.value = true
  try {
    const result = await api<{ url: string }>(base.value + '/images', 'POST', file)
    draft.value[field] = result.url
  } catch (cause) { error.value = message(cause) }
  finally { uploading.value = false }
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
    } else {
      const result = await api<Staff[]>(base.value + '/staff')
      if (version === loadVersion) staff.value = result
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
  } catch (cause) { error.value = message(cause) }
  finally { saving.value = false }
}

function saveService() {
  if (uploading.value) return
  const { price, stepsText, ...fields } = draft.value
  const steps = stepsText.split('\n').map(line => line.trim()).filter(Boolean)
  if (steps.length > 12 || steps.some(step => step.length > 100)) {
    error.value = '最多填写 12 个步骤，每步不超过 100 字。'
    return
  }
  const body: ServiceInput = { ...fields, steps, price_cents: Math.round(price * 100) }
  const id = editing.value
  void save(async () => {
    await api(base.value + '/services' + (id === 'new' ? '' : '/' + id), id === 'new' ? 'POST' : 'PUT', body)
    editing.value = null
  }, '项目已保存。')
}

function createSlots() {
  const first = new Date(date.value + 'T00:00:00Z')
  const dates = Array.from({ length: batch.value.days }, (_, offset) =>
    new Date(first.getTime() + offset * 86_400_000).toISOString().slice(0, 10))
  const { starts_at, ends_at, capacity } = batch.value
  void save(() => api(base.value + '/slots', 'POST', { dates, starts_at, ends_at, capacity }), '时段已开放。')
}

function updateSlot(item: Slot, capacity: number, is_open: boolean) {
  if (!is_open && item.is_open && item.booked &&
    !window.confirm('此时段有已提交预约。关闭后会停止接收新预约，确认关闭？')) return
  void save(() => api(base.value + '/slots/' + item.id, 'PUT', { capacity, is_open }), '时段已更新。')
}

function complete(item: Booking) {
  if (window.confirm('确认该顾客已完成服务？')) {
    void save(() => api(base.value + '/bookings/' + item.id + '/complete', 'POST'), '预约已标记为完成。')
  }
}

function grant() {
  void save(async () => {
    await api(base.value + '/staff/' + encodeURIComponent(staffId.value.trim()), 'PUT')
    staffId.value = ''
  }, '店员权限已授予。')
}

function revoke(item: Staff) {
  if (window.confirm('撤销该账号在此门店的店员权限？')) {
    void save(() => api(base.value + '/staff/' + item.id, 'DELETE'), '店员权限已撤销。')
  }
}

watch([active, date], load)
void boot()
</script>

<template>
  <main class="shell">
    <header class="workspace-heading">
      <div><p v-if="storeName" class="store-name">{{ storeName }}</p><h1>{{ heading }}</h1></div>
      <label v-if="storeName && (active === 'slots' || active === 'bookings')">到店日期
        <input v-model="date" type="date" required :disabled="saving" />
      </label>
    </header>
    <nav class="tabs" aria-label="管理功能">
      <button v-for="tab in availableTabs" :key="tab.id" type="button"
        :aria-current="active === tab.id ? 'page' : undefined" :disabled="saving || uploading"
        @click="active = tab.id; error = ''; success = ''; editing = null">{{ tab.label }}</button>
    </nav>
    <div v-if="error" class="notice error" role="alert">
      {{ error }} <button @click="storeName ? load() : boot()">重新加载</button>
    </div>
    <p v-if="success" class="notice" role="status">{{ success }}</p>
    <p v-if="loading" class="notice" role="status">正在读取门店数据…</p>
    <p v-else-if="storeName && !date && (active === 'bookings' || active === 'slots')" class="empty">请选择到店日期。</p>
    <template v-else-if="storeName">
      <section v-if="active === 'bookings'" aria-label="预约记录">
        <p v-if="!bookings.length && !error" class="empty">当天还没有预约。</p>
        <article v-for="item in bookings" :key="item.id" class="record">
          <div>
            <p class="record-time">{{ timeRange(item.starts_at, item.ends_at) }}</p>
            <h2>{{ item.service_name }}</h2>
            <p>{{ item.customer_name }} · 编号 {{ item.id.slice(0, 8) }}</p>
            <p v-if="item.note" class="note">{{ item.note }}</p>
          </div>
          <div class="record-actions">
            <span class="status">{{ statusText[item.status] }}</span>
            <button v-if="item.status === 'scheduled'" :disabled="saving" @click="complete(item)">标记完成</button>
          </div>
        </article>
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
        <article v-for="item in slots" :key="item.id" class="record">
          <div><h2>{{ timeRange(item.starts_at, item.ends_at) }}</h2>
            <p>{{ item.upcoming ? (item.is_open ? '开放中' : '已关闭') : '已开始' }} · 已预约 {{ item.booked }} / {{ item.capacity }} 位</p>
          </div>
          <form v-if="owner && item.upcoming" class="toolbar" @submit.prevent="updateSlot(item, capacityDrafts[item.id], item.is_open)">
            <label>接待上限<input v-model.number="capacityDrafts[item.id]" type="number" :min="Math.max(1, item.booked)" max="1000" required /></label>
            <button :disabled="saving">保存上限</button>
            <button type="button" :disabled="saving" @click="updateSlot(item, item.capacity, !item.is_open)">{{ item.is_open ? '关闭' : '重新开放' }}</button>
          </form>
        </article>
      </section>

      <section v-else-if="active === 'services'" aria-label="护理项目">
        <button v-if="owner && editing === null" class="primary" @click="edit()">新增项目</button>
        <form v-if="editing !== null" class="editor" @submit.prevent="saveService">
          <h2>{{ editing === 'new' ? '新增项目' : '编辑项目' }}</h2>
          <div class="fields">
            <label>项目名称<input v-model.trim="draft.name" required maxlength="100" /></label>
            <label>价格（元）<input v-model.number="draft.price" type="number" min="0" max="21474836.47" step="0.01" required /></label>
            <label>时长（分钟）<input v-model.number="draft.duration_minutes" type="number" min="1" max="1440" required /></label>
            <label>项目封面（选填）<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="uploading || saving"
              @change="uploadImage($event, 'cover')" /></label>
            <label class="wide">封面地址（也可填网址）<input v-model.trim="draft.cover" maxlength="500" /></label>
            <img v-if="draft.cover" :src="draft.cover" class="service-preview" alt="项目封面预览" />
            <label class="wide">项目介绍<textarea v-model="draft.description" maxlength="2000" rows="3" /></label>
            <label class="wide">服务流程（每行一步）<textarea v-model="draft.stepsText" rows="4" /></label>
            <label class="wide">首页主推标题（填了即主推）<input v-model.trim="draft.featured_title" maxlength="60" /></label>
            <label class="wide">首页主推说明<textarea v-model="draft.featured_description" maxlength="200" rows="2" /></label>
            <label>首页活动图（选填）<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="uploading || saving"
              @change="uploadImage($event, 'featured_image')" /></label>
            <img v-if="draft.featured_image" :src="draft.featured_image" class="service-preview" alt="首页活动图预览" />
            <label class="checkbox"><input v-model="draft.active" type="checkbox" /> 上架展示</label>
          </div>
          <div class="toolbar">
            <button class="primary" :disabled="saving || uploading">{{ uploading ? '正在上传图片…' : '保存项目' }}</button>
            <button type="button" :disabled="saving || uploading" @click="editing = null">取消</button>
          </div>
        </form>
        <p v-if="!services.length && !error" class="empty">还没有护理项目。</p>
        <article v-for="item in services" :key="item.id" class="record">
          <div><h2>{{ item.name }}</h2><p>¥{{ (item.price_cents / 100).toFixed(2) }} · {{ item.duration_minutes }} 分钟</p></div>
          <div class="record-actions">
            <span class="status">{{ item.active ? '已上架' : '未上架' }}</span>
            <span v-if="item.active && item.featured_title" class="status">首页主推</span>
            <button v-if="owner" :disabled="saving" @click="edit(item)">编辑</button>
          </div>
        </article>
      </section>

      <section v-else aria-label="店员账号">
        <form class="editor" @submit.prevent="grant">
          <label>店员的素颜堂账号 ID<input v-model.trim="staffId" required
            pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}" /></label>
          <button class="primary" :disabled="saving">添加店员</button>
        </form>
        <p v-if="!staff.length && !error" class="empty">还没有添加店员。</p>
        <article v-for="item in staff" :key="item.id" class="record">
          <div><h2>{{ item.name }}</h2><p class="note">{{ item.id }}</p></div>
          <button :disabled="saving" @click="revoke(item)">撤销权限</button>
        </article>
      </section>
    </template>
  </main>
</template>
