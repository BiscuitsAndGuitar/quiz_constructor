import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../stores/auth.js'
import { getAiLimits, generateAiForm } from './ai.js'
import { baseUrl, setUnauthorizedHandler } from './client.js'
test('ИИ API: адреса, тело, токен и сохранение тела ошибки', async t => {
  setActivePinia(createPinia()); useAuthStore().token = 'test-token'
  const original = globalThis.fetch
  t.after(() => { globalThis.fetch = original; setUnauthorizedHandler(null) })
  const calls = []
  globalThis.fetch = async (url, options) => { calls.push({ url, ...options }); return new Response(JSON.stringify({ enabled: true })) }
  await getAiLimits()
  const body = { prompt: 'Описание формы', is_test: true, question_count: 8 }
  await generateAiForm(body)
  assert.equal(calls[0].url, baseUrl + '/ai/limits')
  assert.equal(calls[0].method, 'GET')
  assert.equal(calls[1].url, baseUrl + '/ai/generate-form')
  assert.equal(calls[1].method, 'POST')
  assert.deepEqual(JSON.parse(calls[1].body), body)
  assert.equal(calls[1].headers.Authorization, 'Bearer test-token')
  for (const status of [422, 429, 502, 503]) {
    const data = { detail: 'Пояснение', limit: 20, used: 20 }
    globalThis.fetch = async () => new Response(JSON.stringify(data), { status })
    await assert.rejects(generateAiForm(body), error => { assert.equal(error.status, status); assert.deepEqual(error.body, data); assert.equal(error.detail, data.detail); assert.equal(error.limit, 20); assert.equal(error.used, 20); return true })
  }
  let expired = false
  setUnauthorizedHandler(() => { expired = true })
  globalThis.fetch = async () => new Response('{}', { status: 401 })
  await assert.rejects(getAiLimits(), error => error.handled)
  assert.equal(expired, true)
})
