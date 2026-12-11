import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../stores/auth.js'
import { baseUrl } from './client.js'
import { aiCheckForm, approveFormAi, listAdminForms, getActionTypes } from './admin.js'
import { publishForm } from './forms.js'

test('Модерация API: адреса, фильтр и полный ответ ошибки', async t => {
  setActivePinia(createPinia()); useAuthStore().token = 'test-token'
  const original = globalThis.fetch
  t.after(() => { globalThis.fetch = original })
  const calls = []
  globalThis.fetch = async (url, options) => { calls.push({ url, ...options }); return new Response('{}') }
  await aiCheckForm(7); await approveFormAi(7); await publishForm(7)
  await listAdminForms({ is_ai_unchecked: true, author_id: 4, is_test: false }); await getActionTypes()
  assert.deepEqual(calls.slice(0,3).map(c => [c.url, c.method]), [
    [baseUrl + '/admin/forms/7/ai-check', 'POST'], [baseUrl + '/admin/forms/7/approve-ai', 'POST'], [baseUrl + '/forms/7/publish', 'POST']])
  assert.equal(calls[3].url, baseUrl + '/admin/forms?is_ai_unchecked=true&author_id=4&is_test=false')
  assert.equal(calls[4].url, baseUrl + '/admin/action-types')
  assert.ok(calls.every(c => c.headers.Authorization === 'Bearer test-token'))
  for (const fn of [publishForm, aiCheckForm, approveFormAi]) for (const status of [422,409,503]) {
    const body = { detail: 'Ошибка', reason: 'Причина', problems: ['Проблема'] }
    globalThis.fetch = async () => new Response(JSON.stringify(body), { status })
    await assert.rejects(fn(7), error => {
      assert.equal(error.status, status); assert.deepEqual(error.body, body)
      assert.equal(error.detail, body.detail); assert.equal(error.reason, body.reason); assert.deepEqual(error.problems, body.problems)
      return true
    })
  }
})
