<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { getAiLimits, generateAiForm } from '../api/ai.js'
import { aiText, promptLength, canGenerate, aiErrorText, exhaustedLimits } from '../utils/ai.js'
const props = defineProps({ limits: { type: Object, required: true } })
const emit = defineEmits(['close', 'created', 'limits'])
const auth = useAuthStore()
const dialog = ref(null), busy = ref(false), error = ref(''), fieldError = ref('')
const currentLimits = ref({ ...props.limits })
const form = reactive({ prompt: '', is_test: false, question_count: 8 })
const allowed = computed(() => canGenerate(form, currentLimits.value))
let active = true
function close() { if (!busy.value) emit('close') }
function backdrop(event) {
  if (event.target !== dialog.value) return
  const rect = dialog.value.getBoundingClientRect()
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) close()
}
function setLimits(value) { currentLimits.value = value; emit('limits', value) }
async function submit() {
  if (busy.value || !allowed.value) return
  busy.value = true; error.value = ''; fieldError.value = ''
  let result = null, refresh = false
  try {
    result = await generateAiForm({ ...form, prompt: form.prompt.trim() })
    refresh = true
  } catch (failure) {
    refresh = !!failure.status
    if (!failure.handled && active) {
      if (failure.status === 429) setLimits(exhaustedLimits(failure, currentLimits.value))
      if (failure.status === 422) fieldError.value = aiErrorText(failure)
      else error.value = aiErrorText(failure)
    }
  } finally {
    if (refresh && active && auth.token) {
      try { const limits = await getAiLimits(); if (active) setLimits(limits) }
      catch { /* Общий клиент обрабатывает 401; ошибка лимитов не скрывает результат генерации. */ }
    }
    busy.value = false
  }
  if (result && active && auth.token) emit('created', result)
}
onBeforeRouteLeave(() => !busy.value || auth.sessionExpired)
onMounted(() => dialog.value.showModal())
onBeforeUnmount(() => { active = false; dialog.value?.close() })
</script>
<template>
  <dialog ref="dialog" :aria-label="aiText.title" @cancel.prevent="close" @click="backdrop">
    <div class="message-heading"><h2>{{ aiText.title }}</h2><button type="button" :aria-label="aiText.close" :disabled="busy" @click="close">×</button></div>
    <form novalidate @submit.prevent="submit">
      <fieldset :disabled="busy">
        <div class="field"><label for="ai-prompt">{{ aiText.prompt }}</label><textarea id="ai-prompt" v-model="form.prompt" rows="6" aria-describedby="ai-count ai-field-error" />
          <p id="ai-count" class="hint">{{ promptLength(form.prompt) }} / 2000</p>
          <p v-if="fieldError" id="ai-field-error" class="error" role="alert">{{ fieldError }}</p>
        </div>
        <label>{{ aiText.type }}<select v-model="form.is_test"><option :value="false">{{ aiText.survey }}</option><option :value="true">{{ aiText.test }}</option></select></label>
        <label>{{ aiText.count }}<input v-model.number="form.question_count" type="number" min="3" max="20" step="1"></label>
        <p>{{ aiText.remaining(currentLimits.remaining, currentLimits.daily_limit) }}</p>
        <p>{{ aiText.privacy }}</p>
        <p v-if="currentLimits.remaining === 0" class="error">{{ aiText.exhausted }}</p>
        <p v-if="error && error !== (currentLimits.remaining === 0 ? aiText.exhausted : '')" class="error" role="alert">{{ error }}</p>
        <p v-if="busy" role="status">{{ aiText.waiting }}</p>
        <div class="actions"><button :disabled="busy || !allowed">{{ aiText.create }}</button><button type="button" :disabled="busy" @click="close">{{ aiText.close }}</button></div>
      </fieldset>
    </form>
  </dialog>
</template>
