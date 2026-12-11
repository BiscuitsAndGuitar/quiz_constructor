import test from 'node:test'
import assert from 'node:assert/strict'
import { moderationText, hasAiUnchecked, publicationError, adminModerationError } from './ai.js'
import { adminListParams } from './admin.js'
import { formSavePayload } from './formEditor.js'

test('Публикация: полнота, причина ИИ, конфликт и сеть', () => {
  assert.deepEqual(publicationError({ status: 422, problems: ['Вопрос 1', 'Вопрос 2'] }).lines, ['Вопрос 1', 'Вопрос 2'])
  assert.deepEqual(publicationError({ status: 422, detail: moderationText.rejected, reason: '<b>Причина</b>' }),
    { title: moderationText.rejected, lines: ['<b>Причина</b>', moderationText.fix] })
  assert.deepEqual(publicationError({ status: 409, detail: 'Форма изменена во время проверки' }).lines, ['Форма изменена во время проверки'])
  assert.deepEqual(publicationError(new Error('Нет сети')).lines, ['Нет сети'])
  assert.ok(publicationError({}).lines[0].includes('Не удалось связаться'))
  assert.equal(adminModerationError({ status: 503 }), moderationText.unavailable)
  assert.equal(adminModerationError({ status: 409 }), moderationText.conflict)
})

test('Значок и кнопки ИИ только у опубликованной помеченной формы', () => {
  for (const is_published of [false, true]) for (const is_ai_unchecked of [false, true]) {
    assert.equal(hasAiUnchecked({ is_published, is_ai_unchecked }), is_published && is_ai_unchecked)
  }
  assert.equal(hasAiUnchecked(null), false)
  assert.equal(hasAiUnchecked({ is_published: true, is_ai_unchecked: true, is_blocked: true }), true)
  const payload = formSavePayload({ title: 'Форма', is_test: false, is_ai_unchecked: true, blocks: [] })
  assert.equal(Object.hasOwn(payload, 'is_ai_unchecked'), false)
})

test('Фильтр ИИ из адреса сочетается с остальными параметрами', () => {
  const params = adminListParams('forms', { is_ai_unchecked: 'true', is_test: 'false', author_id: '7', query: ' тема ', offset: '50' })
  assert.deepEqual(params, { limit: 50, offset: 50, query: 'тема', is_test: false, is_ai_unchecked: true, author_id: 7 })
  assert.equal(adminListParams('forms', { is_ai_unchecked: 'false' }).is_ai_unchecked, false)
  for (const value of ['', 'yes', undefined, ['true']]) assert.equal(Object.hasOwn(adminListParams('forms', { is_ai_unchecked: value }), 'is_ai_unchecked'), false)
  assert.equal(Object.hasOwn(adminListParams('actions', { is_ai_unchecked: 'true' }), 'is_ai_unchecked'), false)
})
