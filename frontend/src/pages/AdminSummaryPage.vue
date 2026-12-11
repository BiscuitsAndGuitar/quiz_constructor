<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { moderationText } from '../utils/ai.js'
import { getSummary } from '../api/admin.js'
import MessageDialog from '../components/MessageDialog.vue'
const router = useRouter()
const data = ref(null), loading = ref(false), messages = ref(null)
async function load() {
  if (loading.value) return
  loading.value = true
  try { data.value = await getSummary() }
  catch (error) {
    if (error.handled) return
    if (error.status === 401) void router.replace({ path: '/login', query: { redirect: '/admin' } })
    else messages.value?.show(error.detail || error.message)
  }
  finally { loading.value = false }
}
onMounted(load)
</script>
<template>
  <h2>Сводка</h2>
  <p v-if="loading">Загрузка…</p>
  <button v-else-if="!data" @click="load">Повторить</button>
  <div v-else class="admin-summary">
    <section><h3>Пользователи</h3><dl>
      <dt>Участники</dt><dd>{{ data.users.participants }}</dd>
      <dt>Составители</dt><dd>{{ data.users.authors }}</dd>
      <dt>Администраторы</dt><dd>{{ data.users.admins }}</dd>
      <dt>Заблокированные</dt><dd><RouterLink to="/admin/users?is_blocked=true">{{ data.users.blocked }}</RouterLink></dd>
      <dt>Удалённые</dt><dd>{{ data.users.deleted }}</dd>
    </dl></section>
    <section><h3>Формы</h3><dl>
      <dt>Опросы</dt><dd>{{ data.forms.surveys }}</dd><dt>Тесты</dt><dd>{{ data.forms.tests }}</dd>
      <dt>Черновики</dt><dd>{{ data.forms.drafts }}</dd><dt>Опубликованные</dt><dd>{{ data.forms.published }}</dd>
      <dt>Заблокированные</dt><dd>{{ data.forms.blocked }}</dd>
      <dt>{{ moderationText.summary }}</dt><dd><RouterLink to="/admin/forms?is_ai_unchecked=true">{{ data.forms.ai_unchecked }}</RouterLink></dd>
    </dl></section>
    <section><h3>Попытки</h3><dl>
      <dt>Всего</dt><dd>{{ data.attempts.total }}</dd><dt>Завершённые</dt><dd>{{ data.attempts.finished }}</dd>
      <dt>Начатые за последние 7 суток</dt><dd>{{ data.attempts.last_7_days }}</dd>
    </dl></section>
    <section><h3>Блоки библиотеки</h3><p>{{ data.library_blocks }}</p></section>
  </div>
  <MessageDialog ref="messages" />
</template>
