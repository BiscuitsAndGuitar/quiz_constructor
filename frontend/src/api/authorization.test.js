import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../stores/auth.js'
import { saveAttemptAccess } from '../utils/attemptStorage.js'
import { request, setUnauthorizedHandler } from './client.js'
import { getMe, changePassword } from './auth.js'
import { listForms } from './forms.js'
import { listLibraryBlocks } from './library.js'
import { getSummary } from './admin.js'
import { getStatistics, getFormAttempts, getAttemptDetails, getStatisticsForm } from './statistics.js'
import { getPublicForm, startAttempt, finishAttempt, getAttemptResult, getMyAttempts } from './attempts.js'
function setup(t) {
  setActivePinia(createPinia())
  const originalFetch = globalThis.fetch, originalStorage = globalThis.localStorage
  const storage = new Map()
  globalThis.localStorage = { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) }
  const auth = useAuthStore()
  setUnauthorizedHandler((token, blocked) => auth.handleUnauthorized(token, blocked))
  t.after(() => { globalThis.fetch = originalFetch; globalThis.localStorage = originalStorage; setUnauthorizedHandler(null) })
  return { auth, storage }
}
test('Все модули API: обычный и заблокированный 401 завершают только сессию отправленного токена', async t => {
  const { auth } = setup(t)
  const calls = [() => getMe(auth.token), () => changePassword({}, auth.token), listForms,
    () => listLibraryBlocks({}), getSummary, () => getStatistics(1), () => getFormAttempts(1), () => getAttemptDetails(1), () => getStatisticsForm(1),
    () => getPublicForm('code', auth.token), () => startAttempt(1, auth.token), () => finishAttempt(1, [], auth.token), () => getAttemptResult(1, auth.token), () => getMyAttempts(auth.token),
    () => request('/images', { method: 'POST', body: new FormData(), token: auth.token })]
  for (const blocked of [false, true]) {
    globalThis.fetch = async () => new Response(JSON.stringify({ detail: blocked ? 'Аккаунт заблокирован' : 'Неверный токен' }), { status: 401 })
    for (const call of calls) {
      auth.token = 'saved'; auth.user = { id: 1 }
      await assert.rejects(call(), error => error.status === 401 && error.handled)
      assert.equal(auth.token, ''); assert.equal(auth.user, null)
      assert.equal(!!auth.blockedMessage, blocked)
    }
  }
  auth.token = 'new'; auth.user = { id: 2 }
  await assert.rejects(request('/auth/me', { token: 'old' }))
  assert.equal(auth.token, 'new'); assert.equal(auth.user.id, 2)
})
test('Общий клиент: сеть и 5xx не завершают сессию', async t => {
  const { auth } = setup(t)
  auth.token = 'saved'; auth.user = { id: 1 }
  for (const status of [500, 503]) {
    globalThis.fetch = async () => new Response('{}', { status })
    await assert.rejects(getStatistics(1))
    assert.equal(auth.token, 'saved')
  }
  globalThis.fetch = async () => { throw new TypeError('network') }
  await assert.rejects(getMyAttempts(auth.token))
  assert.equal(auth.token, 'saved'); assert.equal(auth.user.id, 1)
})
test('Анонимные finish/result отправляют только X-Attempt-Key, их 401 не разлогинивает', async t => {
  const { auth, storage } = setup(t)
  auth.token = 'saved'; auth.user = { id: 1 }
  saveAttemptAccess(localStorage, 7, 'anonymous-key', '')
  globalThis.fetch = async (url, options) => {
    assert.equal(options.headers.Authorization, undefined)
    assert.equal(options.headers['X-Attempt-Key'], 'anonymous-key')
    return new Response(JSON.stringify({ detail: 'Аккаунт заблокирован' }), { status: 401 })
  }
  for (const call of [() => finishAttempt(7, [], auth.token), () => getAttemptResult(7, auth.token)]) {
    await assert.rejects(call(), error => error.status === 401 && !error.handled)
    assert.equal(auth.token, 'saved')
  }
})
test('Гостевые публичная форма и старт не отправляют токен и не вызывают выход', async t => {
  const { auth } = setup(t)
  auth.token = 'saved'
  globalThis.fetch = async (url, options) => {
    assert.equal(options.headers.Authorization, undefined)
    return new Response('{}', { status: 401 })
  }
  await assert.rejects(getPublicForm('code'), error => !error.handled)
  await assert.rejects(startAttempt(1), error => !error.handled)
  assert.equal(auth.token, 'saved')
})

test('Попытки аккаунта и старые сохранённые ключи не вытесняют токен владельца', async t => {
  const { storage } = setup(t)
  storage.set('quiz_attempt_key_8', 'old-key')
  saveAttemptAccess(localStorage, 9, 'account-key', 'owner-token')
  assert.equal(storage.has('quiz_attempt_key_9'), false)
  globalThis.fetch = async (url, options) => {
    assert.equal(options.headers.Authorization, 'Bearer owner-token')
    assert.equal(options.headers['X-Attempt-Key'], url.includes('/8/') ? 'old-key' : undefined)
    return new Response('{}')
  }
  for (const id of [8, 9]) {
    await finishAttempt(id, [], 'owner-token')
    await getAttemptResult(id, 'owner-token')
  }
})
