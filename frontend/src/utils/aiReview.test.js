import test from 'node:test'
import assert from 'node:assert/strict'
import { reviewText, reviewError, reviewState, canAllowAiReview, resetAiReview, rememberFinishedResult, takeFinishedResult } from './aiReview.js'
import { prepareFormForEditor, formSavePayload, formSnapshot, hasFormChanges } from './formEditor.js'
import { previewForm } from './participant.js'
test('ИИ-разбор: состояния блока, включая анонимную попытку после входа', () => {
  assert.equal(reviewState({ ai_review_enabled: false }, 'token'), 'hidden')
  assert.equal(reviewState({ ai_review_enabled: true, ai_review: 'Текст' }, ''), 'text')
  assert.equal(reviewState({ ai_review_enabled: true, ai_review: null }, 'token'), 'button')
  assert.equal(reviewState({ ai_review_enabled: true, ai_review: null }, ''), 'anonymous')
  assert.equal(reviewState({ ai_review_enabled: true }, 'token', true), 'anonymous')
})
test('ИИ-разбор: тексты ошибок', () => {
  for (const [status, text] of [[429, 'Лимит запросов к ИИ на сегодня исчерпан'], [503, 'Сервис ИИ сейчас недоступен, попробуйте позже'], [502, 'ИИ вернул неподходящий ответ. Повторите позже']]) assert.equal(reviewError({ status }), text)
  for (const status of [403, 409]) assert.equal(reviewError({ status, body: { detail: 'Причина сервера' } }), 'Причина сервера')
  assert.equal(reviewError(new Error('network')), reviewText.network)
})
test('Настройка: доступность, сброс, сохранение, снимок и предпросмотр', () => {
  const form = prepareFormForEditor({ is_test: true, show_correct_answers: false, blocks: [] })
  assert.equal(form.allow_ai_review, false)
  assert.equal(canAllowAiReview(form), false)
  form.show_correct_answers = true
  assert.equal(canAllowAiReview(form), true)
  const snapshot = formSnapshot(form)
  form.allow_ai_review = true
  assert.equal(hasFormChanges(form, snapshot), true)
  assert.equal(formSavePayload(form).allow_ai_review, true)
  assert.equal(previewForm(form).allow_ai_review, true)
  form.show_correct_answers = false
  resetAiReview(form)
  assert.equal(form.allow_ai_review, false)
  form.is_test = false
  assert.equal(canAllowAiReview(form), false)
  assert.equal('allow_ai_review' in formSavePayload(form), false)
})
test('Ответ finish передаётся целиком один раз и только для той же сессии', () => {
  const result = { ai_review_enabled: true, ai_review: null, score: 2 }
  rememberFinishedResult(1, 'token', result)
  assert.deepEqual(takeFinishedResult('1', 'token'), result)
  assert.equal(takeFinishedResult(1, 'token'), null)
  rememberFinishedResult(1, 'token', result)
  assert.equal(takeFinishedResult(1, 'other'), null)
})
