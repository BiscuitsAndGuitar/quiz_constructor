import test from 'node:test'
import assert from 'node:assert/strict'
import { request, setUnauthorizedHandler } from './client.js'

test('401 заблокированного аккаунта обрабатывается глобально только с токеном', async t => {
  const original = globalThis.fetch
  const calls = []
  t.after(() => { globalThis.fetch = original; setUnauthorizedHandler(null) })
  setUnauthorizedHandler(token => calls.push(token))
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Аккаунт заблокирован' }), { status: 401 })
  await assert.rejects(request('/forms', { token: 'saved' }), error => error.handled && error.status === 401)
  assert.deepEqual(calls, ['saved'])
  await assert.rejects(request('/forms'), error => !error.handled)
  assert.deepEqual(calls, ['saved'])
  for (const status of [403, 500, 503]) {
    globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Аккаунт заблокирован' }), { status })
    await assert.rejects(request('/forms', { token: 'saved' }), error => !error.handled)
  }
  globalThis.fetch = async () => { throw new TypeError('Network error') }
  await assert.rejects(request('/forms', { token: 'saved' }), /Не удалось связаться/)
  assert.deepEqual(calls, ['saved'])
})
