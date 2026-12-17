import { collaborationText } from './collaboration.js'
import { safeRedirect } from './attempt.js'

export function isAdmin(user) { return !!user?.is_admin }

export function userRole(user) {
  if (!user) return 'guest'
  if (isAdmin(user)) return 'admin'
  return user.is_author ? 'author' : 'participant'
}

export function homePath(user) {
  return { guest: '/', participant: '/my/attempts', author: '/my/forms', admin: '/admin' }[userRole(user)]
}

export function homeLabel(user) {
  return { guest: 'На главную', participant: 'Мои прохождения', author: 'Мои опросы и тесты', admin: 'Администрирование' }[userRole(user)]
}

export function afterLoginPath(user, redirect) {
  return safeRedirect(redirect) || homePath(user)
}

export function accessMessage(user, meta = {}) {
  const role = userRole(user)
  if (meta.inviteOnly && role !== 'author') return collaborationText.inviteDenied
  if (meta.adminOnly && role !== 'admin') return 'Нет доступа'
  if ((meta.authorOnly || meta.formManager) && user && role !== 'author' && !(meta.formManager && role === 'admin')) return 'Доступ только для составителя'
  if (meta.participantOnly && user && role !== 'participant') return 'Доступ только для участника'
  if (meta.publicForm && role === 'admin') return 'Доступ только для участника'
  return ''
}

export const blockedAccountMessage = 'Аккаунт заблокирован. Обратитесь к администратору'
export function isBlockedAccount(error) {
  return [401, 403].includes(error.status) && error.detail === 'Аккаунт заблокирован'
}
export function isBlockedForm(error) {
  return error.status === 403 && error.detail === 'Форма недоступна'
}
