import test from 'node:test'
import assert from 'node:assert/strict'
import { userState, roleLabel, userListParams, userListQuery, pagination, protectionReason } from './admin.js'

test('Подписи ролей и состояний, удаление важнее блокировки', () => {
  assert.equal(roleLabel('author'), 'Составитель')
  assert.equal(roleLabel('participant'), 'Участник')
  assert.equal(roleLabel('admin'), 'Администратор')
  assert.equal(userState({ is_deleted: true, is_blocked: true }), 'Удалён')
  assert.equal(userState({ is_blocked: true }), 'Заблокирован')
  assert.equal(userState({ is_blocked: false }), 'Активен')
})
test('Параметры списка: пустые фильтры не отправляются, false сохраняется', () => {
  assert.deepEqual(userListParams({ query: '  ', role: '', is_blocked: '', include_deleted: false }), { limit: 50, offset: 0 })
  assert.deepEqual(userListParams({ query: '  Анна  ', role: 'author', is_blocked: 'false', include_deleted: 'true', offset: '50' }),
    { query: 'Анна', role: 'author', is_blocked: false, include_deleted: true, limit: 50, offset: 50 })
  assert.deepEqual(userListParams({ is_blocked: 'true', offset: '-1', role: 'bad' }), { is_blocked: true, offset: 0, limit: 50 })
  assert.deepEqual(userListParams({ offset: ['50', '100'], query: ['a'], role: 'toString' }), { limit: 50, offset: 0 })
  assert.deepEqual(userListQuery({ is_blocked: true }), { is_blocked: true })
})
test('Пагинация по 50, пустой список, границы и удаление последней строки страницы', () => {
  assert.deepEqual(pagination(0, 0), { page: 1, pages: 1, lastOffset: 0, previous: 0, next: 50, hasPrevious: false, hasNext: false })
  assert.equal(pagination(50, 0).hasNext, false)
  assert.equal(pagination(51, 0).hasNext, true)
  assert.equal(pagination(51, 50).hasPrevious, true)
  assert.equal(pagination(51, 50).page, 2)
  assert.equal(pagination(50, 50).lastOffset, 0)
  assert.equal(pagination(101, 100).hasNext, false)
})
test('Самоблокировка и самоудаление отключены', () => {
  assert.match(protectionReason({ id: 2 }, 2), /самого себя/)
  assert.equal(protectionReason({ id: 3 }, 2), '')
})
