import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from './auth.js'
import { setUnauthorizedHandler } from '../api/client.js'
import { listForms } from '../api/forms.js'
import { listLibraryBlocks } from '../api/library.js'
import { getSummary } from '../api/admin.js'
import { blockedAccountMessage } from '../utils/access.js'

function setup(t) {
  setActivePinia(createPinia())
  const originalFetch = globalThis.fetch, originalStorage = globalThis.localStorage
  const storage = new Map([['quiz_access_token', 'saved']])
  globalThis.localStorage = { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) }
  t.after(() => { globalThis.fetch = originalFetch; globalThis.localStorage = originalStorage; setUnauthorizedHandler(null) })
  return { auth: useAuthStore(), storage }
}

test('Хранилище восстанавливает администратора и выбирает /admin', async t => {
  const { auth } = setup(t)
  globalThis.fetch = async () => new Response(JSON.stringify({ id: 1, is_admin: true, is_author: false }))
  await auth.initialize()
  assert.equal(auth.homePath, '/admin')
  assert.equal(auth.user.is_admin, true)
})

test('Нет сети и 5xx сохраняют токен, обычный 401 завершает сессию', async t => {
  const { auth, storage } = setup(t)
  globalThis.fetch = async () => { throw new TypeError('network') }
  await auth.initialize()
  assert.equal(auth.token, 'saved')
  assert.equal(storage.get('quiz_access_token'), 'saved')
  assert.ok(auth.initializationError)
  globalThis.fetch = async () => new Response('{}', { status: 503 })
  await auth.loadUser()
  assert.equal(auth.token, 'saved')
  globalThis.fetch = async () => new Response('{}', { status: 401 })
  await auth.loadUser()
  assert.equal(auth.token, '')
  assert.equal(storage.has('quiz_access_token'), false)
})

test('Блокировка при F5 сохраняет объяснение для страницы входа', async t => {
  const { auth } = setup(t)
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Аккаунт заблокирован' }), { status: 401 })
  await auth.initialize()
  assert.equal(auth.user, null)
  assert.equal(auth.token, '')
  assert.equal(auth.blockedMessage, blockedAccountMessage)
})

test('Обёртки API не стирают сообщение после принудительного выхода', async t => {
  const { auth } = setup(t)
  setUnauthorizedHandler(() => auth.blockSession())
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Аккаунт заблокирован' }), { status: 401 })
  for (const call of [listForms, () => listLibraryBlocks({}), getSummary]) {
    auth.token = 'saved'; auth.user = { id: 1, is_author: true }
    await assert.rejects(call(), error => error.handled)
    assert.equal(auth.token, '')
    assert.equal(auth.blockedMessage, blockedAccountMessage)
  }
  globalThis.fetch = async () => new Response(JSON.stringify({ access_token: 'new', user: { id: 1, is_admin: true, is_author: false } }))
  await auth.login({ email: 'admin@example.com', password: 'password123' })
  assert.equal(auth.blockedMessage, '')
  assert.equal(auth.homePath, '/admin')
})

test('Сообщение блокировки выдаётся один раз и очищается при ручном выходе', t => {
  const { auth, storage } = setup(t)
  auth.blockSession()
  assert.equal(auth.takeBlockedMessage(), blockedAccountMessage)
  assert.equal(auth.blockedMessage, '')
  assert.equal(auth.takeBlockedMessage(), '')
  assert.equal(storage.size, 0)
  auth.blockSession(); auth.logout()
  assert.equal(auth.takeBlockedMessage(), '')
})
