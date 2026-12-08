import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { restoreSession } from '../utils/session.js'
import { homePath as roleHomePath, blockedAccountMessage } from '../utils/access.js'
import * as authApi from '../api/auth.js'

const storageKey = 'quiz_access_token'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const token = ref('')
  const initialized = ref(false)
  const initializationError = ref('')
  const logoutRequested = ref(false)
  const blockedMessage = ref('')
  const sessionExpired = ref(false)
  const homePath = computed(() => roleHomePath(user.value))
  let initialization = null

  function saveToken(value) {
    token.value = value
    try {
      if (value) localStorage.setItem(storageKey, value)
      else localStorage.removeItem(storageKey)
    } catch {
      // Если хранилище недоступно, вход действует до закрытия или обновления страницы.
    }
  }

  function logout() {
    blockedMessage.value = ''
    saveToken('')
    user.value = null
    initializationError.value = ''
  }

  function blockSession() {
    logout()
    blockedMessage.value = blockedAccountMessage
  }

  function handleUnauthorized(requestToken, blocked) {
    // Ответ старого запроса не должен завершать новую сессию.
    if (token.value !== requestToken) return false
    if (blocked) blockSession()
    else logout()
    sessionExpired.value = true
    return true
  }

  function takeBlockedMessage() {
    const message = blockedMessage.value
    blockedMessage.value = ''
    return message
  }

  async function login(data) {
    const result = await authApi.login(data)
    sessionExpired.value = false
    saveToken(result.access_token)
    user.value = result.user
    blockedMessage.value = ''
    initializationError.value = ''
    initialized.value = true
  }

  async function register(data) {
    await authApi.register(data)
    try {
      await login({ email: data.email, password: data.password })
    } catch {
      // Регистрация уже состоялась: повторно отправлять её не нужно.
      throw new Error('Аккаунт создан, но войти автоматически не удалось. Перейдите на страницу входа.')
    }
  }

  async function loadUser() {
    const result = await restoreSession(token.value, authApi.getMe)
    if (result.blocked) blockSession()
    else if (result.expired) logout()
    else {
      user.value = result.user
      initializationError.value = result.error
    }
  }

  async function initialize() {
    if (initialized.value) return
    if (initialization) return initialization
    try {
      token.value = localStorage.getItem(storageKey) || ''
    } catch {
      token.value = ''
    }
    initialization = loadUser().finally(() => {
      initialized.value = true
      initialization = null
    })
    return initialization
  }

  return { handleUnauthorized, sessionExpired, takeBlockedMessage, user, token, blockedMessage, blockSession, initialized, initializationError, logoutRequested, homePath, login, register, logout, initialize, loadUser }
})
