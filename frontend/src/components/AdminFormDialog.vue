<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { listUsers, blockForm, transferForm, copyForAuthor } from '../api/admin.js'
import { pagination } from '../utils/admin.js'
import MessageDialog from './MessageDialog.vue'
const props = defineProps({ mode: String, form: Object })
const emit = defineEmits(['close', 'saved'])
const dialog = ref(null), messages = ref(null), reason = ref(''), error = ref(''), busy = ref(false)
const search = ref(''), users = ref([]), selected = ref(null), loading = ref(false), failed = ref(false), total = ref(0), offset = ref(0)
const pages = computed(() => pagination(total.value, offset.value))
const title = computed(() => ({ block: 'Заблокировать форму', transfer: 'Передать составителю', copy: 'Копия для составителя' })[props.mode])
let timer, generation = 0
async function load() {
  const current = ++generation
  loading.value = true; failed.value = false
  try {
    const data = await listUsers({ role: 'author', is_blocked: false, include_deleted: false, query: search.value.trim(), limit: 50, offset: offset.value })
    if (current !== generation) return
    users.value = data.items.filter(user => !user.is_blocked && !user.is_deleted && user.role === 'author')
    total.value = data.total
  } catch (failure) {
    if (current === generation && !failure.handled) { failed.value = true; messages.value.show(failure.detail || failure.message) }
  } finally { if (current === generation) loading.value = false }
}
function queue() {
  clearTimeout(timer); generation++; selected.value = null; loading.value = true
  timer = setTimeout(() => { offset.value = 0; load() }, 300)
}
function go(value) { offset.value = value; selected.value = null; load() }
function close() { if (!busy.value) emit('close') }
async function submit() {
  if (busy.value) return
  error.value = ''
  if (props.mode === 'block' && (!reason.value.trim() || [...reason.value.trim()].length > 1000)) { error.value = 'Укажите причину: от 1 до 1000 символов'; return }
  if (props.mode !== 'block' && !selected.value) { error.value = 'Выберите составителя'; return }
  busy.value = true
  try {
    const data = props.mode === 'block' ? await blockForm(props.form.id, reason.value.trim())
      : await (props.mode === 'transfer' ? transferForm : copyForAuthor)(props.form.id, selected.value.id)
    emit('saved', data)
  } catch (failure) { if (!failure.handled) messages.value.show(failure.detail || failure.message) }
  finally { busy.value = false }
}
onMounted(() => { dialog.value.showModal(); if (props.mode !== 'block') load() })
onBeforeUnmount(() => { clearTimeout(timer); generation++; dialog.value?.close() })
</script>
<template>
  <dialog ref="dialog" :aria-label="title" @cancel.prevent="close">
    <h2>{{ title }}: {{ form.title }}</h2>
    <form @submit.prevent="submit">
      <template v-if="mode === 'block'">
        <p>Участники не смогут открыть форму, начать или завершить попытку. Данные и статистика сохранятся.</p>
        <label>Причина<textarea v-model="reason" maxlength="1000" :disabled="busy" /></label>
        <p class="hint">{{ [...reason].length }} / 1000 · Простой текст</p>
      </template>
      <template v-else>
        <p>{{ mode === 'transfer' ? 'Форма и её статистика перейдут выбранному составителю.' : 'Будет создан новый черновик выбранного составителя. Оригинал не изменится.' }}</p>
        <label>Поиск составителя<input v-model="search" type="search" :disabled="busy" @input="queue"></label>
        <p v-if="loading">Загрузка…</p>
        <button v-else-if="failed" type="button" @click="load">Повторить</button>
        <template v-else>
          <p v-if="!users.length">Активные составители не найдены</p>
          <div v-for="user in users" :key="user.id"><label><input v-model="selected" type="radio" :value="user" :disabled="busy">{{ user.name }} · {{ user.email }}</label></div>
          <div class="actions"><button type="button" :disabled="busy || !pages.hasPrevious" @click="go(pages.previous)">Назад</button><span>{{ pages.page }} / {{ pages.pages }}</span><button type="button" :disabled="busy || !pages.hasNext" @click="go(pages.next)">Вперёд</button></div>
        </template>
      </template>
      <p v-if="error" class="error">{{ error }}</p>
      <div class="actions"><button :disabled="busy || (mode !== 'block' && (loading || !selected))">{{ busy ? 'Сохраняем…' : title }}</button><button type="button" :disabled="busy" @click="close">Отмена</button></div>
    </form>
  </dialog>
  <MessageDialog ref="messages" />
</template>
