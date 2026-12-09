export const aiText = {
  title: 'Создать с помощью ИИ', prompt: 'Тема и пожелания', type: 'Тип формы',
  survey: 'Опрос', test: 'Тест', count: 'Число вопросов', create: 'Создать черновик', close: 'Закрыть',
  privacy: 'Текст запроса отправляется внешнему сервису ИИ. Не вводите персональные данные',
  waiting: 'ИИ готовит форму, это может занять до минуты',
  exhausted: 'Лимит запросов к ИИ на сегодня исчерпан',
  unavailable: 'Сервис ИИ сейчас недоступен, попробуйте позже',
  invalid: 'ИИ вернул неподходящий ответ. Измените формулировку или повторите',
  validation: 'Проверьте описание и число вопросов',
  network: 'Не удалось связаться с сервером. Попробуйте ещё раз',
  created: 'Черновик создан ИИ. Проверьте вопросы и ответы перед публикацией',
  remaining: (remaining, limit) => `Осталось запросов за 24 часа: ${remaining} из ${limit}`,
}
export function promptLength(prompt) { return [...prompt.trim()].length }
export function canGenerate(form, limits) {
  const length = promptLength(form.prompt)
  return length >= 10 && length <= 2000 && Number.isInteger(form.question_count)
    && form.question_count >= 3 && form.question_count <= 20 && limits?.remaining > 0
}
export function aiErrorText(error) {
  if (error.status === 429) return aiText.exhausted
  if (error.status === 503) return aiText.unavailable
  if (error.status === 502) return aiText.invalid
  if (error.status === 422) return typeof error.detail === 'string' && error.detail ? error.detail : aiText.validation
  return aiText.network
}
export function exhaustedLimits(error, current) {
  return { ...current, daily_limit: error.limit ?? current.daily_limit, used: error.used ?? current.used, remaining: 0 }
}
