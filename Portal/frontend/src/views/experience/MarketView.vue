<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useVisible } from '../../composables/useVisible.js'
import { useMarketStore } from '../../stores/market.js'
import * as marketApi from '../../api/market.js'
import { loadCurated } from '../../artilus/content.js'
import { artilusText } from '../../artilus/text.js'
import { MuseumScene } from '../../three/MuseumScene.js'
import ExperienceShell from '../../components/artilus/ExperienceShell.vue'
import SceneLoader from '../../components/artilus/SceneLoader.vue'

const { locale } = useI18n()
const route = useRoute()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const store = useMarketStore()

const stage = ref(null)
const stageVisible = useVisible(stage, { threshold: .05 })
const scene = shallowRef(null)
const status = ref('loading')
const errorMessage = ref('')
const catalog = ref(null)

const tab = ref(['rent', 'buy', 'mine'].includes(route.query.tab) ? route.query.tab : 'rent')
const authOpen = ref(false)
const authMode = ref('login')
const authForm = reactive({ email: '', name: '', password: '' })
const authError = ref('')
const busy = ref(false)
const notice = ref('')
const actionError = ref('')

const selectedSlotId = ref('')
const rentForm = reactive({ title: '', description: '', price: '', days: 7, imageData: '', imageName: '', width_cm: '', height_cm: '' })
const imageError = ref('')
const paying = ref(null)

const buyInstallation = ref(null)
const buyForm = reactive({ shipping_name: '', shipping_phone: '', shipping_address: '' })
const buyError = ref('')

const myInstallations = ref([])
const myOrders = ref([])
const shipDrafts = reactive({})

const selectedSlot = computed(() => store.slots.find(slot => slot.id === selectedSlotId.value) || null)
const availableSlots = computed(() => store.slots.filter(slot => slot.available).length)
const rentTotal = computed(() => (selectedSlot.value ? selectedSlot.value.rent_cents_per_day * Number(rentForm.days || 0) : 0))
const buyersListings = computed(() => store.gallery)
const myPendingOrders = computed(() => myOrders.value.filter(order => order.can_pay || order.can_ship || order.can_deliver || order.status === 'paid' || order.status === 'shipped' || order.status === 'delivered'))

function formatPrice(cents) {
  const value = Number(cents) || 0
  return `¥${(value / 100).toLocaleString(locale.value === 'zh' ? 'zh-CN' : 'en-US', { maximumFractionDigits: value % 100 ? 2 : 0 })}`
}
function formatDate(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString(locale.value === 'zh' ? 'zh-CN' : 'en-US')
}
function slotLabel(slot) {
  if (!slot) return ''
  return locale.value === 'zh' ? slot.label_zh : slot.label_en
}
function installStatusLabel(value) {
  return ({
    pending_payment: text.value.marketInstallStatusPending,
    active: text.value.marketInstallStatusActive,
    sold: text.value.marketInstallStatusSold,
    expired: text.value.marketInstallStatusExpired,
    withdrawn: text.value.marketInstallStatusWithdrawn,
  })[value] || value
}
function orderStatusLabel(value) {
  return ({
    pending_payment: text.value.marketOrderStatusPending,
    paid: text.value.marketOrderStatusPaid,
    shipped: text.value.marketOrderStatusShipped,
    delivered: text.value.marketOrderStatusDelivered,
    cancelled: text.value.marketOrderStatusCancelled,
  })[value] || value
}

function statusChanged(value, message = '') {
  status.value = value
  errorMessage.value = message
}
async function initScene() {
  if (scene.value) { scene.value.dispose(); scene.value = null }
  if (!catalog.value || !stage.value) return
  try {
    scene.value = new MuseumScene(stage.value, {
      model: catalog.value.scenes.gallery.model,
      artworks: [],
      bounds: catalog.value.bounds,
      benches: catalog.value.benches,
      slots: store.slots,
      installations: store.gallery,
      showSlots: true,
      onStatus: statusChanged,
      onSelectSlot: slot => selectSlot(slot.id),
      onSelectInstallation: installation => openBuy(installation),
    })
    scene.value.start()
  } catch (error) { statusChanged('error', error.message) }
}
function syncScene() {
  if (!scene.value || scene.value.disposed) return
  scene.value.setSlots(store.slots, { show: true })
  scene.value.setInstallations(store.gallery)
}

function flash(message) {
  notice.value = message
  actionError.value = ''
  window.setTimeout(() => { if (notice.value === message) notice.value = '' }, 6000)
}
function selectSlot(slotId) {
  const slot = store.slots.find(item => item.id === slotId)
  if (!slot) return
  selectedSlotId.value = slotId
  tab.value = 'rent'
  actionError.value = ''
  if (!slot.available) {
    actionError.value = text.value.marketSlotTaken
    return
  }
  scene.value?.focusSlot(slot)
}

function chooseImage(event) {
  const file = event.target.files?.[0]
  imageError.value = ''
  rentForm.imageData = ''
  rentForm.imageName = ''
  if (!file) return
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    imageError.value = locale.value === 'zh' ? '请选择 PNG / JPG / WebP 图片。' : 'Choose a PNG / JPG / WebP image.'
    event.target.value = ''
    return
  }
  if (file.size > 6 * 1024 * 1024) {
    imageError.value = locale.value === 'zh' ? '图片不能超过 6 MB。' : 'The image must be 6 MB or smaller.'
    event.target.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    rentForm.imageData = String(reader.result || '')
    rentForm.imageName = file.name
  }
  reader.onerror = () => { imageError.value = locale.value === 'zh' ? '无法读取所选图片。' : 'Could not read the selected image.' }
  reader.readAsDataURL(file)
}

