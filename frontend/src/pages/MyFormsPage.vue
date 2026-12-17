<script setup>
import ConfirmDialog from '../components/ConfirmDialog.vue'
import { useAuthStore } from '../stores/auth.js'
import { forceReleaseForm, removeCoauthor } from '../api/collaboration.js'
import { collaborationText as text, listAccess, localTime, takeInviteNotice } from '../utils/collaboration.js'
const auth = useAuthStore(), collaborationConfirm = ref(null)
async function collaborationAction(form, leave = false) {
  if (!await collaborationConfirm.value.ask({ title: leave ? text.leave : text.release,
    message: leave ? text.leaveConfirm : text.force(form.lock?.locked_by?.name), confirmText: leave ? text.leave : text.release })) return
  try { if (leave) await removeCoauthor(form.id, auth.user.id); else await forceReleaseForm(form.id); await loadForms() }
  catch (error) { if (!error.handled) messageDialog.value?.show(error.message) }
}
function visibleAgain() { if (document.visibilityState === 'visible') loadForms() }
onMounted(() => { document.addEventListener('visibilitychange', visibleAgain); const message = takeInviteNotice(); if (message) showNotice(message) })
onBeforeUnmount(() => document.removeEventListener('visibilitychange', visibleAgain))

import AiGenerateDialog from '../components/AiGenerateDialog.vue'
import { getAiLimits } from '../api/ai.js'
import { aiText, moderationText, hasAiUnchecked } from '../utils/ai.js'
import { useAiNoticeStore } from '../stores/aiNotice.js'

import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createForm, deleteForm, listForms, copyForm } from '../api/forms.js'
import NoAccessPage from './NoAccessPage.vue'
import MessageDialog from '../components/MessageDialog.vue'
import { participantLink, copyParticipantLink } from '../utils/formPublication.js'

const route = useRoute()
const router = useRouter()
const aiLimits = ref(null), aiOpen = ref(false)
const aiNotice = useAiNoticeStore()
let active = true
onBeforeUnmount(() => { active = false })
async function loadAiLimits() {
  try { const result = await getAiLimits(); if (active) aiLimits.value = result }
  catch { if (active) aiLimits.value = null }
}
async function aiCreated(result) {
  aiNotice.set(result)
  aiOpen.value = false
  await router.push(`/forms/${result.form_id}/edit`)
}
onMounted(loadAiLimits)
const forms = ref([])
const loading = ref(true)
const loadError = ref('')
const forbidden = ref(false)
const typeFilter = ref('all')
const statusFilter = ref('all')
const createDialog = ref(null)
const deleteDialog = ref(null)
const newTitle = ref('')
const newIsTest = ref(false)
const creating = ref(false)
const createError = ref('')
const deleting = ref(false)
const deleteError = ref('')
const selectedForm = ref(null)
const copying = ref(false)
const notice = ref('')
const messageDialog = ref(null)
let noticeTimer
onBeforeUnmount(() => clearTimeout(noticeTimer))

function showNotice(message) {
  notice.value = message
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = '' }, 4000)
}

async function createCopy(form) {
  if (copying.value) return
  copying.value = true
  try {
    const copied = await copyForm(form.id)
    await loadForms()
    showNotice(`Копия создана: ${copied.title}`)
  } catch (error) {
    if (error.handled) return
    messageDialog.value.show(error.detail ?? error.message)
    returnToLogin(error)
  } finally { copying.value = false }
}

async function copyLink(form) {
  const link = participantLink(window.location.origin, form.public_code)
  if (await copyParticipantLink(link, navigator.clipboard)) showNotice('Скопировано')
  else messageDialog.value.show(['Скопируйте ссылку вручную:', link])
}

const visibleForms = computed(() => forms.value.filter(form =>
  (typeFilter.value === 'all' || form.is_test === (typeFilter.value === 'test')) &&
  (statusFilter.value === 'all' || form.is_published === (statusFilter.value === 'published')),
))

function returnToLogin(error) {
  if (error.status === 401) router.replace({ path: '/login', query: { redirect: route.fullPath } })
}

async function loadForms() {
  loading.value = true
  loadError.value = ''
  forbidden.value = false
  try {
    forms.value = await listForms()
  } catch (error) {
    if (error.handled) return
    forbidden.value = error.status === 403
    loadError.value = error.message
    returnToLogin(error)
  } finally {
    loading.value = false
  }
}

function openCreate(isTest) {
  newTitle.value = ''
  newIsTest.value = isTest
  createError.value = ''
  createDialog.value.showModal()
}

function closeCreate() {
  if (!creating.value) createDialog.value.close()
}

async function submitCreate() {
  if (creating.value) return
  const title = newTitle.value.trim()
  if ([...title].length < 1 || [...title].length > 255) {
    createError.value = 'Название должно содержать от 1 до 255 символов'
    return
  }
  creating.value = true
  createError.value = ''
  try {
    const form = await createForm({ title, is_test: newIsTest.value })
    createDialog.value.close()
    await router.push(`/forms/${form.id}/edit`)
  } catch (error) {
    if (error.handled) return
    createError.value = error.message
    returnToLogin(error)
  } finally {
    creating.value = false
  }
}

function openDelete(form) {
  selectedForm.value = form
  deleteError.value = ''
  deleteDialog.value.showModal()
}

function closeDelete() {
  if (!deleting.value) deleteDialog.value.close()
}

