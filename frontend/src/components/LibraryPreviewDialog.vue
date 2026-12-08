<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { getLibraryBlock } from '../api/library.js'
import { libraryPreviewForm } from '../utils/library.js'
import FormPreview from './FormPreview.vue'
import MessageDialog from './MessageDialog.vue'

const props = defineProps({ item: { type: Object, required: true }, selecting: Boolean })
const emit = defineEmits(['close', 'selected', 'unavailable', 'error'])
const dialog = ref(null), message = ref(null), details = ref(null), form = ref(null)
const loading = ref(false), unavailable = ref(false)
let active = true
async function load() {
  if (loading.value) return
  loading.value = true
  try {
    const result = await getLibraryBlock(props.item.id)
    if (!active) return
    form.value = libraryPreviewForm(result)
    details.value = result
    dialog.value.close()
  } catch (error) {
    if (!active || error.handled) return
    unavailable.value = [403, 404].includes(error.status)
    message.value.show(unavailable.value ? 'Блок недоступен или удалён' : error.detail ?? error.message)
    if (unavailable.value) emit('unavailable')
    emit('error', error)
  } finally { loading.value = false }
}
onMounted(async () => {
  await nextTick()
  if (!active) return
  dialog.value.showModal()
  load()
})
onBeforeUnmount(() => { active = false; dialog.value?.close() })
</script>

<template>
  <FormPreview v-if="form" :form="form" block-preview @close="emit('close')">
    <template #actions>
      <button v-if="selecting" type="button" @click="emit('selected', details)">Добавить в форму</button>
    </template>
  </FormPreview>
  <dialog ref="dialog" aria-label="Просмотр блока" @cancel.stop.prevent="emit('close')">
    <h2>{{ item.title }}</h2>
    <p role="status">{{ loading ? 'Загрузка блока…' : unavailable ? 'Блок недоступен или удалён' : 'Не удалось загрузить блок' }}</p>
    <button v-if="!loading && !unavailable" type="button" @click="load">Повторить</button>
    <button type="button" @click="emit('close')">Закрыть</button>
  </dialog>
  <MessageDialog ref="message" @cancel.stop />
</template>
