import { request } from './client.js'
import { useAuthStore } from '../stores/auth.js'

async function call(path, options = {}) {
  const auth = useAuthStore()
  try { return await request(path, { ...options, token: auth.token }) }
  catch (error) {
    if (error.status === 401 && !error.handled) auth.logout()
    throw error
  }
}
export const getSummary = () => call('/admin/summary')
export const listUsers = params => call(`/admin/users?${new URLSearchParams(params)}`)
export const createUser = data => call('/admin/users', { method: 'POST', body: data })
export const blockUser = id => call(`/admin/users/${id}/block`, { method: 'POST' })
export const unblockUser = id => call(`/admin/users/${id}/unblock`, { method: 'POST' })
export const changeUserRole = (id, role) => call(`/admin/users/${id}/role`, { method: 'PUT', body: { role } })
export const resetUserPassword = (id, new_password) => call(`/admin/users/${id}/password`, { method: 'PUT', body: { new_password } })
export const deleteUser = id => call(`/admin/users/${id}`, { method: 'DELETE' })
