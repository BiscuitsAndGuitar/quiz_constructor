import test from 'node:test'
import assert from 'node:assert/strict'
import { userRole, homePath, homeLabel, accessMessage, afterLoginPath, isBlockedAccount, isBlockedForm } from './access.js'
const participant = { is_author: false, is_admin: false }
const author = { is_author: true, is_admin: false }
const admin = { is_author: false, is_admin: true }

test('Три роли: раздел после входа и подпись кнопки', () => {
  for (const [user, role, path, label] of [[participant, 'participant', '/my/attempts', 'Мои прохождения'],
    [author, 'author', '/my/forms', 'Мои опросы и тесты'], [admin, 'admin', '/admin', 'Администрирование']]) {
    assert.equal(userRole(user), role)
    assert.equal(homePath(user), path)
    assert.equal(homeLabel(user), label)
    assert.equal(afterLoginPath(user), path)
  }
  assert.equal(userRole(null), 'guest')
  assert.equal(userRole({ is_author: true, is_admin: true }), 'admin')
})
test('Доступ к страницам проверяется до их запросов', () => {
  assert.equal(accessMessage(admin, { adminOnly: true }), '')
  for (const user of [participant, author, null]) assert.equal(accessMessage(user, { adminOnly: true }), 'Нет доступа')
  for (const user of [participant, admin]) assert.equal(accessMessage(user, { authorOnly: true }), 'Доступ только для составителя')
  for (const user of [author, admin]) assert.equal(accessMessage(user, { participantOnly: true }), 'Доступ только для участника')
  assert.equal(accessMessage(author, { authorOnly: true }), '')
  assert.equal(accessMessage(participant, { participantOnly: true }), '')
  assert.equal(accessMessage(null, { participantOnly: true }), '') // Анонимная попытка.
  assert.equal(accessMessage(admin, { publicForm: true }), 'Доступ только для участника')
  for (const user of [null, participant, author]) assert.equal(accessMessage(user, { publicForm: true }), '')
})
test('Адрес возврата внутренний, для каждой роли; внешние адреса игнорируются', () => {
  for (const user of [participant, author, admin]) {
    assert.equal(afterLoginPath(user, '/f/abc?x=1#start'), '/f/abc?x=1#start')
    for (const redirect of ['', null, ['/', '/admin'], 'https://example.com', '//example.com', '/\\example.com', '/\nother']) {
      assert.equal(afterLoginPath(user, redirect), homePath(user))
    }
  }
})
test('Блокировки определяются по коду и detail, остальные ошибки не подменяются', () => {
  assert.equal(isBlockedAccount({ status: 401, detail: 'Аккаунт заблокирован' }), true)
  assert.equal(isBlockedAccount({ status: 403, detail: 'Аккаунт заблокирован' }), true)
  assert.equal(isBlockedAccount({ status: 500, detail: 'Аккаунт заблокирован' }), false)
  assert.equal(isBlockedAccount({ status: 401, detail: 'Неверный токен' }), false)
  assert.equal(isBlockedForm({ status: 403, detail: 'Форма недоступна' }), true)
  assert.equal(isBlockedForm({ status: 404, detail: 'Форма недоступна' }), false)
})

test('Администратор открывает редактор и статистику, но не личные страницы составителя', () => {
  const admin = { is_admin: true, is_author: false }
  assert.equal(accessMessage(admin, { formManager: true }), '')
  assert.equal(accessMessage(admin, { authorOnly: true }), 'Доступ только для составителя')
  assert.equal(accessMessage({ is_author: true }, { formManager: true }), '')
  assert.equal(accessMessage({ is_author: false }, { formManager: true }), 'Доступ только для составителя')
})

import { isAdmin } from './access.js'
test('Общая проверка администратора: гость и три роли', () => {
  assert.equal(isAdmin(null), false)
  assert.equal(isAdmin({ is_author: true }), false)
  assert.equal(isAdmin({ is_author: false, is_admin: false }), false)
  assert.equal(isAdmin({ is_admin: true }), true)
})
