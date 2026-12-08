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

import { adminListParams, formStatus, formActions, libraryActions, statusFilters, selectedStatus, journalObjects, adminDate } from './admin.js'
test('Формы: статусы и допустимость блокировки', () => {
  assert.equal(formStatus({}), 'Черновик')
  assert.equal(formStatus({ is_published: true }), 'Опубликована')
  assert.equal(formStatus({ is_published: true, is_blocked: true }), 'Заблокирована')
  assert.deepEqual(formActions({}), { block: false, unblock: false })
  assert.deepEqual(formActions({ is_published: true }), { block: true, unblock: false })
  assert.deepEqual(formActions({ is_published: true, is_blocked: true }), { block: false, unblock: true })
  assert.equal(libraryActions({ is_public: true }).makePrivate, true)
  assert.equal(libraryActions({}).makePrivate, false)
})
test('Административные списки: пустые фильтры, false, номера и страницы', () => {
  assert.deepEqual(adminListParams('forms', { query: '  код ', is_test: 'false', author_id: '5', offset: 51, is_blocked: '' }), { limit: 50, offset: 50, query: 'код', is_test: false, author_id: 5 })
  assert.deepEqual(adminListParams('library', { owner_id: '', is_public: 'false', admin_id: 1 }), { limit: 50, offset: 0, is_public: false })
  assert.deepEqual(adminListParams('actions', { action: ' block_form ', admin_id: 2, target_user_id: '3', target_form_id: -1, query: 'ignored' }), { limit: 50, offset: 0, action: 'block_form', admin_id: 2, target_user_id: 3 })
  for (const status of ['', 'draft', 'published', 'blocked']) assert.equal(selectedStatus(adminListParams('forms', statusFilters(status))), status)
})
test('Журнал: ссылки только для существующей формы, оба объекта и удалённый объект', () => {
  assert.deepEqual(journalObjects({}), [])
  assert.deepEqual(journalObjects({ target_user_id: 2, target_form_id: 7 }), [ { label: 'Пользователь №2', to: null }, { label: 'Форма №7', to: '/forms/7/edit' } ])
  assert.equal(adminDate('2026-12-01T10:00:00'), adminDate('2026-12-01T10:00:00Z'))
})
