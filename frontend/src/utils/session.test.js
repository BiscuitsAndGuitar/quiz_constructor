import test from 'node:test'
import assert from 'node:assert/strict'
import { restoreSession, sessionUnavailableMessage } from './session.js'

for (const status of [undefined, 500, 503, 403]) {
  test(`Восстановление: ошибка ${status ?? 'сети'} сохраняет сессию для повтора`, async () => {
    const result = await restoreSession('saved-token', async token => {
      assert.equal(token, 'saved-token')
      throw Object.assign(new Error('Ошибка'), { status })
    })
    assert.deepEqual(result, { user: null, expired: false, error: sessionUnavailableMessage })
    const user = { id: 1, is_author: true }
    assert.deepEqual(await restoreSession('saved-token', async () => user), { user, expired: false, error: '' })
  })
}
test('Только 401 завершает сессию; без токена запрос не нужен', async () => {
  assert.deepEqual(await restoreSession('token', async () => { throw { status: 401 } }),
    { user: null, expired: true, error: '' })
  assert.deepEqual(await restoreSession('', () => assert.fail('Лишний запрос')),
    { user: null, expired: false, error: '' })
})


test('Восстановление заблокированного аккаунта завершает сессию с признаком блокировки', async () => {
  assert.deepEqual(await restoreSession('token', async () => {
    throw { status: 401, detail: 'Аккаунт заблокирован' }
  }), { user: null, expired: true, error: '', blocked: true })
})
