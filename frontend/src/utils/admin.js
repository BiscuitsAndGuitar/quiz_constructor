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

export function formStatus(form) {
  return form.is_blocked ? 'Заблокирована' : form.is_published ? 'Опубликована' : 'Черновик'
}
export function formActions(form) {
  return { block: !!form.is_published && !form.is_blocked, unblock: !!form.is_blocked }
}
export function libraryActions(block) { return { makePrivate: !!block.is_public } }
export function adminListParams(kind, filters = {}) {
  const { limit, offset, query } = userListParams(filters)
  const result = { limit, offset }
  if (kind !== 'actions' && query) result.query = query
  const booleanFields = kind === 'forms' ? ['is_test', 'is_published', 'is_blocked', 'is_ai_unchecked'] : kind === 'library' ? ['is_test', 'is_public'] : []
  for (const key of booleanFields) {
    if (filters[key] === true || filters[key] === 'true') result[key] = true
    if (filters[key] === false || filters[key] === 'false') result[key] = false
  }
  const idFields = kind === 'forms' ? ['author_id'] : kind === 'library' ? ['owner_id'] : ['admin_id', 'target_user_id', 'target_form_id']
  for (const key of idFields) {
    const value = Number(filters[key])
    if (Number.isSafeInteger(value) && value > 0) result[key] = value
  }
  if (kind === 'actions' && typeof filters.action === 'string' && filters.action.trim()) result.action = filters.action.trim()
  return result
}
export function statusFilters(status) {
  return { is_published: status === 'draft' ? false : status === 'published' ? true : '', is_blocked: status === 'blocked' ? true : status === 'published' ? false : '' }
}
export function selectedStatus(params) {
  return params.is_blocked ? 'blocked' : params.is_published === false ? 'draft' : params.is_published === true ? 'published' : ''
}
export function journalObjects(row) {
  const result = []
  if (row.target_user_id) result.push({ label: `Пользователь №${row.target_user_id}`, to: null })
  if (row.target_form_id) result.push({ label: `Форма №${row.target_form_id}`, to: `/forms/${row.target_form_id}/edit` })
  return result
}
export function adminDate(value) {
  if (!value) return '—'
  return new Date(/(Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`).toLocaleString('ru-RU')
}