function requireAuth() {
  if (store.isLoggedIn) return true
  authOpen.value = true
  actionError.value = text.value.marketLoginRequired
  return false
}

async function submitRent() {
  actionError.value = ''
  if (!requireAuth()) return
  if (!selectedSlot.value || !selectedSlot.value.available) {
    actionError.value = locale.value === 'zh' ? '请先选择一个可租展位。' : 'Select an available booth first.'
    return
  }
  if (!rentForm.title.trim() || !rentForm.imageData || !Number(rentForm.price)) {
    actionError.value = locale.value === 'zh' ? '请填写作品标题、售价并上传图片。' : 'Add a title, a price and an image.'
    return
  }
  busy.value = true
  try {
    const created = await marketApi.createInstallation({
      slot_id: selectedSlotId.value,
      title: rentForm.title.trim(),
      description: rentForm.description.trim(),
      price_cents: Math.round(Number(rentForm.price) * 100),
      days: Number(rentForm.days),
      image: rentForm.imageData,
      width_cm: rentForm.width_cm ? Number(rentForm.width_cm) : null,
      height_cm: rentForm.height_cm ? Number(rentForm.height_cm) : null,
    })
    paying.value = {
      kind: 'rent',
      id: created.rent_order.id,
      installationId: created.installation.id,
      amount: created.rent_order.amount_cents,
      title: created.installation.title,
      detail: `${slotLabel(created.installation.slot)} · ${created.rent_order.days} ${text.value.marketDaysUnit}`,
    }
  } catch (error) { actionError.value = error.message } finally { busy.value = false }
}

async function openBuy(installation) {
  if (!installation) return
  tab.value = 'buy'
  buyInstallation.value = installation
  buyError.value = ''
  actionError.value = ''
  scene.value?.focusSlot(installation.slot)
}
function closeBuy() {
  buyInstallation.value = null
  buyError.value = ''
}
async function submitBuy() {
  buyError.value = ''
  if (!requireAuth()) { buyError.value = text.value.marketLoginRequired; return }
  if (!buyInstallation.value) return
  if (!buyForm.shipping_name.trim() || buyForm.shipping_address.trim().length < 5) {
    buyError.value = locale.value === 'zh' ? '请填写收货人和完整收货地址。' : 'Enter the recipient and a full shipping address.'
    return
  }
  busy.value = true
  try {
    const created = await marketApi.createOrder({
      installation_id: buyInstallation.value.id,
      shipping_name: buyForm.shipping_name.trim(),
      shipping_phone: buyForm.shipping_phone.trim(),
      shipping_address: buyForm.shipping_address.trim(),
    })
    paying.value = {
      kind: 'order',
      id: created.order.id,
      amount: created.order.amount_cents,
      title: created.order.installation.title,
      detail: `${created.order.seller_name} → ${created.order.shipping_name}`,
    }
  } catch (error) { buyError.value = error.message } finally { busy.value = false }
}

async function confirmPay() {
  if (!paying.value) return
  busy.value = true
  actionError.value = ''
  try {
    if (paying.value.kind === 'rent') {
      await marketApi.payRent(paying.value.id)
      paying.value = null
      await store.refresh()
      syncScene()
      await loadMine()
      rentForm.title = ''
      rentForm.description = ''
      rentForm.price = ''
      rentForm.imageData = ''
      rentForm.imageName = ''
      selectedSlotId.value = ''
      tab.value = 'mine'
      flash(text.value.marketRentSuccess)
    } else {
      await marketApi.payOrder(paying.value.id)
      paying.value = null
      closeBuy()
      await store.refresh()
      syncScene()
      await loadMine()
      flash(text.value.marketPayOrderDone)
    }
  } catch (error) { actionError.value = error.message; paying.value = null } finally { busy.value = false }
}
async function cancelPayment() {
  const current = paying.value
  paying.value = null
  if (!current) return
  try {
    if (current.kind === 'rent' && current.installationId) {
      await marketApi.withdrawInstallation(current.installationId)
    } else if (current.kind === 'order') {
      await marketApi.cancelOrder(current.id)
    }
  } catch { /* 后端对超时未支付的展位/订单有 30 分钟 TTL 自动过期（market.py _expire_stale），此处取消失败可安全忽略 */ }
  await store.refresh()
  syncScene()
  await loadMine()
}

async function loadMine() {
  if (!store.isLoggedIn) { myInstallations.value = []; myOrders.value = []; return }
  try {
    const [installs, orders] = await Promise.all([marketApi.myInstallations(), marketApi.myOrders()])
    myInstallations.value = installs.installations || []
    myOrders.value = orders.orders || []
    for (const order of myOrders.value) {
      if (!shipDrafts[order.id]) shipDrafts[order.id] = { carrier: '', tracking_no: '' }
    }
  } catch (error) { actionError.value = error.message }
}