async function confirmDelete() {
  if (deleting.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteForm(selectedForm.value.id)
    forms.value = forms.value.filter(form => form.id !== selectedForm.value.id)
    deleteDialog.value.close()
  } catch (error) {
    if (error.handled) return
    deleteError.value = error.message
    returnToLogin(error)
  } finally {
    deleting.value = false
  }
}

function formatDate(value) {
  // timestamp в API хранится в UTC, даже если строка приходит без суффикса Z.
  const utc = /Z$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`
  return new Date(utc).toLocaleString('ru-RU')
}

onMounted(loadForms)
</script>

<template>
  <NoAccessPage v-if="forbidden" />
  <section v-else>
    <h1>Мои опросы и тесты</h1>
    <p v-if="notice" role="status">{{ notice }}</p>
    <div class="actions">
      <button @click="openCreate(false)">Создать опрос</button>
      <button @click="openCreate(true)">Создать тест</button>
      <button v-if="aiLimits?.enabled" @click="aiOpen = true">{{ aiText.title }}</button>
    </div>
    <div class="filters">
      <label>Тип <select v-model="typeFilter"><option value="all">Все типы</option><option value="survey">Опросы</option><option value="test">Тесты</option></select></label>
      <label>Статус <select v-model="statusFilter"><option value="all">Все статусы</option><option value="draft">Черновики</option><option value="published">Опубликованные</option></select></label>
    </div>
    <p v-if="loading" role="status">Загрузка…</p>
    <div v-else-if="loadError" role="alert" class="error"><p>{{ loadError }}</p><button @click="loadForms">Повторить</button></div>
    <p v-else-if="!visibleForms.length">{{ forms.length ? 'Нет форм с выбранными фильтрами.' : 'У вас пока нет опросов и тестов.' }}</p>
    <div v-else class="table-scroll">
      <table>
        <thead><tr><th>Название</th><th>Тип</th><th>Статус</th><th>Доступ</th><th>Число прохождений</th><th>Дата создания</th><th>Действия</th></tr></thead>
        <tbody>
          <tr v-for="form in visibleForms" :key="form.id">
            <td>{{ form.title }} <template v-if="form.my_role === 'coauthor'"><span>{{ text.coauthor }}</span><p>Владелец: {{ form.owner.name }}</p></template> <span v-if="form.is_blocked" class="blocked-badge" :title="form.block_reason">⚠ Заблокирована</span></td><td>{{ form.is_test ? 'Тест' : 'Опрос' }}</td>
            <td>{{ form.is_published ? 'Опубликован' : 'Черновик' }} <span v-if="hasAiUnchecked(form)" :title="moderationText.tooltip">⚠ {{ moderationText.badge }}</span></td><td>{{ form.requires_login ? 'Авторизованным' : 'Всем' }}</td>
            <td>{{ form.attempts_count }}</td><td>{{ formatDate(form.created_at) }}</td>
            <td><div class="actions">
              <span v-if="listAccess(form).label">{{ listAccess(form).label }}</span>
              <button v-if="listAccess(form).other" disabled :title="`Форма занята до ${localTime(form.lock.expires_at)}`">Редактировать</button>
              <RouterLink v-else :to="`/forms/${form.id}/edit`">{{ form.is_published ? 'Открыть' : 'Редактировать' }}</RouterLink>
              <button :disabled="copying" @click="createCopy(form)">Копия</button>
              <button v-if="form.is_published" @click="copyLink(form)">Скопировать ссылку</button>
              <RouterLink v-if="form.is_published" :to="`/forms/${form.id}/stats`">Статистика</RouterLink>
              <button v-if="listAccess(form).canRelease" @click="collaborationAction(form)">Освободить</button>
              <button v-if="listAccess(form).canDelete" @click="openDelete(form)">Удалить</button>
              <button v-if="listAccess(form).canLeave" @click="collaborationAction(form, true)">{{ text.leave }}</button>
            </div></td>
          </tr>
        </tbody>
      </table>
    </div>
    <dialog ref="createDialog" aria-labelledby="create-heading" @cancel.prevent="closeCreate">
      <h2 id="create-heading">{{ newIsTest ? 'Создать тест' : 'Создать опрос' }}</h2>
      <form novalidate @submit.prevent="submitCreate">
        <div class="field"><label for="new-title">Название</label><input id="new-title" v-model="newTitle" autofocus :disabled="creating" aria-describedby="create-error"></div>
        <p v-if="createError" id="create-error" class="error" role="alert">{{ createError }}</p>
        <div class="actions"><button :disabled="creating">{{ creating ? 'Создаём…' : 'Создать' }}</button><button type="button" :disabled="creating" @click="closeCreate">Отмена</button></div>
      </form>
    </dialog>
    <dialog ref="deleteDialog" aria-labelledby="delete-heading" @cancel.prevent="closeDelete">
      <h2 id="delete-heading">Удалить форму?</h2>
      <p>{{ selectedForm?.title }}</p><p>Будут удалены форма и все прохождения</p>
      <p v-if="deleteError" class="error" role="alert">{{ deleteError }}</p>
      <div class="actions"><button :disabled="deleting" @click="confirmDelete">{{ deleting ? 'Удаляем…' : 'Удалить' }}</button><button autofocus :disabled="deleting" @click="closeDelete">Отмена</button></div>
    </dialog>
  </section>
  <AiGenerateDialog v-if="aiOpen" :limits="aiLimits" @limits="aiLimits = $event" @close="aiOpen = false" @created="aiCreated" />
  <MessageDialog ref="messageDialog" />
  <ConfirmDialog ref="collaborationConfirm" />
</template>
