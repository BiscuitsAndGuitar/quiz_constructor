<script setup>
import { nextTick } from 'vue'
import CoauthorsDialog from '../components/CoauthorsDialog.vue'
import LockExitDialog from '../components/LockExitDialog.vue'
import { acquireForm, releaseForm, forceReleaseForm, getCoauthors } from '../api/collaboration.js'
import { collaborationText as text, lockConflict, lockTransition, needsLockTimer, needsExitDialog, wasEditConfirmed, confirmEdit, needsEditConfirmation } from '../utils/collaboration.js'

import { aiText, moderationText, hasAiUnchecked, publicationError } from '../utils/ai.js'
import { useAiNoticeStore } from '../stores/aiNotice.js'
import { isAdmin } from '../utils/access.js'
import { useAuthStore } from '../stores/auth.js'
import { computed, onBeforeUnmount, ref, toRaw, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { getForm, saveForm, publishForm, copyForm } from '../api/forms.js'
import { participantLink, copyParticipantLink, isReadOnly } from '../utils/formPublication.js'
import { addBlock, formSavePayload, formSnapshot, hasFormChanges, moveBlock, moveQuestion,
  newBlock, prepareFormForEditor, questionNumbers, removeBlock, totalPoints } from '../utils/formEditor.js'
import BlockEditor from '../components/BlockEditor.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import FormSettings from '../components/FormSettings.vue'
import GradingScaleEditor from '../components/GradingScaleEditor.vue'
import NoAccessPage from './NoAccessPage.vue'
import NotFoundPage from './NotFoundPage.vue'
import { deletionReferences, referenceErrors } from '../utils/conditions.js'
import MessageDialog from '../components/MessageDialog.vue'
import FormPreview from '../components/FormPreview.vue'
import LibraryMetadataDialog from '../components/LibraryMetadataDialog.vue'
import LibraryPickerDialog from '../components/LibraryPickerDialog.vue'
import { insertLibraryBlock } from '../utils/library.js'
import { collapseAllSections, settingsSection, gradingSection, expandForErrors, remapCollapsed, toggleCollapsed } from '../utils/editorDisplay.js'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const form = ref(null)
const loading = ref(true)
const saving = ref(false)
const errorMessage = ref('')
const errorStatus = ref(null)
const saved = ref(false)
const snapshot = ref('')
const leaveDialog = ref(null)
const deleteDialog = ref(null)
const messageDialog = ref(null)
const publishDialog = ref(null)
const publishing = ref(false)
const copying = ref(false)
const copiedLink = ref(false)
const previewOpen = ref(false)
const libraryBlock = ref(null)
const libraryPickerOpen = ref(false)
let copyNoticeTimer
const readOnly = computed(() => isReadOnly(form.value))
const busy = computed(() => saving.value || publishing.value || copying.value)
const publicLink = computed(() => form.value ? participantLink(window.location.origin, form.value.public_code) : '')
onBeforeUnmount(() => clearTimeout(copyNoticeTimer))
// Только состояние отображения: не входит в форму, снимок и запрос сохранения.
const collapsed = ref(new Set())
const dirty = computed(() => !!form.value && !form.value.is_published && hasFormChanges(form.value, snapshot.value))
const numbers = computed(() => questionNumbers(form.value?.blocks || []))

const lockState = ref('idle'), currentLock = ref(null), metadata = ref(null), stale = ref(false)
const lockDialog = ref(null), exitDialog = ref(null), coauthorsOpen = ref(false)
const listPath = computed(() => isAdmin(auth.user) ? '/admin/forms' : '/my/forms')
const lockBlocked = computed(() => !needsLockTimer(lockState.value))
let timer = null, renewing = false, generation = 0, active = true, leaving = false, renewalRequest = null
function stopTimer() { clearInterval(timer); timer = null }
function startTimer() { stopTimer(); if (needsLockTimer(lockState.value)) timer = setInterval(() => renew(), 60000) }
function lost(error) {
  currentLock.value = error.body || null
  lockState.value = form.value ? 'lost' : 'occupied'
  stopTimer()
}
async function renew(manual = false) {
  if (renewing || !active || readOnly.value || (!manual && !needsLockTimer(lockState.value))) return
  const current = generation, id = route.params.id
  renewing = true
  try {
    renewalRequest = acquireForm(id)
    const result = await renewalRequest
    if (!active || current !== generation) return
    currentLock.value = result; lockState.value = 'owned'
    if (manual) stale.value = true
    startTimer()
  } catch (error) {
    if (!active || current !== generation || error.handled) return
    if (error.status === 409) { lost(error); if (!lockConflict(error)) showMessage(error.message) }
    else if ([403,404].includes(error.status)) { lost(error); showMessage(error.message) }
    else { lockState.value = lockTransition(lockState.value, 'network'); startTimer() }
  } finally { if (current === generation) renewing = false }
}
onBeforeUnmount(() => { active = false; generation++; stopTimer() })
async function confirmLeave() {
  if (leaving || !auth.token) return true
  if (publishing.value) return false
  if (dirty.value && !await leaveDialog.value.ask({ title: 'Несохранённые изменения',
    message: 'Несохранённые изменения будут потеряны. Сохраните их',
    cancelText: 'Остаться', confirmText: 'Уйти без сохранения' })) return false
  if (needsExitDialog(lockState.value, readOnly.value)) {
    const answer = await exitDialog.value.ask()
    if (answer === 'stay') return false
    // Сначала останавливаем продление, чтобы оно не заняло форму снова после DELETE.
    stopTimer(); generation++
    // Дожидаемся уже отправленного продления до освобождения.
    try { await renewalRequest } catch { /* Ошибка продления не мешает уходу. */ }
    if (answer === 'release') {
      try { await releaseForm(route.params.id) }
      catch (error) { if (!error.handled) await leaveDialog.value.ask({ title: 'Не удалось освободить форму', message: error.message, confirmText: 'Продолжить', cancelText: 'Продолжить' }) }
    }
  }
  stopTimer()
  return true
}
onBeforeRouteLeave(confirmLeave)
onBeforeRouteUpdate((to, from) => to.params.id !== from.params.id ? confirmLeave() : true)
async function leftCoauthors() {
  coauthorsOpen.value = false; lockState.value = 'idle'; stopTimer(); leaving = true
  await router.push('/my/forms')
}
async function forceRelease() {
  if (!await lockDialog.value.ask({ title: text.forceButton, message: text.force(currentLock.value?.locked_by?.name), confirmText: text.release })) return
  try { await forceReleaseForm(route.params.id); await loadForm(route.params.id) }
  catch (error) { if (!error.handled) showMessage(error.message) }
}
async function reloadFresh() {
  if (!await lockDialog.value.ask({ title: text.reload, message: text.reloadConfirm, confirmText: text.reload })) return
  await loadForm(route.params.id)
}

function showMessage(message) {
  messageDialog.value.show(message)
}

function libraryError(error) {
  if (error.status === 401) router.replace({ path: '/login', query: { redirect: route.fullPath } })
}
function librarySaved(result) {
  libraryBlock.value = null
  messageDialog.value.show(['Блок сохранён в библиотеку', ...(result.warnings || [])], 'Библиотека блоков')
}
function addFromLibrary(block) {
  if (busy.value || readOnly.value || lockBlocked.value) return
  try {
    const added = insertLibraryBlock(block, form.value.blocks)
    form.value.blocks = addBlock(form.value.blocks, added)
    saved.value = false
    libraryPickerOpen.value = false
    messageDialog.value.show('Блок добавлен в форму. Не забудьте сохранить форму', 'Библиотека блоков')
  } catch (error) { showMessage(error.message) }
}

function handleError(error, savingError = false) {
  if (error.handled) return
  if (lockConflict(error)) { lost(error); showMessage(`Форму сейчас редактирует ${error.body.locked_by.name}`); return }
  if (savingError) {
    const detail = error.detail ?? error.message
    collapsed.value = expandForErrors(collapsed.value, detail)
    messageDialog.value.show(detail, 'Не удалось сохранить форму')
  } else errorMessage.value = error.message
  errorStatus.value = error.status
  if (error.status === 401) router.replace({ path: '/login', query: { redirect: route.fullPath } })
  if (error.status === 409 && form.value) form.value.is_published = true
}

async function loadForm(id) {
  const current = ++generation
  stopTimer(); renewing = false; lockState.value = 'idle'; currentLock.value = null; stale.value = false
  copiedLink.value = false; loading.value = true; errorMessage.value = ''; errorStatus.value = null
  saved.value = false; form.value = null; metadata.value = null; libraryBlock.value = null; libraryPickerOpen.value = false
  collapsed.value = new Set()
  const valid = () => active && current === generation && route.params.id === id
  try {
    const initial = await getForm(id)
    if (!valid()) return
    metadata.value = initial
    if (initial.is_published) {
      form.value = initial; snapshot.value = formSnapshot(initial); return
    }
    await nextTick()
    if (!wasEditConfirmed(sessionStorage, id)) {
      const collaborators = await getCoauthors(id)
      if (!valid()) return
      // Без соавторов занимаем форму автоматически, не запоминая подтверждение.
      if (needsEditConfirmation(collaborators)) {
        const accepted = await lockDialog.value.ask({ title: text.startButton, message: text.start, confirmText: text.startButton, cancelText: text.list })
        if (!valid()) return
        if (!accepted) { leaving = true; await router.replace(listPath.value); return }
        confirmEdit(sessionStorage, id)
      }
    }
    lockState.value = 'acquiring'
    try { currentLock.value = await acquireForm(id) }
    catch (error) {
      if (!valid()) return
      if (lockConflict(error)) { lost(error); return }
      if (error.status === 409) { await loadForm(id); return }
      throw error
    }
    if (!valid()) return
    lockState.value = 'owned'
    const result = await getForm(id)
    if (!valid()) return
    form.value = prepareFormForEditor(result); metadata.value = result
    snapshot.value = formSnapshot(form.value)
    if (result.is_published) lockState.value = 'idle'
    else if (result.lock?.locked_by && !result.lock.is_mine) lost({ body: result.lock })
    else startTimer()
  } catch (error) { if (valid()) handleError(error) }
  finally { if (valid()) loading.value = false }
}

async function deleteBlock(index) {
  if (saving.value || form.value.is_published || form.value.blocks.length === 1) return
  const block = form.value.blocks[index]
  const places = deletionReferences(form.value.blocks, block.questions.map(question => question.key), null, index)
  if (places.length) {
    showMessage(['Нельзя удалить блок. Сначала удалите ссылки:', ...places])
    return
  }
  if (block.questions.length && !await deleteDialog.value.ask({ title: 'Удалить блок?',
    message: `Будут удалены блок и вопросы в нём (${block.questions.length}). Продолжить?`,
    confirmText: 'Удалить блок' })) return
  const currentIndex = form.value.blocks.findIndex(item => item.key === block.key)
  form.value.blocks = removeBlock(form.value.blocks, currentIndex)
}

function applyMove(blocks) {
  const errors = referenceErrors(blocks)
  if (errors.length) {
    showMessage(['Нельзя переместить. Сначала измените условия:', ...errors])
    return
  }
  errorMessage.value = ''
  form.value.blocks = blocks
}

async function save() {
  if (busy.value || readOnly.value || lockBlocked.value) return
  saving.value = true
  saved.value = false
  errorMessage.value = ''
  errorStatus.value = null
  const id = route.params.id
  try {
    // Снимок всего ответа GET сохраняет настройки и остальные блоки, если они созданы через API.
    const result = await saveForm(id, formSavePayload(toRaw(form.value)))
    if (route.params.id === id) {
      collapsed.value = remapCollapsed(collapsed.value, form.value.blocks, result.blocks)
      form.value = result
      snapshot.value = formSnapshot(form.value)
      saved.value = true
    }
  } catch (error) {
    if (route.params.id === id) handleError(error, true)
  } finally {
    saving.value = false
  }
}

async function publish() {
  if (busy.value || readOnly.value || lockBlocked.value) return
  if (dirty.value) { showMessage('Сначала сохраните изменения'); return }
  const id = route.params.id
  publishing.value = true
  try {
    if (!await publishDialog.value.ask({ title: 'Опубликовать форму?',
      message: 'После публикации форму нельзя редактировать. Для изменений нужно создать копию. Опубликовать?',
      confirmText: 'Опубликовать', busyMessage: `${moderationText.waiting} ${moderationText.duration}` })) return
    const result = await publishForm(id)
    publishDialog.value.complete()
    if (route.params.id === id) {
      stopTimer(); lockState.value = 'idle'
      Object.assign(form.value, result)
      saved.value = false
      // В черновике могли показываться ещё не сохранённые значения по умолчанию.
      // В режиме просмотра показываем только опубликованные данные сервера.
      try {
        const published = await getForm(id)
        if (route.params.id === id) form.value = published
      } catch (error) {
        if (route.params.id === id) messageDialog.value.show(error.detail ?? error.message, 'Форма опубликована, но не удалось обновить просмотр')
      }
    }
  } catch (error) {
    if (route.params.id === id) {
      publishDialog.value.complete()
      if (error.handled) return
      if (lockConflict(error)) { lost(error); showMessage(`Форму сейчас редактирует ${error.body.locked_by.name}`); return }
      const message = publicationError(error)
      collapsed.value = expandForErrors(collapsed.value, message.lines)
      messageDialog.value.show(message.lines, message.title)
      if (error.status === 409) await loadForm(id)
      if (error.status === 401) router.replace({ path: '/login', query: { redirect: route.fullPath } })
    }
  } finally { publishDialog.value?.complete(); publishing.value = false }
}

async function createCopy() {
  if (busy.value) return
  copying.value = true
  try {
    const result = await copyForm(form.value.id)
    await router.push(`/forms/${result.id}/edit`)
  } catch (error) { showMessage(error.detail ?? error.message) }
  finally { copying.value = false }
}

async function copyLink() {
  copiedLink.value = await copyParticipantLink(publicLink.value, navigator.clipboard)
  if (!copiedLink.value) showMessage(['Скопируйте ссылку вручную:', publicLink.value])
  clearTimeout(copyNoticeTimer)
  copyNoticeTimer = setTimeout(() => { copiedLink.value = false }, 3000)
}

const aiNoticeStore = useAiNoticeStore()
const aiNotice = ref(null)
watch(() => route.params.id, id => { aiNotice.value = aiNoticeStore.take(id); loadForm(id) }, { immediate: true })
</script>

<template>
  <NoAccessPage v-if="errorStatus === 403" />
  <NotFoundPage v-else-if="errorStatus === 404" />
  <section v-else>
    <p v-if="loading" role="status">Загрузка…</p>
    <template v-else>
      <h1>{{ form?.is_test ? 'Конструктор теста' : 'Конструктор опроса' }}</h1>
      <div v-if="aiNotice" role="status">
        <div class="message-heading"><p>{{ aiText.created }}</p><button type="button" :aria-label="aiText.close" @click="aiNotice = null">×</button></div>
        <ul v-if="aiNotice.warnings.length"><li v-for="(warning, index) in aiNotice.warnings" :key="index">{{ warning }}</li></ul>
      </div>
      <p v-if="hasAiUnchecked(form)" role="status">{{ moderationText.banner }}</p>
      <p v-if="errorMessage" role="alert" class="error">{{ errorMessage }}</p>
      <div v-if="!form && lockState === 'occupied'"><p>{{ text.occupied(currentLock) }}</p>
        <RouterLink :to="listPath">{{ text.list }}</RouterLink>
        <button v-if="['owner','admin'].includes(metadata?.my_role)" @click="forceRelease">{{ text.forceButton }}</button></div>
      <button v-else-if="!form" @click="loadForm(route.params.id)">Повторить</button>
      <template v-if="form">
        <div v-if="lockState === 'lost'" class="error" role="alert"><p>{{ text.lost(currentLock) }}</p><button @click="renew(true)">{{ text.reacquire }}</button></div>
        <p v-if="lockState === 'offline'" role="alert">{{ text.network }}</p>
        <div v-if="stale"><p>{{ text.stale }}</p><button @click="reloadFresh">{{ text.reload }}</button></div>
        <div v-if="readOnly">
          <p role="status">Форма опубликована и не редактируется</p>
          <div class="actions"><a :href="publicLink">{{ publicLink }}</a><button type="button" @click="copyLink">Копировать</button>
            <span v-if="copiedLink" role="status">Скопировано</span>
            <button type="button" :disabled="busy" v-if="!isAdmin(auth.user)" @click="createCopy">Создать копию для редактирования</button>
          </div>
        </div>
        <form novalidate @submit.prevent="save">
          <div class="editor-toolbar">
            <p v-if="isAdmin(auth.user) && !readOnly" class="blocked-banner">Вы редактируете чужой черновик: вы вошли как администратор</p>
            <p v-if="form.is_blocked" class="blocked-banner" role="alert">Форма заблокирована администратором: {{ form.block_reason }}</p>
            <div class="field"><label for="form-title">Название</label><input id="form-title" v-model="form.title" :disabled="busy || readOnly"></div>
            <button v-if="!readOnly" :disabled="busy || lockBlocked">{{ saving ? 'Сохраняем…' : 'Сохранить' }}</button>
            <button v-if="!readOnly" type="button" :disabled="busy || lockBlocked" v-show="!isAdmin(auth.user)" @click="publish">{{ publishing ? 'Публикуем…' : 'Опубликовать' }}</button>
            <button type="button" @click="coauthorsOpen = true">{{ text.coauthors }}</button>
            <button type="button" :disabled="busy" @click="previewOpen = true">Предпросмотр</button>
            <RouterLink v-if="form.is_published" :to="`/forms/${form.id}/stats`">Статистика</RouterLink>
            <span v-if="dirty" role="status">Есть несохранённые изменения</span>
            <span v-else-if="saved && !readOnly" role="status">Сохранено</span>
            <RouterLink :to="isAdmin(auth.user) ? '/admin/forms' : '/my/forms'">К списку</RouterLink>
          </div>
          <div class="actions collapse-actions">
            <button type="button" @click="collapsed = collapseAllSections(form)">Свернуть всё</button>
            <button type="button" @click="collapsed = new Set()">Развернуть всё</button>
          </div>
          <fieldset :disabled="busy">
            <FormSettings :read-only="readOnly" :form="form" :collapsed="collapsed.has(settingsSection)" @toggle="collapsed = toggleCollapsed(collapsed, settingsSection)" />
            <BlockEditor v-for="(block, index) in form.blocks" :key="block.key" :blocks="form.blocks" :index="index"
              :admin="isAdmin(auth.user)" :numbers="numbers[index]" :is-test="form.is_test" :disabled="busy" :read-only="readOnly"
              :collapsed="collapsed" @toggle="collapsed = toggleCollapsed(collapsed, $event)"
              @error="showMessage"
              @save-library="libraryBlock = block"
              @remove="deleteBlock(index)" @move="applyMove(moveBlock(form.blocks, index, $event))"
              @move-question="(questionIndex, direction) => applyMove(moveQuestion(form.blocks, index, questionIndex, direction))" />
            <button v-if="!readOnly" type="button" @click="form.blocks = addBlock(form.blocks, newBlock())">Добавить блок</button>
            <button v-if="!readOnly" type="button" v-show="!isAdmin(auth.user)" @click="libraryPickerOpen = true">Добавить из библиотеки</button>
            <GradingScaleEditor v-if="form.is_test" :read-only="readOnly" :scale="form.grading_scale" :collapsed="collapsed.has(gradingSection)" @toggle="collapsed = toggleCollapsed(collapsed, gradingSection)" />
            <p v-if="form.is_test" class="total-points">Всего баллов: {{ totalPoints(form) }}</p>
          </fieldset>
        </form>
      </template>
    </template>
  </section>
  <ConfirmDialog ref="lockDialog" />
  <LockExitDialog ref="exitDialog" />
  <CoauthorsDialog v-if="coauthorsOpen && form" :form-id="form.id" :role="form.my_role" @close="coauthorsOpen = false" @left="leftCoauthors" />
  <ConfirmDialog ref="leaveDialog" />
  <ConfirmDialog ref="deleteDialog" />
  <MessageDialog ref="messageDialog" />
  <ConfirmDialog ref="publishDialog" />
  <FormPreview v-if="previewOpen && form" :form="form" @close="previewOpen = false" />
  <LibraryMetadataDialog v-if="libraryBlock && form && !readOnly" :block="libraryBlock" :is-test="form.is_test" @close="libraryBlock = null" @saved="librarySaved" @error="libraryError" />
  <LibraryPickerDialog v-if="libraryPickerOpen && form && !readOnly" :is-test="form.is_test" @close="libraryPickerOpen = false" @selected="addFromLibrary" @error="libraryError" />
</template>
