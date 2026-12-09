import { ref } from 'vue'
import { defineStore } from 'pinia'
export const useAiNoticeStore = defineStore('aiNotice', () => {
  const pending = ref(null)
  function set(result) { pending.value = { formId: String(result.form_id), warnings: [...(result.warnings || [])] } }
  function take(formId) {
    const notice = pending.value
    pending.value = null
    return notice?.formId === String(formId) ? notice : null
  }
  return { set, take }
})
