<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { getAttemptResult, requestAiReview } from '../api/attempts.js'
import { isAnonymousAttempt } from '../utils/attemptStorage.js'
import { reviewText, reviewError, reviewState, takeFinishedResult } from '../utils/aiReview.js'
const route = useRoute(), auth = useAuthStore()
const result = ref(null), error = ref(''), loading = ref(true)
const reviewing = ref(false), reviewFailure = ref(''), anonymous = ref(false)
let generation = 0
onBeforeUnmount(() => { generation++ })
const reviewMode = computed(() => reviewState(result.value, auth.token, anonymous.value))
async function load() {
  const current = ++generation, id = route.params.id
  loading.value = true
  error.value = ''; reviewFailure.value = ''; reviewing.value = false
  anonymous.value = false
  try { anonymous.value = isAnonymousAttempt(localStorage, id) } catch { /* Хранилище может быть запрещено. */ }
  try {
    const loaded = takeFinishedResult(id, auth.token) || await getAttemptResult(id, auth.token)
    if (current === generation) result.value = loaded
  } catch (failure) {
    if (current !== generation || failure.handled) return
    error.value = { 401: 'Для просмотра результата войдите в аккаунт или откройте его в браузере, где проходили форму.',
      403: 'Нет доступа к этой попытке.', 404: 'Попытка не найдена.', 409: 'Попытка ещё не завершена.' }[failure.status] || failure.message
  } finally { if (current === generation) loading.value = false }
}
async function getReview() {
  if (reviewing.value || reviewMode.value !== 'button') return
  const current = generation
  reviewing.value = true; reviewFailure.value = ''
  try {
    const response = await requestAiReview(route.params.id)
    if (current === generation) result.value.ai_review = response.review
  } catch (failure) {
    if (current === generation && !failure.handled) reviewFailure.value = reviewError(failure)
  } finally { if (current === generation) reviewing.value = false }
}
watch(() => route.params.id, load, { immediate: true })
</script>

<template>
  <section>
    <h1>Результат</h1>
    <p v-if="loading">Загрузка…</p>
    <div v-else-if="error"><p role="alert">{{ error }}</p><button @click="load">Повторить</button></div>
    <template v-else-if="result">
      <h2 v-if="result.is_test">{{ result.score }} из {{ result.max_score }}, {{ result.percent }}%<template v-if="result.grade !== null">, оценка {{ result.grade }}</template></h2>
      <p class="plain-text">{{ result.message }}</p>
      <p v-if="result.is_test && result.better_than_percent !== null">Вы справились лучше, чем {{ result.better_than_percent }}% участников</p>
      <div v-if="result.block_results !== null && result.block_results" class="table-scroll">
        <table><caption>Результаты по блокам</caption><thead><tr><th>Блок</th><th>Баллы</th><th>Процент</th></tr></thead>
          <tbody><tr v-for="(block, index) in result.block_results" :key="block.block_id"><td>{{ block.title || `Блок ${index + 1}` }}</td><td>{{ block.score }} из {{ block.max_score }}</td><td>{{ block.percent }}%</td></tr></tbody>
        </table>
      </div>
      <section v-if="result.review"><h2>Разбор ответов</h2>
        <article v-for="(question, index) in result.review" :key="question.question_id" class="attempt-question">
          <h3>{{ index + 1 }}. {{ question.text }}</h3>
          <p>Баллы: {{ question.score }} из {{ question.max_points }}</p>
          <template v-if="question.your_options">
            <p>Ваш ответ:</p><p v-if="!question.your_options.length">Нет ответа</p>
            <ul><li v-for="option in question.your_options" :key="option.id" :class="question.correct_option_ids.includes(option.id) ? 'right-answer' : 'wrong-answer'">
              {{ option.text }} — {{ question.correct_option_ids.includes(option.id) ? 'верно' : 'неверно' }}
            </li></ul>
            <p>Правильный ответ:</p><ul><li v-for="option in question.correct_options" :key="option.id" class="right-answer">{{ option.text }}</li></ul>
          </template>
          <template v-else>
            <p class="plain-text" :class="question.score === question.max_points ? 'right-answer' : 'wrong-answer'">Ваш ответ: {{ question.your_text || 'Нет ответа' }} ({{ question.score === question.max_points ? 'верно' : 'неверно' }})</p>
            <p>Допустимые ответы:</p><ul><li v-for="text in question.correct_text_answers" :key="text" class="right-answer plain-text">{{ text }}</li></ul>
          </template>
        </article>
      </section>
      <section v-if="reviewMode !== 'hidden'" aria-live="polite">
        <h2>{{ reviewText.title }}</h2>
        <p v-if="reviewMode === 'text'" class="ai-review-text">{{ result.ai_review }}</p>
        <template v-else-if="reviewMode === 'button'">
          <p>{{ reviewText.warning }}</p>
          <p v-if="reviewing">{{ reviewText.waiting }}</p>
          <button :disabled="reviewing" @click="getReview">{{ reviewText.request }}</button>
        </template>
        <p v-else>{{ reviewText.anonymous }}</p>
        <p v-if="reviewFailure" role="alert">{{ reviewFailure }}</p>
      </section>
    </template>
    <div class="actions"><RouterLink to="/">На главную</RouterLink><RouterLink v-if="auth.user" to="/my/attempts">Мои прохождения</RouterLink></div>
    <p v-if="!auth.user"><RouterLink to="/register">Зарегистрируйтесь</RouterLink>, чтобы сохранять историю прохождений</p>
  </section>
</template>

<style scoped>
.ai-review-text { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
