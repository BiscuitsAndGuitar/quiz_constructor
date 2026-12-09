import { request } from './client.js'
import { useAuthStore } from '../stores/auth.js'
export const getAiLimits = () => request('/ai/limits', { token: useAuthStore().token })
export const generateAiForm = ({ prompt, is_test, question_count }) => request('/ai/generate-form', {
  method: 'POST', token: useAuthStore().token, body: { prompt, is_test, question_count },
})
