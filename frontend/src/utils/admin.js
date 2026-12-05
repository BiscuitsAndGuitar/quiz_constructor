export const pageSize = 50
export const roleLabels = { participant: 'Участник', author: 'Составитель', admin: 'Администратор' }
export function roleLabel(role) { return roleLabels[role] || 'Неизвестная роль' }
export function userState(user) {
  if (user.is_deleted) return 'Удалён'
  return user.is_blocked ? 'Заблокирован' : 'Активен'
}
export function userListParams(filters = {}) {
  const result = { limit: pageSize, offset: 0 }
  const offset = Number(filters.offset)
  if (Number.isSafeInteger(offset) && offset >= 0) result.offset = Math.floor(offset / pageSize) * pageSize
  if (typeof filters.query === 'string' && filters.query.trim()) result.query = filters.query.trim()
  if (Object.hasOwn(roleLabels, filters.role)) result.role = filters.role
  if (filters.is_blocked === true || filters.is_blocked === 'true') result.is_blocked = true
  if (filters.is_blocked === false || filters.is_blocked === 'false') result.is_blocked = false
  if (filters.include_deleted === true || filters.include_deleted === 'true') result.include_deleted = true
  return result
}
export function userListQuery(filters) {
  const { limit, offset, ...query } = userListParams(filters)
  if (offset) query.offset = offset
  return query
}
export function pagination(total, offset) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  const lastOffset = (pages - 1) * pageSize
  const currentOffset = Math.min(userListParams({ offset }).offset, lastOffset)
  return { page: currentOffset / pageSize + 1, pages, lastOffset,
    previous: Math.max(0, currentOffset - pageSize), next: currentOffset + pageSize,
    hasPrevious: currentOffset > 0, hasNext: currentOffset + pageSize < total }
}
export function protectionReason(user, currentUserId) {
  return user.id === currentUserId ? 'Нельзя заблокировать или удалить самого себя' : ''
}
