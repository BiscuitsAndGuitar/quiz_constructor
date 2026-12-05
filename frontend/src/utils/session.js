import { isBlockedAccount } from './access.js'
export const sessionUnavailableMessage = 'Не удалось связаться с сервером. Попробуйте ещё раз'

export async function restoreSession(token, getMe) {
  if (!token) return { user: null, expired: false, error: '' }
  try {
    return { user: await getMe(token), expired: false, error: '' }
  } catch (error) {
    // Только подтверждённый сервером 401 означает, что токен больше не действует.
    if (error.status === 401 && isBlockedAccount(error)) return { user: null, expired: true, error: '', blocked: true }
    if (error.status === 401) return { user: null, expired: true, error: '' }
    return { user: null, expired: false, error: sessionUnavailableMessage }
  }
}
