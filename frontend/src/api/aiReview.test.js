import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../stores/auth.js'
import { requestAiReview } from './attempts.js'
import { baseUrl, setUnauthorizedHandler } from './client.js'
test('ИИ-разбор API: POST без тела, Bearer, ответ и ошибки', async t => {
  setActivePinia(createPinia()); useAuthStore().token = 'test-token'
  const original = globalThis.fetch
  t.after(() => { globalThis.fetch = original; setUnauthorizedHandler(null) })
  const response = { review: 'Текст', created_at: '2026-12-11T00:00:00', is_new: true }
  globalThis.fetch = async (url, options) => {
    assert.equal(url, baseUrl + '/attempts/17/ai-review')
    assert.equal(options.method, 'POST')
    assert.equal(options.body, undefined)
    assert.equal(options.headers.Authorization, 'Bearer test-token')
    assert.equal(options.headers['X-Attempt-Key'], undefined)
    return new Response(JSON.stringify(response))
  }
  assert.deepEqual(await requestAiReview(17), response)
  for (const status of [403, 409, 429, 502, 503]) {
    const body = { detail: 'Причина', limit: 20, used: 20 }
    globalThis.fetch = async () => new Response(JSON.stringify(body), { status })
    await assert.rejects(requestAiReview(17), error => { assert.equal(error.status, status); assert.deepEqual(error.body, body); return true })
  }
  let handled = false
  setUnauthorizedHandler(() => { handled = true })
  globalThis.fetch = async () => new Response('{}', { status: 401 })
  await assert.rejects(requestAiReview(17), error => error.handled)
  assert.equal(handled, true)
})
