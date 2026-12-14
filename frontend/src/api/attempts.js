import { useAuthStore } from '../stores/auth.js'
import { request } from './client.js'
import { loadAttemptKey, isAnonymousAttempt } from '../utils/attemptStorage.js'

function keyHeaders(id) {
  let key = ''
  try { key = loadAttemptKey(localStorage, id) } catch { /* Хранилище может быть запрещено браузером. */ }
  return key ? { 'X-Attempt-Key': key } : {}
}
export const getPublicForm = (code, token) => request(`/public/forms/${encodeURIComponent(code)}`, { token })
export const startAttempt = (id, token) => request(`/forms/${id}/attempts`, { method: 'POST', token })
function attemptAccess(id, token) {
  const headers = keyHeaders(id)
  // Анонимная попытка подтверждается ключом даже после входа в другой аккаунт.
  let anonymous = false
  try { anonymous = isAnonymousAttempt(localStorage, id) } catch { /* Хранилище может быть запрещено. */ }
  // У старых прохождений нет признака: передаём оба заголовка, сервер проверит владельца.
  return anonymous && headers['X-Attempt-Key'] ? { headers } : { token, headers }
}
export const finishAttempt = (id, answers, token) => request(`/attempts/${id}/finish`, {
  method: 'POST', body: { answers }, ...attemptAccess(id, token),
})
export const getAttemptResult = (id, token) => request(`/attempts/${id}/result`, { ...attemptAccess(id, token) })
export const getMyAttempts = token => request('/my/attempts', { token })

export const requestAiReview = id => request(`/attempts/${id}/ai-review`, { method: 'POST', token: useAuthStore().token })