async function withdraw(installation) {
  busy.value = true
  actionError.value = ''
  try {
    await marketApi.withdrawInstallation(installation.id)
    await store.refresh()
    syncScene()
    await loadMine()
    flash(text.value.marketWithdrawn)
  } catch (error) { actionError.value = error.message } finally { busy.value = false }
}
function openPendingRent(installation) {
  if (!installation.rent_order) return
  paying.value = {
    kind: 'rent',
    id: installation.rent_order.id,
    installationId: installation.id,
    amount: installation.rent_order.amount_cents,
    title: installation.title,
    detail: `${slotLabel(installation.slot)} · ${installation.rent_order.days} ${text.value.marketDaysUnit}`,
  }
}
function openPendingPay(order) {
  paying.value = { kind: 'order', id: order.id, amount: order.amount_cents, title: order.installation?.title || text.value.marketOrderNo, detail: order.seller_name }
}
async function ship(order) {
  const draft = shipDrafts[order.id] || { carrier: '', tracking_no: '' }
  if (!draft.carrier.trim() || !draft.tracking_no.trim()) {
    actionError.value = locale.value === 'zh' ? '请填写物流公司和运单号。' : 'Enter a carrier and tracking number.'
    return
  }
  busy.value = true
  actionError.value = ''
  try {
    await marketApi.shipOrder(order.id, { carrier: draft.carrier.trim(), tracking_no: draft.tracking_no.trim() })
    await loadMine()
    flash(text.value.marketShipped)
  } catch (error) { actionError.value = error.message } finally { busy.value = false }
}
async function deliver(order) {
  busy.value = true
  actionError.value = ''
  try {
    await marketApi.deliverOrder(order.id)
    await loadMine()
    flash(text.value.marketDelivered)
  } catch (error) { actionError.value = error.message } finally { busy.value = false }
}
async function cancelOrder(order) {
  busy.value = true
  actionError.value = ''
  try {
    await marketApi.cancelOrder(order.id)
    await store.refresh()
    syncScene()
    await loadMine()
  } catch (error) { actionError.value = error.message } finally { busy.value = false }
}

async function submitAuth() {
  authError.value = ''
  busy.value = true
  try {
    if (authMode.value === 'register') {
      await store.register({ email: authForm.email, name: authForm.name, password: authForm.password })
    } else {
      await store.login({ email: authForm.email, password: authForm.password })
    }
    authForm.password = ''
    authOpen.value = false
    actionError.value = ''
    flash(`${text.value.marketLoggedInAs} ${store.user.name}`)
    await loadMine()
    if (buyInstallation.value) { /* keep modal open for purchase */ }
  } catch (error) { authError.value = error.message } finally { busy.value = false }
}
function logout() {
  store.logout()
  authOpen.value = false
  myInstallations.value = []
  myOrders.value = []
  closeBuy()
}

onMounted(async () => {
  try {
    catalog.value = await loadCurated()
    await store.bootstrap()
    if (store.isLoggedIn) await loadMine()
    await nextTick()
    if (stageVisible.value) await initScene()
    const buyId = route.query.buy
    if (buyId) {
      const found = store.gallery.find(item => item.id === buyId)
      if (found) openBuy(found)
    }
  } catch (error) { statusChanged('error', error.message) }
})
watch(stageVisible, value => {
  if (value) { initScene().then(() => scene.value?.start()); scene.value?.start() }
  else scene.value?.stop()
})
watch(() => [store.slots, store.gallery], syncScene, { deep: true })
onBeforeUnmount(() => { scene.value?.dispose(); scene.value = null })
</script>

