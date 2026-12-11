import { request } from './client.js'
import { useAuthStore } from '../stores/auth.js'

async function call(path, options = {}) {
  const auth = useAuthStore()
  return request(path, { ...options, token: auth.token })
}
export const getSummary = () => call('/admin/summary')
export const listUsers = params => call(`/admin/users?${new URLSearchParams(params)}`)
export const createUser = data => call('/admin/users', { method: 'POST', body: data })
export const blockUser = id => call(`/admin/users/${id}/block`, { method: 'POST' })
export const unblockUser = id => call(`/admin/users/${id}/unblock`, { method: 'POST' })
export const changeUserRole = (id, role) => call(`/admin/users/${id}/role`, { method: 'PUT', body: { role } })
export const resetUserPassword = (id, new_password) => call(`/admin/users/${id}/password`, { method: 'PUT', body: { new_password } })
export const deleteUser = id => call(`/admin/users/${id}`, { method: 'DELETE' })

export const listAdminForms = params => call(`/admin/forms?${new URLSearchParams(params)}`)
export const blockForm = (id, reason) => call(`/admin/forms/${id}/block`, { method: 'POST', body: { reason } })
export const unblockForm = id => call(`/admin/forms/${id}/unblock`, { method: 'POST' })
export const transferForm = (id, author_id) => call(`/admin/forms/${id}/transfer`, { method: 'POST', body: { author_id } })
export const copyForAuthor = (id, author_id) => call(`/admin/forms/${id}/copy-for-author`, { method: 'POST', body: { author_id } })
export const deleteAdminForm = id => call(`/admin/forms/${id}`, { method: 'DELETE' })
export const listAdminLibrary = params => call(`/admin/library?${new URLSearchParams(params)}`)
export const makeLibraryPrivate = id => call(`/admin/library/${id}/make-private`, { method: 'POST' })
export const deleteAdminLibrary = id => call(`/admin/library/${id}`, { method: 'DELETE' })
export const listActions = params => call(`/admin/actions?${new URLSearchParams(params)}`)
export const getActionTypes = () => call('/admin/action-types')

export const aiCheckForm = id => call(`/admin/forms/${id}/ai-check`, { method: 'POST' })
export const approveFormAi = id => call(`/admin/forms/${id}/approve-ai`, { method: 'POST' })
