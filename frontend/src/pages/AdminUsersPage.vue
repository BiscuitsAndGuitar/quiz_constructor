<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { listUsers, blockUser, unblockUser, deleteUser } from '../api/admin.js'
import { userListParams, userListQuery, pagination, roleLabel, roleLabels, userState, protectionReason } from '../utils/admin.js'
import AdminUserDialog from '../components/AdminUserDialog.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import MessageDialog from '../components/MessageDialog.vue'
const route = useRoute(), router = useRouter(), auth = useAuthStore()
const items = ref([]), total = ref(0), loading = ref(false), failed = ref(false), busy = ref(false)
const search = ref(''), edited = ref(null), confirm = ref(null), messages = ref(null), notice = ref('')
const params = computed(() => userListParams(route.query))
const pages = computed(() => pagination(total.value, params.value.offset))
let timer, requestNumber = 0
function updateFilters(changes) {
  clearTimeout(timer)
  void router.replace({ path: '/admin/users', query: userListQuery({ ...params.value, query: search.value, offset: 0, ...changes }) })
}
function queueSearch() {
  clearTimeout(timer)
  timer = setTimeout(() => updateFilters({ query: search.value }), 300)
}
function go(offset) { updateFilters({ offset }) }
async function load() {
  const number = ++requestNumber
  loading.value = true; failed.value = false
  try {
    const result = await listUsers(params.value)
    // Старый ответ поиска не должен заменять результаты нового фильтра.
    if (number !== requestNumber) return
    const last = pagination(result.total, params.value.offset).lastOffset
    if (params.value.offset > last) { go(last); return }
    items.value = result.items; total.value = result.total
  } catch (error) {
    if (number !== requestNumber) return
    failed.value = true
    showError(error)
  } finally { if (number === requestNumber) loading.value = false }
}
watch(() => route.query, () => { search.value = params.value.query || ''; clearTimeout(timer); void load() }, { immediate: true })
onBeforeUnmount(() => { clearTimeout(timer); requestNumber++ })
function showError(error) {
  if (error.handled) return
  if (error.status === 401) void router.replace({ path: '/login', query: { redirect: route.fullPath } })
  else messages.value?.show(error.detail || error.message)
}
async function saved() {
  const mode = edited.value.mode
  edited.value = null
  notice.value = mode === 'password' ? 'Пароль изменён. Сообщите пароль пользователю' : 'Изменения сохранены'
  await load()
}
async function act(user, action) {
  if (busy.value) return
  const options = action === 'delete'
    ? { title: 'Удалить пользователя?', message: 'Пользователь будет обезличен, его черновики и блоки библиотеки удалятся, опубликованные формы останутся. Действие необратимо', confirmText: 'Удалить' }
    : action === 'block'
      ? { title: 'Заблокировать пользователя?', message: 'Пользователь не сможет войти, прежний токен перестанет работать. Его данные и формы сохранятся.', confirmText: 'Заблокировать' }
      : { title: 'Разблокировать пользователя?', message: 'Пользователь снова сможет войти и пользоваться своим аккаунтом.', confirmText: 'Разблокировать' }
  busy.value = true; notice.value = ''
  try {
    if (!await confirm.value.ask({ ...options, message: `${user.name} (${user.email}). ${options.message}` })) return
    await ({ block: blockUser, unblock: unblockUser, delete: deleteUser })[action](user.id)
    notice.value = 'Изменения сохранены'
    await load()
  } catch (error) { showError(error) }
  finally { busy.value = false }
}
function formatDate(value) { return new Date(value.endsWith('Z') ? value : `${value}Z`).toLocaleString('ru-RU') }
</script>
<template>
  <h2>Пользователи</h2>
  <p v-if="notice" role="status">{{ notice }}</p>
  <button :disabled="busy" @click="edited = { mode: 'create', user: null }">Создать пользователя</button>
  <div class="filters">
    <label>Поиск по имени или email<input v-model="search" type="search" :disabled="busy" @input="queueSearch"></label>
    <label>Роль<select :value="params.role || ''" :disabled="busy" @change="updateFilters({ role: $event.target.value })"><option value="">Все роли</option><option v-for="(label, role) in roleLabels" :key="role" :value="role">{{ label }}</option></select></label>
    <label>Состояние<select :value="params.is_blocked === undefined ? '' : String(params.is_blocked)" :disabled="busy" @change="updateFilters({ is_blocked: $event.target.value })"><option value="">Все состояния</option><option value="false">Активен</option><option value="true">Заблокирован</option></select></label>
    <label><input type="checkbox" :checked="!!params.include_deleted" :disabled="busy" @change="updateFilters({ include_deleted: $event.target.checked })"> Показывать удалённых</label>
  </div>
  <p v-if="loading">Загрузка…</p>
  <button v-else-if="failed" @click="load">Повторить</button>
  <template v-else>
    <p v-if="!items.length">Пользователи не найдены</p>
    <div v-else class="table-scroll"><table>
      <thead><tr><th>Имя</th><th>Email</th><th>Роль</th><th>Состояние</th><th>Форм</th><th>Попыток</th><th>Дата регистрации</th><th>Действия</th></tr></thead>
      <tbody><tr v-for="user in items" :key="user.id">
        <td>{{ user.name }}</td><td>{{ user.email }}</td><td>{{ roleLabel(user.role) }}</td><td>{{ userState(user) }}</td>
        <td>{{ user.forms_count }}</td><td>{{ user.attempts_count }}</td><td>{{ formatDate(user.created_at) }}</td>
        <td><div v-if="!user.is_deleted" class="actions">
          <button :disabled="busy || !!protectionReason(user, auth.user?.id)" :title="protectionReason(user, auth.user?.id)" @click="act(user, user.is_blocked ? 'unblock' : 'block')">{{ user.is_blocked ? 'Разблокировать' : 'Заблокировать' }}</button>
          <RouterLink :to="`/admin/forms?author_id=${user.id}`">Формы пользователя</RouterLink>
          <RouterLink :to="`/admin/library?owner_id=${user.id}`">Блоки библиотеки</RouterLink>
          <button :disabled="busy || user.is_admin" :title="user.is_admin ? 'Роль администратора менять нельзя' : ''" @click="edited = { mode: 'role', user }">Сменить роль</button>
          <button :disabled="busy" @click="edited = { mode: 'password', user }">Сбросить пароль</button>
          <button :disabled="busy || !!protectionReason(user, auth.user?.id)" :title="protectionReason(user, auth.user?.id)" @click="act(user, 'delete')">Удалить</button>
        </div></td>
      </tr></tbody>
    </table></div>
    <div class="actions"><button :disabled="busy || !pages.hasPrevious" @click="go(pages.previous)">Назад</button>
      <span>Страница {{ pages.page }} из {{ pages.pages }} · Всего: {{ total }}</span>
      <button :disabled="busy || !pages.hasNext" @click="go(pages.next)">Вперёд</button></div>
  </template>
  <AdminUserDialog v-if="edited" :mode="edited.mode" :user="edited.user" @close="edited = null" @saved="saved" @error="showError" />
  <ConfirmDialog ref="confirm" /><MessageDialog ref="messages" />
</template>