<template>
  <ExperienceShell hide-mode-switch :step="text.marketStep" :title="text.marketTitle" :subtitle="text.marketSubtitle">
    <template #stage>
      <section class="market-layout">
        <div class="stage-column">
          <div class="scene-stage">
            <div ref="stage" class="scene-canvas"></div>
            <div class="corner-label"><span></span>ARTILUS MARKET<small>{{ availableSlots }} / {{ store.slots.length }} open booths · sandbox payment</small></div>
            <SceneLoader :status="status" :poster="catalog?.scenes.gallery.poster || '/artilus/assets/gallery-poster.png'" :error="errorMessage" @retry="initScene" />
            <div v-if="store.gallery.length || store.slots.length" class="scene-badges">
              <span>{{ store.gallery.length }} {{ locale === 'zh' ? '件入驻作品' : 'guest works' }}</span>
              <span>{{ availableSlots }} {{ locale === 'zh' ? '个可租展位' : 'booths open' }}</span>
            </div>
          </div>
          <div class="scene-toolbar">
            <div class="hint"><span class="drag-icon" aria-hidden="true">⌘</span>{{ locale === 'zh' ? '拖动环视 · WASD 走动 · 点击金色空框选展位 · 点击入驻作品查看购买' : 'Drag to look · WASD to walk · click a gold empty frame to rent · click a guest work to buy' }}</div>
            <div class="buttons">
              <button class="button-tonal" :disabled="status !== 'ready'" @click="scene?.returnToEntrance()">{{ text.returnView }}</button>
              <button class="button-tonal" :disabled="busy" @click="store.refresh(); syncScene()">{{ text.marketRefresh }}</button>
            </div>
          </div>
          <p v-if="store.loading" class="loading-note">{{ text.marketLoading }}</p>
          <p v-if="store.error" class="error" role="alert">{{ store.error }}</p>
          <p v-if="notice" class="notice" role="status">{{ notice }}</p>
          <p v-if="actionError" class="error" role="alert">{{ actionError }}</p>
        </div>

        <aside class="market-panel">
          <section class="account-bar">
            <div v-if="store.isLoggedIn" class="account-chip">
              <span class="live-dot"></span>
              <span><small>{{ text.marketLoggedInAs }}</small><strong>{{ store.user.name }}</strong></span>
              <button type="button" @click="logout">{{ text.marketLogout }}</button>
            </div>
            <div v-else class="account-guest">
              <span>{{ text.marketAccount }}</span>
              <button type="button" class="button-tonal" @click="authOpen = !authOpen; authMode = 'login'">{{ authOpen ? text.marketCancel : text.marketLogin }}</button>
            </div>
            <form v-if="authOpen && !store.isLoggedIn" class="auth-form" @submit.prevent="submitAuth">
              <div class="auth-tabs">
                <button type="button" :class="{ active: authMode === 'login' }" @click="authMode = 'login'">{{ text.marketLogin }}</button>
                <button type="button" :class="{ active: authMode === 'register' }" @click="authMode = 'register'">{{ text.marketRegister }}</button>
              </div>
              <label>{{ text.marketEmail }}<input v-model.trim="authForm.email" type="email" autocomplete="email" required /></label>
              <label v-if="authMode === 'register'">{{ text.marketName }}<input v-model.trim="authForm.name" maxlength="40" autocomplete="name" required /></label>
              <label>{{ text.marketPassword }}<input v-model="authForm.password" type="password" minlength="8" :autocomplete="authMode === 'register' ? 'new-password' : 'current-password'" required /></label>
              <p class="auth-hint">{{ text.marketAuthHint }}</p>
              <p v-if="authError" class="error" role="alert">{{ authError }}</p>
              <button class="button-primary" :disabled="busy" type="submit">{{ authMode === 'register' ? text.marketRegisterAction : text.marketLoginAction }}</button>
            </form>
          </section>

          <div class="panel-tabs" role="tablist">
            <button type="button" :class="{ active: tab === 'rent' }" @click="tab = 'rent'">{{ text.marketTabRent }}</button>
            <button type="button" :class="{ active: tab === 'buy' }" @click="tab = 'buy'">{{ text.marketTabBuy }} <i>{{ buyersListings.length }}</i></button>
            <button type="button" :class="{ active: tab === 'mine' }" @click="tab = 'mine'; loadMine()">{{ text.marketTabMine }}</button>
          </div>

          <section v-if="tab === 'rent'" class="panel-section">
            <div class="panel-eyebrow">{{ text.marketSlots }} <span>{{ availableSlots }} / {{ store.slots.length }} {{ text.marketAvailable }}</span></div>
            <div class="slot-grid">
              <button v-for="slot in store.slots" :key="slot.id" type="button" class="slot-card" :class="{ selected: selectedSlotId === slot.id, occupied: !slot.available }" :disabled="!slot.available" @click="selectSlot(slot.id)">
                <span class="slot-no">BOOTH {{ slot.id.slice(-2) }}</span>
                <strong>{{ slotLabel(slot) }}</strong>
                <small>{{ formatPrice(slot.rent_cents_per_day) }} {{ text.marketRentPerDay }}</small>
                <i :class="{ open: slot.available, held: !slot.available }">{{ slot.available ? text.marketAvailable : (slot.installation?.title ? `${text.marketOccupied} · ${slot.installation.title}` : text.marketOccupied) }}</i>
              </button>
            </div>
            <form class="rent-form" @submit.prevent="submitRent">
              <div class="form-title">{{ selectedSlot ? `${text.marketSlotSelected} · ${slotLabel(selectedSlot)}` : (locale === 'zh' ? '从上方列表或 3D 展厅选择一个展位' : 'Pick a booth above or in the 3D gallery') }}</div>
              <label>{{ text.marketArtworkTitle }}<input v-model="rentForm.title" maxlength="80" required :placeholder="locale === 'zh' ? '例如：窗台上的晨光' : 'e.g. Morning Light on the Sill'" /></label>
              <label>{{ text.marketArtworkDesc }}<textarea v-model="rentForm.description" rows="2" maxlength="1200" :placeholder="locale === 'zh' ? '材质、尺寸、创作故事或成交说明' : 'Medium, size, story or sale note'"></textarea></label>
              <div class="two-col">
                <label>{{ text.marketPrice }}<input v-model="rentForm.price" type="number" min="0.01" step="0.01" required placeholder="1280" /></label>
                <label>{{ text.marketDays }}<input v-model.number="rentForm.days" type="number" :min="store.meta.min_days" :max="store.meta.max_days" required /></label>
              </div>
              <div class="day-presets">
                <button v-for="days in store.meta.days_presets" :key="days" type="button" :class="{ active: Number(rentForm.days) === days }" @click="rentForm.days = days">{{ days }} {{ text.marketDaysUnit }}</button>
              </div>
              <label class="file-label" :class="{ filled: rentForm.imageData }">
                <span>{{ rentForm.imageName || text.marketChooseImage }}</span>
                <input type="file" accept="image/png,image/jpeg,image/webp" @change="chooseImage" />
              </label>
              <img v-if="rentForm.imageData" class="upload-preview" :src="rentForm.imageData" :alt="rentForm.imageName || text.marketUploaded" />
              <p v-if="imageError" class="error" role="alert">{{ imageError }}</p>
              <div class="two-col">
                <label>{{ locale === 'zh' ? '宽 cm（可选）' : 'Width cm (optional)' }}<input v-model="rentForm.width_cm" type="number" min="1" max="2000" step="0.1" /></label>
                <label>{{ locale === 'zh' ? '高 cm（可选）' : 'Height cm (optional)' }}<input v-model="rentForm.height_cm" type="number" min="1" max="2000" step="0.1" /></label>
              </div>
              <div class="total-row"><span>{{ text.marketTotal }}</span><strong>{{ formatPrice(rentTotal) }}</strong></div>
              <p class="fine-print">{{ text.marketDepositNote }}</p>
              <button class="button-primary pay-submit" type="submit" :disabled="busy || !selectedSlot || !selectedSlot.available">{{ text.marketSubmitPay }} ↗</button>
            </form>
          </section>

          <section v-else-if="tab === 'buy'" class="panel-section">
            <div class="panel-eyebrow">{{ text.marketListings }} <span>{{ buyersListings.length }}</span></div>
            <p v-if="!buyersListings.length" class="empty-note">{{ text.marketNoListings }}</p>
            <div class="listing-list">
              <article v-for="item in buyersListings" :key="item.id" class="listing-card" :class="{ sold: item.status === 'sold' }">
                <img :src="item.image_url" :alt="item.title" />
                <div class="listing-copy">
                  <div class="listing-top"><h3>{{ item.title }}</h3><span v-if="item.status === 'sold'" class="sold-tag">{{ text.marketSoldBadge }}</span></div>
                  <p class="artist">{{ item.artist_name }} · {{ slotLabel(item.slot) }}</p>
                  <p class="desc">{{ item.description }}</p>
                  <div class="listing-foot">
                    <strong>{{ formatPrice(item.price_cents) }}</strong>
                    <button v-if="item.status === 'active'" type="button" class="button-tonal" :disabled="item.artist_id === store.user?.id" @click="openBuy(item)">{{ item.artist_id === store.user?.id ? text.marketBuyOwn : text.marketBuy }} ↗</button>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <section v-else class="panel-section">
            <template v-if="!store.isLoggedIn">
              <p class="empty-note">{{ text.marketAuthHint }}</p>
              <button type="button" class="button-primary" @click="authOpen = true; authMode = 'register'">{{ text.marketRegisterAction }}</button>
            </template>
            <template v-else>
              <div class="panel-eyebrow">{{ text.marketMyInstallations }} <span>{{ myInstallations.length }}</span></div>
              <p v-if="!myInstallations.length" class="empty-note">{{ text.marketNoInstallations }}</p>
              <article v-for="installation in myInstallations" :key="installation.id" class="mine-card">
                <img :src="installation.image_url" :alt="installation.title" />
                <div>
                  <div class="listing-top"><h3>{{ installation.title }}</h3><span class="status-tag" :class="installation.status">{{ installStatusLabel(installation.status) }}</span></div>
                  <p class="artist">{{ slotLabel(installation.slot) }} · {{ formatPrice(installation.price_cents) }}</p>
                  <p v-if="installation.rent_order" class="meta-line">{{ text.marketRentOrder }} {{ formatPrice(installation.rent_order.amount_cents) }} · {{ installation.rent_order.days }} {{ text.marketDaysUnit }} · {{ formatDate(installation.rent_order.ends_at || installation.ends_at) }}</p>
                  <p v-if="installation.sale_order" class="meta-line">{{ text.marketSaleOrder }} · {{ orderStatusLabel(installation.sale_order.status) }} · {{ installation.sale_order.buyer_name }}</p>
                  <div class="card-actions">
                    <button v-if="installation.status === 'pending_payment' && installation.rent_order" type="button" class="button-primary" @click="openPendingRent(installation)">{{ text.marketPayNow }}</button>
                    <button v-if="['pending_payment', 'active'].includes(installation.status)" type="button" class="button-tonal" :disabled="busy" @click="withdraw(installation)">{{ text.marketWithdraw }}</button>
                  </div>
                </div>
              </article>

              <div class="panel-eyebrow orders-head">{{ text.marketMyOrders }} <span>{{ myOrders.length }}</span></div>
              <p v-if="!myOrders.length" class="empty-note">{{ text.marketNoOrders }}</p>
              <article v-for="order in myOrders" :key="order.id" class="order-card">
                <div class="order-top">
                  <span class="role-tag" :class="order.role">{{ order.role === 'buyer' ? text.marketRoleBuyer : text.marketRoleSeller }}</span>
                  <span class="order-id">{{ text.marketOrderNo }} · {{ order.id.slice(0, 8) }}</span>
                  <span class="status-tag" :class="order.status">{{ orderStatusLabel(order.status) }}</span>
                </div>
                <h3>{{ order.installation?.title }}</h3>
                <p class="meta-line">{{ order.role === 'buyer' ? `${text.marketRoleSeller}: ${order.seller_name}` : `${text.marketRoleBuyer}: ${order.buyer_name}` }} · {{ formatPrice(order.amount_cents) }}</p>
                <p class="meta-line">{{ order.shipping_name }} · {{ order.shipping_phone }} · {{ order.shipping_address }}</p>
                <p v-if="order.tracking_no" class="meta-line">{{ order.carrier }} · {{ order.tracking_no }}</p>
                <div v-if="order.can_ship" class="ship-form">
                  <input v-model.trim="shipDrafts[order.id].carrier" maxlength="40" :placeholder="text.marketCarrier" />
                  <input v-model.trim="shipDrafts[order.id].tracking_no" maxlength="80" :placeholder="text.marketTracking" />
                  <button type="button" class="button-primary" :disabled="busy" @click="ship(order)">{{ text.marketShip }}</button>
                </div>
                <div class="card-actions">
                  <button v-if="order.can_pay" type="button" class="button-primary" @click="openPendingPay(order)">{{ text.marketPayOrder }}</button>
                  <button v-if="order.can_deliver" type="button" class="button-primary" :disabled="busy" @click="deliver(order)">{{ text.marketDeliver }}</button>
                  <button v-if="order.can_cancel" type="button" class="button-tonal" :disabled="busy" @click="cancelOrder(order)">{{ text.marketCancel }}</button>
                </div>
              </article>
            </template>
          </section>
        </aside>
      </section>

      <footer class="next-station">
        <span>04 / 06 · ARTILUS MARKET</span>
        <router-link to="/experience/studio">{{ text.studio }} <strong>↗</strong></router-link>
      </footer>
    </template>
  </ExperienceShell>

  <div v-if="buyInstallation" class="modal-overlay" role="dialog" aria-modal="true" :aria-label="text.marketBuyTitle" @keydown.esc="closeBuy">
    <section class="modal-card">
      <button type="button" class="modal-close" :aria-label="text.close" @click="closeBuy">×</button>
      <p class="modal-kicker">{{ text.marketBuyTitle }} · {{ slotLabel(buyInstallation.slot) }}</p>
      <h2>{{ buyInstallation.title }}</h2>
      <p class="modal-artist">{{ buyInstallation.artist_name }} · {{ formatPrice(buyInstallation.price_cents) }}</p>
      <img class="modal-image" :src="buyInstallation.image_url" :alt="buyInstallation.title" />
      <p class="modal-desc">{{ buyInstallation.description }}</p>
      <p class="modal-note">{{ text.marketBuyerNote }}</p>
      <template v-if="store.isLoggedIn">
        <form class="order-form" @submit.prevent="submitBuy">
          <label>{{ text.marketShipName }}<input v-model.trim="buyForm.shipping_name" maxlength="60" required /></label>
          <label>{{ text.marketShipPhone }}<input v-model.trim="buyForm.shipping_phone" maxlength="40" /></label>
          <label>{{ text.marketShipAddress }}<textarea v-model.trim="buyForm.shipping_address" rows="2" maxlength="300" required></textarea></label>
          <p v-if="buyError" class="error" role="alert">{{ buyError }}</p>
          <button class="button-primary" type="submit" :disabled="busy || buyInstallation.status !== 'active' || buyInstallation.artist_id === store.user?.id">{{ text.marketCreateOrder }} ↗</button>
        </form>
      </template>
      <template v-else>
        <p class="error">{{ text.marketLoginRequired }}</p>
        <button type="button" class="button-primary" @click="closeBuy(); authOpen = true; authMode = 'login'">{{ text.marketLogin }} / {{ text.marketRegister }}</button>
      </template>
    </section>
  </div>

  <div v-if="paying" class="modal-overlay" role="dialog" aria-modal="true" :aria-label="text.marketSandbox" @keydown.esc="cancelPayment">
    <section class="modal-card pay-card">
      <p class="modal-kicker">{{ text.marketSandbox }}</p>
      <h2>{{ paying.kind === 'rent' ? text.marketTotal : text.marketPayOrder }}</h2>
      <p class="modal-artist">{{ paying.title }}</p>
      <p class="modal-desc">{{ paying.detail }}</p>
      <div class="pay-amount">{{ formatPrice(paying.amount) }}</div>
      <p class="modal-note">{{ text.marketSandboxNote }}</p>
      <p v-if="actionError" class="error" role="alert">{{ actionError }}</p>
      <div class="pay-actions">
        <button type="button" class="button-tonal" :disabled="busy" @click="cancelPayment">{{ text.marketCancel }}</button>
        <button type="button" class="button-primary" :disabled="busy" @click="confirmPay">{{ text.marketPayNow }} ↗</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.market-layout { display: grid; grid-template-columns: minmax(0, 1fr) 380px; gap: 24px; align-items: start; }
