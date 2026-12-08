<script setup>
import { ref, onMounted } from 'vue'
import { listActions, getActionTypes } from '../api/admin.js'
import { journalObjects, adminDate } from '../utils/admin.js'
import AdminList from '../components/AdminList.vue'
const list = ref(null), types = ref([]), failed = ref(false)
async function loadTypes() {
  failed.value = false
  try { types.value = await getActionTypes() }
  catch (error) { if (!error.handled) { failed.value = true; list.value?.showError(error) } }
}
onMounted(loadTypes)
</script>
<template>
  <h2>Журнал</h2>
  <AdminList ref="list" kind="actions" :fetch-items="listActions">
    <template #filters="{ params, update }">
      <label>Вид действия<select :value="params.action || ''" @change="update({ action: $event.target.value })"><option value="">Все</option><option v-for="type in types" :key="type.code" :value="type.code">{{ type.name }}</option></select></label>
      <button v-if="failed" @click="loadTypes">Повторить загрузку видов действий</button>
      <label>Администратор №<input type="number" min="1" step="1" :value="params.admin_id || ''" @change="update({ admin_id: $event.target.value })"></label>
      <label>Пользователь №<input type="number" min="1" step="1" :value="params.target_user_id || ''" @change="update({ target_user_id: $event.target.value })"></label>
      <label>Форма №<input type="number" min="1" step="1" :value="params.target_form_id || ''" @change="update({ target_form_id: $event.target.value })"></label>
    </template>
    <template #default="{ items }">
      <div class="table-scroll"><table><thead><tr><th>Дата и время</th><th>Администратор</th><th>Действие</th><th>Объект</th><th>Пояснение</th></tr></thead>
        <tbody><tr v-for="row in items" :key="row.id"><td>{{ adminDate(row.created_at) }}</td><td>{{ row.admin.name }} (№{{ row.admin.id }})</td><td>{{ row.action.name }}</td><td><div v-for="object in journalObjects(row)" :key="object.label"><RouterLink v-if="object.to" :to="object.to">{{ object.label }}</RouterLink><span v-else>{{ object.label }}</span></div></td><td>{{ row.details }}</td></tr></tbody>
      </table></div>
    </template>
  </AdminList>
</template>
