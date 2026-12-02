<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { previewForm } from '../utils/participant.js'
import AttemptFlow from './AttemptFlow.vue'
const props = defineProps({ form: { type: Object, required: true }, blockPreview: Boolean })
const emit = defineEmits(['close'])
const form = props.blockPreview ? props.form : previewForm(props.form)
const closeText = props.blockPreview ? 'Закрыть' : 'Закрыть предпросмотр'
const state = ref({ form, answers: {}, pageKey: null, position: 0 })
const dialog = ref(null), flow = ref(null), ended = ref(false), message = ref(''), run = ref(0)
let closed = false
let previousOverflow
onMounted(() => {
  previousOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  dialog.value.showModal()
})
onBeforeUnmount(() => {
  closed = true
  document.body.style.overflow = previousOverflow
  dialog.value?.close()
})
async function finish() {
  const result = await flow.value.prepareFinish()
  if (!result || closed) return
  message.value = result.rule?.message || form.completion_message || 'Спасибо за участие!'
  ended.value = true
}
function restart() {
  state.value = { form, answers: {}, pageKey: null, position: 0 }
  run.value++
  ended.value = false
}
</script>
<template>
  <Teleport to="body">
    <dialog ref="dialog" class="preview-dialog" :aria-label="blockPreview ? 'Просмотр блока' : 'Предпросмотр формы'" @cancel.stop.prevent="emit('close')">
      <div class="preview-toolbar"><strong>{{ blockPreview ? 'Просмотр блока: ответы не сохраняются' : 'Предпросмотр: ответы не сохраняются' }}</strong><slot name="actions" /><button type="button" @click="emit('close')">{{ closeText }}</button></div>
      <div class="preview-content">
        <template v-if="ended">
          <h1>{{ blockPreview ? 'Конец просмотра' : 'Конец предпросмотра' }}</h1><p v-if="!blockPreview && !form.is_test" class="plain-text">{{ message }}</p>
          <div class="actions"><button type="button" @click="restart">Пройти заново</button><button type="button" @click="emit('close')">{{ closeText }}</button></div>
        </template>
        <template v-else><h1>{{ form.title }}</h1><AttemptFlow :key="run" ref="flow" :state="state" :skip-unanswered-confirmation="blockPreview" @finish="finish" /></template>
      </div>
    </dialog>
  </Teleport>
</template>
