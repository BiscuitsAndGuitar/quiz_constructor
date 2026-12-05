<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { createUser, changeUserRole, resetUserPassword } from '../api/admin.js'
import { roleLabels } from '../utils/admin.js'
import { passwordError } from '../utils/password.js'
const props = defineProps({ mode: { type: String, required: true }, user: { type: Object, default: null } })
const emit = defineEmits(['close', 'saved', 'error'])
const dialog = ref(null), busy = ref(false), errors = ref({})
const form = reactive({ name: '', email: '', password: '', role: props.user?.role || 'participant' })
const title = computed(() => ({ create: 'Создать пользователя', role: 'Сменить роль', password: 'Сбросить пароль' })[props.mode])
onMounted(() => dialog.value.showModal())
function close() {
  if (busy.value) return
  form.password = ''
  emit('close')
}
async function submit() {
  if (busy.value) return
  errors.value = {}
  if (props.mode === 'create') {
    const name = form.name.trim()
    if (!name || [...name].length > 100) errors.value.name = 'Имя должно содержать от 1 до 100 символов'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) errors.value.email = 'Укажите корректный email'
  }
  if (props.mode !== 'role') {
    const error = passwordError(form.password)
    if (error) errors.value.password = error
  }
  if (Object.keys(errors.value).length) return
  busy.value = true
  try {
    if (props.mode === 'create') await createUser({ name: form.name.trim(), email: form.email.trim().toLowerCase(), password: form.password, role: form.role })
    else if (props.mode === 'role') await changeUserRole(props.user.id, form.role)
    else await resetUserPassword(props.user.id, form.password)
    form.password = ''
    emit('saved')
  } catch (error) {
    if (error.handled) return
    const text = error.message
    if (props.mode === 'create' && (error.status === 409 || (error.status === 422 && text.toLowerCase().includes('email')))) errors.value.email = text
    else if (error.status === 422 && text.toLowerCase().includes('парол')) errors.value.password = text
    else if (error.status === 422 && text.startsWith('Имя')) errors.value.name = text
    else if (error.status === 422 && text.toLowerCase().includes('роль')) errors.value.role = text
    else emit('error', error)
  } finally { busy.value = false }
}
</script>
<template>
  <dialog ref="dialog" :aria-label="title" @cancel.prevent="close">
    <div class="message-heading"><h2>{{ title }}</h2><button type="button" :disabled="busy" aria-label="Закрыть" @click="close">×</button></div>
    <p v-if="user">{{ user.name }} ({{ user.email }})</p>
    <form novalidate @submit.prevent="submit">
      <template v-if="mode === 'create'">
        <div class="field"><label for="admin-user-name">Имя</label><input id="admin-user-name" v-model="form.name" :disabled="busy" autocomplete="off" autofocus>
          <p v-if="errors.name" class="error" role="alert">{{ errors.name }}</p></div>
        <div class="field"><label for="admin-user-email">Email</label><input id="admin-user-email" v-model="form.email" type="email" :disabled="busy" autocomplete="off">
          <p v-if="errors.email" class="error" role="alert">{{ errors.email }}</p></div>
      </template>
      <div v-if="mode !== 'role'" class="field"><label for="admin-user-password">{{ mode === 'create' ? 'Пароль' : 'Новый пароль' }}</label>
        <input id="admin-user-password" v-model="form.password" type="password" autocomplete="new-password" :disabled="busy">
        <p class="hint">Не менее 8 символов. Допустимо примерно до 36 русских букв или 72 латинских символов.</p>
        <p>Сообщите пароль пользователю</p>
        <p v-if="errors.password" class="error" role="alert">{{ errors.password }}</p></div>
      <div v-if="mode !== 'password'" class="field"><label for="admin-user-role">Роль</label>
        <select id="admin-user-role" v-model="form.role" :disabled="busy">
          <option v-for="role in (mode === 'create' ? ['participant', 'author', 'admin'] : ['participant', 'author'])" :key="role" :value="role">{{ roleLabels[role] }}</option>
        </select>
        <p v-if="mode === 'role' && user.role === 'author' && user.forms_count" class="hint">Сначала передайте или удалите его формы</p>
        <p v-if="errors.role" class="error" role="alert">{{ errors.role }}</p></div>
      <div class="actions"><button type="button" :disabled="busy" @click="close">Отмена</button><button :disabled="busy">{{ busy ? 'Сохраняем…' : mode === 'create' ? 'Создать' : 'Сохранить' }}</button></div>
    </form>
  </dialog>
</template>
