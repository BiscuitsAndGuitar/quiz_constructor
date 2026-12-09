import test from 'node:test'
import assert from 'node:assert/strict'
import { canGenerate, promptLength, aiErrorText, aiText, exhaustedLimits } from './ai.js'
test('ИИ: длина после trim, Unicode, диапазон вопросов и остаток', () => {
  const form = { prompt: '  1234567890  ', question_count: 8 }
  assert.equal(promptLength(form.prompt), 10)
  assert.equal(canGenerate(form, { remaining: 1 }), true)
  for (const prompt of ['123456789', ' '.repeat(20), 'x'.repeat(2001)]) assert.equal(canGenerate({ ...form, prompt }, { remaining: 1 }), false)
  for (const prompt of ['x'.repeat(2000), '😀'.repeat(10)]) assert.equal(canGenerate({ ...form, prompt }, { remaining: 1 }), true)
  for (const question_count of [2, 21, 3.5, '', '8', NaN]) assert.equal(canGenerate({ ...form, question_count }, { remaining: 1 }), false)
  for (const question_count of [3, 20]) assert.equal(canGenerate({ ...form, question_count }, { remaining: 1 }), true)
  assert.equal(canGenerate(form, { remaining: 0 }), false)
  assert.equal(canGenerate(form, null), false)
})
test('ИИ: тексты 429/503/502/422/сеть и остаток из 429', () => {
  for (const [status, expected] of [[429, aiText.exhausted], [503, aiText.unavailable], [502, aiText.invalid], [422, aiText.validation], [500, aiText.network], [undefined, aiText.network]]) assert.equal(aiErrorText({ status }), expected)
  assert.equal(aiErrorText({ status: 422, detail: 'Ошибка описания' }), 'Ошибка описания')
  assert.deepEqual(exhaustedLimits({ limit: 20, used: 21 }, { enabled: true }), { enabled: true, daily_limit: 20, used: 21, remaining: 0 })
})
