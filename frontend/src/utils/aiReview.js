export const reviewText = {
  title: 'ИИ-разбор', setting: 'Разрешить ИИ-разбор результата',
  prerequisite: 'Включите «Показывать правильные ответы»',
  privacy: 'Ответы участника и текст теста отправляются внешнему сервису ИИ. Имя и email не передаются',
  warning: 'Ваши ответы и текст теста будут отправлены внешнему сервису ИИ. Имя и email не передаются. Разбор создаётся один раз',
  request: 'Получить ИИ-разбор', waiting: 'ИИ готовит разбор, это может занять до минуты',
  anonymous: 'ИИ-разбор доступен только для прохождений, начатых после входа в аккаунт',
  network: 'Не удалось связаться с сервером. Попробуйте ещё раз',
}
export function reviewError(error) {
  return ({ 429: 'Лимит запросов к ИИ на сегодня исчерпан',
    503: 'Сервис ИИ сейчас недоступен, попробуйте позже',
    502: 'ИИ вернул неподходящий ответ. Повторите позже' })[error.status]
    || ([403, 409].includes(error.status) ? error.body?.detail || error.message : reviewText.network)
}
export function reviewState(result, token, anonymous = false) {
  if (!result?.ai_review_enabled) return 'hidden'
  if (result.ai_review != null) return 'text'
  return token && !anonymous ? 'button' : 'anonymous'
}
export function canAllowAiReview(form) { return Boolean(form.is_test && form.show_correct_answers) }
export function resetAiReview(form) {
  if (!canAllowAiReview(form)) form.allow_ai_review = false
}
// Одноразовая передача ответа finish без хранения результатов на диске браузера.
let finishedResult = null
export function rememberFinishedResult(id, token, result) { finishedResult = { id: String(id), token, result } }
export function takeFinishedResult(id, token) {
  const saved = finishedResult
  finishedResult = null
  return saved?.id === String(id) && saved.token === token ? saved.result : null
}
