<script setup>
import { ref } from 'vue'
import { listAdminForms, unblockForm, deleteAdminForm } from '../api/admin.js'
import { formStatus, formActions, statusFilters, selectedStatus, adminDate } from '../utils/admin.js'
import AdminList from '../components/AdminList.vue'
import AdminFormDialog from '../components/AdminFormDialog.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
const list = ref(null), confirm = ref(null), edited = ref(null), busy = ref(false), notice = ref('')
async function act(form, action) {
  if (busy.value) return
  busy.value = true
  try {
    const remove = action === 'delete'
    if (!await confirm.value.ask({ title: remove ? 'Удалить форму?' : 'Разблокировать форму?', message: `${form.title}. ${remove ? 'Будут удалены форма и все прохождения. Действие необратимо.' : 'Участники снова смогут открывать и проходить форму. Причина блокировки будет очищена.'}`, confirmText: remove ? 'Удалить' : 'Разблокировать' })) return
    await (remove ? deleteAdminForm : unblockForm)(form.id)
    notice.value = 'Изменения сохранены'; await list.value.load()
  } catch (error) { list.value?.showError(error) }
  finally { busy.value = false }
}
function saved(data) {
  notice.value = edited.value.mode === 'copy' ? `Создана копия: форма №${data.id}` : 'Изменения сохранены'
  edited.value = null; list.value.load()
}
</script>
<template>
  <h2>Формы</h2><p v-if="notice" role="status">{{ notice }}</p>
  <AdminList ref="list" kind="forms" :fetch-items="listAdminForms" :busy="busy">
    <template #filters="{ params, update }">
      <label>Тип<select :value="params.is_test === undefined ? '' : String(params.is_test)" :disabled="busy" @change="update({ is_test: $event.target.value })"><option value="">Все</option><option value="false">Опросы</option><option value="true">Тесты</option></select></label>
      <label>Статус<select :value="selectedStatus(params)" :disabled="busy" @change="update(statusFilters($event.target.value))"><option value="">Все</option><option value="draft">Черновик</option><option value="published">Опубликована</option><option value="blocked">Заблокирована</option></select></label>
      <p v-if="params.author_id">Автор №{{ params.author_id }} <button :disabled="busy" @click="update({ author_id: '' })">Сбросить</button></p>
    </template>
    <template #default="{ items }">
      <div class="table-scroll"><table><thead><tr><th>Название</th><th>Тип</th><th>Статус</th><th>Автор</th><th>Прохождений</th><th>Дата создания</th><th>Действия</th></tr></thead>
        <tbody><tr v-for="form in items" :key="form.id">
          <td>{{ form.title }}</td><td>{{ form.is_test ? 'Тест' : 'Опрос' }}</td><td :title="form.block_reason || ''">{{ formStatus(form) }}</td><td>{{ form.author.is_deleted ? 'Удалённый пользователь' : form.author.name }}</td><td>{{ form.attempts_count }}</td><td>{{ adminDate(form.created_at) }}</td>
          <td><div class="actions">
            <RouterLink :to="`/forms/${form.id}/edit`">Открыть</RouterLink><RouterLink :to="`/forms/${form.id}/stats`">Статистика</RouterLink>
            <button v-if="formActions(form).block" :disabled="busy" @click="edited = { mode: 'block', form }">Заблокировать</button>
            <button v-if="formActions(form).unblock" :disabled="busy" @click="act(form, 'unblock')">Разблокировать</button>
            <button :disabled="busy" @click="edited = { mode: 'transfer', form }">Передать составителю</button><button :disabled="busy" @click="edited = { mode: 'copy', form }">Копия для составителя</button>
            <button :disabled="busy" @click="act(form, 'delete')">Удалить</button>
          </div></td>
        </tr></tbody>
      </table></div>
    </template>
  </AdminList>
  <AdminFormDialog v-if="edited" :mode="edited.mode" :form="edited.form" @close="edited = null" @saved="saved" />
  <ConfirmDialog ref="confirm" />
</template>
