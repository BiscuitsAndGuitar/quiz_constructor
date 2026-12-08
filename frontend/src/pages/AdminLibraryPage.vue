<script setup>
import { ref } from 'vue'
import { listAdminLibrary, makeLibraryPrivate, deleteAdminLibrary } from '../api/admin.js'
import { libraryActions, adminDate } from '../utils/admin.js'
import AdminList from '../components/AdminList.vue'
import LibraryPreviewDialog from '../components/LibraryPreviewDialog.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
const list = ref(null), confirm = ref(null), preview = ref(null), busy = ref(false), notice = ref('')
async function act(block, remove) {
  if (busy.value) return
  busy.value = true
  try {
    if (!await confirm.value.ask({ title: remove ? 'Удалить блок?' : 'Сделать блок приватным?', message: `${block.title}. ${remove ? 'Блок и его образец будут удалены из библиотеки.' : 'Блок перестанет быть доступен другим составителям.'} Формы, куда блок уже вставлен, не изменятся.`, confirmText: remove ? 'Удалить' : 'Сделать приватным' })) return
    await (remove ? deleteAdminLibrary : makeLibraryPrivate)(block.id)
    notice.value = 'Изменения сохранены'; await list.value.load()
  } catch (error) { list.value?.showError(error) }
  finally { busy.value = false }
}
</script>
<template>
  <h2>Библиотека</h2><p v-if="notice" role="status">{{ notice }}</p>
  <AdminList ref="list" kind="library" :fetch-items="listAdminLibrary" :busy="busy">
    <template #filters="{ params, update }">
      <label>Тип<select :value="params.is_test === undefined ? '' : String(params.is_test)" :disabled="busy" @change="update({ is_test: $event.target.value })"><option value="">Все</option><option value="false">Опросы</option><option value="true">Тесты</option></select></label>
      <label>Публичность<select :value="params.is_public === undefined ? '' : String(params.is_public)" :disabled="busy" @change="update({ is_public: $event.target.value })"><option value="">Все</option><option value="true">Публичные</option><option value="false">Приватные</option></select></label>
      <p v-if="params.owner_id">Владелец №{{ params.owner_id }} <button :disabled="busy" @click="update({ owner_id: '' })">Сбросить</button></p>
    </template>
    <template #default="{ items }">
      <div class="table-scroll"><table><thead><tr><th>Название</th><th>Тип</th><th>Владелец</th><th>Публичность</th><th>Теги</th><th>Вопросов</th><th>Дата</th><th>Действия</th></tr></thead>
        <tbody><tr v-for="block in items" :key="block.id">
          <td>{{ block.title }}</td><td>{{ block.is_test ? 'Тест' : 'Опрос' }}</td><td>{{ block.owner.is_deleted ? 'Удалённый пользователь' : block.owner.name }}</td><td>{{ block.is_public ? 'Публичный' : 'Приватный' }}</td><td>{{ block.tags.join(', ') }}</td><td>{{ block.questions_count }}</td><td>{{ adminDate(block.created_at) }}</td>
          <td><div class="actions"><button :disabled="busy" @click="preview = block">Просмотр</button><button v-if="libraryActions(block).makePrivate" :disabled="busy" @click="act(block, false)">Сделать приватным</button><button :disabled="busy" @click="act(block, true)">Удалить</button></div></td>
        </tr></tbody>
      </table></div>
    </template>
  </AdminList>
  <LibraryPreviewDialog v-if="preview" :item="preview" @close="preview = null" @unavailable="list.load()" />
  <ConfirmDialog ref="confirm" />
</template>