.scene-stage { position: relative; height: clamp(430px, 57vw, 640px); overflow: hidden; border-radius: 18px; background: #0c252d; box-shadow: 0 18px 50px rgba(3,23,29,.22); }
.scene-canvas { position: absolute; inset: 0; }
.scene-canvas :deep(canvas) { display: block; width: 100%; height: 100%; cursor: grab; }
.scene-canvas :deep(canvas:active) { cursor: grabbing; }
.corner-label { position: absolute; top: 17px; left: 17px; z-index: 3; display: grid; grid-template-columns: 6px auto; align-items: center; gap: 6px; padding: 10px 13px; border: 1px solid rgba(222,235,220,.13); border-radius: 9px; background: rgba(7,26,32,.58); color: #f4f0d7; font-family: var(--font-mono); font-size: 10px; letter-spacing: .09em; pointer-events: none; }
.corner-label > span { width: 5px; height: 5px; border-radius: 50%; background: #d9c48a; }
.corner-label small { grid-column: 1 / -1; color: #b5ccc4; font-size: 8px; letter-spacing: 0; }
.scene-badges { position: absolute; right: 15px; bottom: 15px; z-index: 3; display: flex; gap: 8px; pointer-events: none; }
.scene-badges span { padding: 6px 10px; border: 1px solid rgba(222,235,220,.16); border-radius: 999px; background: rgba(7,26,32,.62); color: #e8efe6; font-size: 10px; }
.scene-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 16px; }
.hint { display: flex; align-items: center; gap: 8px; color: var(--text-faint); font-size: 11px; line-height: 1.7; }
.drag-icon { width: 24px; height: 24px; flex: none; display: inline-flex; align-items: center; justify-content: center; border: 1px solid var(--line-soft); border-radius: 6px; }
.buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.buttons button { min-height: 38px; padding: 7px 13px; font-size: 11px; }
.loading-note, .notice, .error { margin: 12px 0 0; font-size: 12px; line-height: 1.7; }
.loading-note { color: var(--text-faint); }
.notice { padding: 10px 13px; border-left: 3px solid var(--primary); background: var(--primary-soft); color: var(--primary); }
.error { color: var(--secondary); }

.market-panel { padding-left: 2px; }
.account-bar { margin-bottom: 16px; padding: 14px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-low); }
.account-chip { display: flex; align-items: center; gap: 10px; }
.live-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--primary); }
.account-chip > span:nth-child(2) { display: flex; flex-direction: column; flex: 1; min-width: 0; }
.account-chip small, .account-guest > span { color: var(--text-faint); font-size: 9px; letter-spacing: .06em; }
.account-chip strong { font-size: 13px; }
.account-chip button { border: 0; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.account-guest { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.account-guest .button-tonal { min-height: 32px; padding: 5px 12px; border-radius: 9px; font-size: 11px; }
.auth-form { display: flex; flex-direction: column; gap: 10px; margin-top: 13px; padding-top: 13px; border-top: 1px solid var(--line-soft); }
.auth-tabs { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid var(--line-soft); border-radius: 8px; overflow: hidden; }
.auth-tabs button { min-height: 32px; border: 0; background: transparent; color: var(--text-faint); font-size: 11px; cursor: pointer; }
.auth-tabs button.active { background: var(--primary-container); color: var(--on-primary-container); }
.auth-form label, .rent-form label, .order-form label { display: flex; flex-direction: column; gap: 5px; color: var(--text-faint); font-size: 10px; }
.auth-form input, .rent-form input, .rent-form textarea, .order-form input, .order-form textarea, .ship-form input { width: 100%; padding: 9px 11px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); font-size: 12px; }
.auth-form .button-primary, .pay-submit, .order-form .button-primary { min-height: 38px; padding: 8px 14px; border-radius: 10px; font-size: 12px; }
.auth-hint { margin: 0; color: var(--text-faint); font-size: 10px; line-height: 1.6; }

.panel-tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin-bottom: 16px; padding: 4px; border-radius: 11px; background: var(--surface-low); }
.panel-tabs button { min-height: 36px; padding: 5px 7px; border: 0; border-radius: 8px; background: transparent; color: var(--text-faint); font-size: 11px; cursor: pointer; }
.panel-tabs button.active { background: var(--primary-container); color: var(--on-primary-container); }
.panel-tabs i { font-style: normal; font-family: var(--font-mono); font-size: 9px; opacity: .75; }
.panel-eyebrow { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; color: var(--text-faint); font-size: 10px; letter-spacing: .09em; }
.panel-eyebrow > span { color: var(--primary); font-family: var(--font-mono); font-size: 9px; letter-spacing: 0; }
.slot-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; margin-bottom: 16px; }
.slot-card { display: flex; flex-direction: column; gap: 3px; padding: 10px; border: 1px solid var(--line-soft); border-radius: 10px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.slot-card:hover:not(:disabled) { border-color: var(--primary); background: var(--primary-soft); }
.slot-card.selected { border-color: var(--primary); background: var(--primary-soft); box-shadow: inset 0 0 0 1px var(--primary); }
.slot-card.occupied { opacity: .55; cursor: not-allowed; }
.slot-no { color: var(--text-faint); font-family: var(--font-mono); font-size: 8px; letter-spacing: .06em; }
.slot-card strong { font-size: 11px; font-weight: 600; line-height: 1.35; }
.slot-card small { color: var(--text-dim); font-size: 10px; }
.slot-card i { margin-top: 2px; font-style: normal; font-size: 9px; color: var(--text-faint); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }
.slot-card i.open { color: var(--primary); }
.slot-card i.held { color: var(--secondary); }

.rent-form { display: flex; flex-direction: column; gap: 11px; padding: 14px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.form-title { color: var(--primary); font-size: 11px; font-weight: 600; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
.day-presets { display: flex; gap: 6px; }
.day-presets button { flex: 1; min-height: 30px; border: 1px solid var(--line-soft); border-radius: 7px; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.day-presets button.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.file-label { align-items: flex-start !important; padding: 10px; border: 1px dashed var(--line); border-radius: 8px; color: var(--text-dim) !important; font-size: 11px !important; cursor: pointer; }
.file-label.filled { border-style: solid; border-color: var(--primary); color: var(--primary) !important; }
.file-label input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.upload-preview { display: block; width: 100%; max-height: 150px; object-fit: contain; border-radius: 8px; background: var(--surface-lowest); }
.total-row { display: flex; align-items: baseline; justify-content: space-between; padding-top: 9px; border-top: 1px solid var(--line-soft); font-size: 11px; color: var(--text-dim); }
.total-row strong { color: var(--primary); font-family: var(--font-mono); font-size: 19px; }
.fine-print { margin: 0; color: var(--text-faint); font-size: 9px; line-height: 1.7; }
.pay-submit { width: 100%; }

.empty-note { margin: 12px 0 18px; color: var(--text-faint); font-size: 11px; line-height: 1.8; }
.listing-list { display: flex; flex-direction: column; gap: 10px; }
.listing-card, .mine-card { display: grid; grid-template-columns: 78px 1fr; gap: 11px; padding: 10px; border: 1px solid var(--line-soft); border-radius: 11px; background: var(--surface-low); }
.listing-card > img, .mine-card > img { width: 78px; height: 90px; object-fit: cover; border-radius: 7px; background: var(--surface-lowest); }
.listing-card.sold { opacity: .72; }
.listing-top { display: flex; align-items: start; justify-content: space-between; gap: 8px; }
.listing-top h3, .mine-card h3, .order-card h3 { margin: 0; font-size: 12px; font-weight: 600; line-height: 1.4; }
.artist { margin: 3px 0 5px; color: var(--text-faint); font-size: 9px; }
.desc { margin: 0 0 7px; color: var(--text-dim); font-size: 10px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.listing-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.listing-foot strong { color: var(--primary); font-family: var(--font-mono); font-size: 13px; }
.listing-foot .button-tonal, .card-actions button { min-height: 30px; padding: 5px 10px; border-radius: 8px; font-size: 10px; }
.sold-tag, .status-tag, .role-tag { display: inline-flex; align-items: center; flex: none; padding: 3px 7px; border-radius: 999px; font-size: 8px; font-weight: 600; letter-spacing: .04em; }
.sold-tag { background: var(--secondary-container); color: var(--on-secondary-container); }
.status-tag.pending_payment { background: var(--surface-high); color: var(--text-dim); }
.status-tag.active, .status-tag.paid { background: var(--primary-container); color: var(--on-primary-container); }
.status-tag.sold, .status-tag.delivered { background: var(--secondary-container); color: var(--on-secondary-container); }
.status-tag.shipped { background: var(--tertiary-soft); color: var(--tertiary); }
.status-tag.expired, .status-tag.cancelled, .status-tag.withdrawn { background: var(--surface-high); color: var(--text-faint); }
.role-tag.buyer { background: var(--primary-soft); color: var(--primary); }
.role-tag.seller { background: var(--secondary-container); color: var(--on-secondary-container); }
.mine-card { margin-bottom: 8px; }
.meta-line { margin: 3px 0; color: var(--text-faint); font-size: 9px; line-height: 1.55; }
.card-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.orders-head { margin-top: 20px; padding-top: 14px; border-top: 1px solid var(--line-soft); }
.order-card { margin-bottom: 8px; padding: 12px; border: 1px solid var(--line-soft); border-radius: 11px; background: var(--surface-low); }
.order-top { display: flex; align-items: center; gap: 7px; margin-bottom: 7px; }
.order-id { flex: 1; color: var(--text-faint); font-family: var(--font-mono); font-size: 8px; }
.ship-form { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-top: 8px; }
.ship-form input { padding: 7px 8px; font-size: 10px; }
.ship-form button { grid-column: 1 / -1; min-height: 30px; padding: 5px 10px; border-radius: 8px; font-size: 10px; }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 36px 0 30px; padding-top: 24px; border-top: 1px solid var(--line-soft); color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.next-station a { font-family: var(--font-body); font-size: 14px; color: var(--text); }
.next-station a:hover { color: var(--primary); text-decoration: none; }
.next-station strong { color: var(--primary); font-weight: 400; font-size: 20px; }

.modal-overlay { position: fixed; inset: 0; z-index: 110; display: flex; align-items: center; justify-content: center; padding: 24px; background: rgba(5,23,27,.76); backdrop-filter: blur(9px); }
.modal-card { position: relative; width: min(470px, 100%); max-height: 91svh; overflow: auto; padding: 26px; border-radius: 18px; background: var(--surface-low); color: var(--text); box-shadow: 0 24px 80px rgba(0,0,0,.32); }
.modal-close { position: absolute; top: 8px; right: 12px; border: 0; background: none; color: var(--text-dim); font-size: 25px; cursor: pointer; }
.modal-kicker { margin: 0 0 8px; color: var(--primary); font-size: 10px; letter-spacing: .09em; }
.modal-card h2 { margin: 0 0 4px; font-size: 22px; }
.modal-artist { margin: 0 0 12px; color: var(--text-faint); font-size: 11px; }
.modal-image { display: block; width: 100%; max-height: 190px; object-fit: contain; margin-bottom: 12px; border-radius: 9px; background: var(--surface-lowest); }
.modal-desc { margin: 0 0 8px; color: var(--text-dim); font-size: 12px; line-height: 1.7; }
.modal-note { margin: 0 0 14px; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.order-form { display: flex; flex-direction: column; gap: 10px; }
.pay-amount { margin: 16px 0; color: var(--primary); font-family: var(--font-mono); font-size: 34px; font-weight: 600; }
.pay-actions { display: flex; justify-content: flex-end; gap: 9px; margin-top: 16px; }
.pay-actions button { min-height: 40px; padding: 8px 16px; border-radius: 10px; font-size: 12px; }

@media (min-width: 1001px) { .market-panel { position: sticky; top: 98px; max-height: calc(100svh - 116px); overflow-y: auto; scrollbar-width: thin; } }
@media (max-width: 1000px) { .market-layout { grid-template-columns: 1fr; } .market-panel { padding-top: 8px; } .scene-stage { height: clamp(360px, 62vw, 520px); } }
@media (max-width: 560px) { .market-layout { gap: 14px; } .scene-stage { height: 340px; border-radius: 12px; } .slot-grid { gap: 5px; } .slot-card { padding: 8px; } .modal-card { padding: 20px; } .next-station a { font-size: 12px; } }
</style>
