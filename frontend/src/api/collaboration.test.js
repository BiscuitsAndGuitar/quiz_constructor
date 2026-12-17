import test from 'node:test'
import assert from 'node:assert/strict'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../stores/auth.js'
import * as api from './collaboration.js'
import { baseUrl } from './client.js'
test('Соавторы API: адреса, методы, пустое тело, токен и тело ошибки 409', async t => {
  setActivePinia(createPinia()); useAuthStore().token = 'test'
  const original = globalThis.fetch; t.after(() => { globalThis.fetch = original })
  const cases = [[() => api.acquireForm(3),'/forms/3/lock','POST'],[() => api.releaseForm(3),'/forms/3/lock','DELETE'],
    [() => api.forceReleaseForm(3),'/forms/3/lock/force-release','POST'],[() => api.getCoauthors(3),'/forms/3/coauthors','GET'],
    [() => api.createInvite(3),'/forms/3/invite-link','POST'],[() => api.revokeInvite(3),'/forms/3/invite-link','DELETE'],
    [() => api.removeCoauthor(3,4),'/forms/3/coauthors/4','DELETE'],[() => api.getInvite('a/b'),'/invites/a%2Fb','GET'],
    [() => api.acceptInvite('abc'),'/invites/abc/accept','POST']]
  for (const [call,path,method] of cases) {
    globalThis.fetch = async (url,options) => {
      assert.equal(url,baseUrl+path); assert.equal(options.method,method); assert.equal(options.body,undefined)
      assert.equal(options.headers.Authorization,'Bearer test'); return new Response('{}')
    }
    await call()
    const body = { detail:'Занято', locked_by:{ id:7,name:'Имя' }, expires_at:'2026-12-14T10:00:00' }
    globalThis.fetch = async () => new Response(JSON.stringify(body),{status:409})
    await assert.rejects(call(),error=>{ assert.equal(error.status,409); assert.deepEqual(error.body,body); return true })
  }
})
