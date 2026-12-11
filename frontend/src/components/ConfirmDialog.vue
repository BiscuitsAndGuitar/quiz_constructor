<script setup>
import { onBeforeUnmount, ref } from 'vue'

const dialog = ref(null)
const title = ref('')
const message = ref('')
const confirmText = ref('Продолжить')
const cancelText = ref('Отмена')
const busy = ref(false)
const busyMessage = ref('')
const confirmDisabled = ref(false)
let pending = null
let resolveAnswer = null

function ask(options) {
  if (busy.value) return Promise.resolve(false)
  if (pending) return pending
  busyMessage.value = options.busyMessage || ''
  confirmDisabled.value = !!options.confirmDisabled
  title.value = options.title
  message.value = options.message
  confirmText.value = options.confirmText || 'Продолжить'
  cancelText.value = options.cancelText || 'Отмена'
  pending = new Promise(resolve => { resolveAnswer = resolve })
  dialog.value.showModal()
  return pending
}

function finish(answer) {
  if (busy.value || (answer && confirmDisabled.value)) return
  const resolve = resolveAnswer
  resolveAnswer = null
  pending = null
  if (answer && busyMessage.value) busy.value = true
  else dialog.value?.close()
  resolve?.(answer)
}

// После подтверждения долгого действия окно остаётся открытым до ответа сервера.
function complete() { busy.value = false; finish(false) }
onBeforeUnmount(complete)
defineExpose({ ask, complete })
</script>

<template>
  <dialog ref="dialog" :aria-label="title" @cancel.prevent="finish(false)">
    <h2>{{ title }}</h2>
    <p :role="busy ? 'status' : undefined">{{ busy ? busyMessage : message }}</p>
    <div class="actions">
      <button type="button" :disabled="busy" autofocus @click="finish(false)">{{ cancelText }}</button>
      <button type="button" :disabled="busy || confirmDisabled" @click="finish(true)">{{ confirmText }}</button>
    </div>
  </dialog>
</template>
