<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { changePassword } from '../api/auth.js'
import { passwordError } from '../utils/password.js'
import MessageDialog from '../components/MessageDialog.vue'
const auth = useAuthStore(), router = useRouter()
const form = reactive({ old_password: '', new_password: '', repeat: '' })
const errors = ref({}), busy = ref(false), success = ref(''), messages = ref(null)
async function submit() {
  if (busy.value) return
  errors.value = {}; success.value = ''
  if (!form.old_password) errors.value.old_password = 'Укажите текущий пароль'
  const problem = passwordError(form.new_password)
  if (problem) errors.value.new_password = problem
  if (form.new_password !== form.repeat) errors.value.repeat = 'Пароли не совпадают'
  if (Object.keys(errors.value).length) return
  busy.value = true
  try {
    await changePassword({ old_password: form.old_password, new_password: form.new_password }, auth.token)
    Object.assign(form, { old_password: '', new_password: '', repeat: '' })
    success.value = 'Пароль изменён'
  } catch (error) {
    if (error.handled) return
    if (error.status === 401) {
      auth.logout()
      await router.replace({ path: '/login', query: { redirect: '/account/password' } })
    } else if (error.status === 422) {
      errors.value[error.message.toLowerCase().includes('текущ') ? 'old_password' : 'new_password'] = error.message
    } else messages.value?.show(error.detail || error.message)
  } finally { busy.value = false }
}
</script>
<template>
  <section class="auth-page"><h1>Смена пароля</h1>
    <form novalidate @submit.prevent="submit">
      <div class="field"><label for="old-password">Текущий пароль</label>
        <input id="old-password" v-model="form.old_password" type="password" autocomplete="current-password" :disabled="busy">
        <p v-if="errors.old_password" class="error" role="alert">{{ errors.old_password }}</p></div>
      <div class="field"><label for="new-password">Новый пароль</label>
        <input id="new-password" v-model="form.new_password" type="password" autocomplete="new-password" :disabled="busy">
        <p class="hint">Не менее 8 символов и не более 72 байт в UTF-8.</p>
        <p v-if="errors.new_password" class="error" role="alert">{{ errors.new_password }}</p></div>
      <div class="field"><label for="repeat-password">Повтор нового пароля</label>
        <input id="repeat-password" v-model="form.repeat" type="password" autocomplete="new-password" :disabled="busy">
        <p v-if="errors.repeat" class="error" role="alert">{{ errors.repeat }}</p></div>
      <p v-if="success" role="status">{{ success }}</p>
      <button :disabled="busy">{{ busy ? 'Сохраняем…' : 'Сменить пароль' }}</button>
    </form>
  </section><MessageDialog ref="messages" />
</template>
