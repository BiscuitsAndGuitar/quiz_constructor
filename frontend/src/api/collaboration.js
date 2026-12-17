import { request } from './client.js'
import { useAuthStore } from '../stores/auth.js'
const call = (path, method = 'GET') => request(path, { method, token: useAuthStore().token })
export const acquireForm = id => call(`/forms/${id}/lock`, 'POST')
export const releaseForm = id => call(`/forms/${id}/lock`, 'DELETE')
export const forceReleaseForm = id => call(`/forms/${id}/lock/force-release`, 'POST')
export const getCoauthors = id => call(`/forms/${id}/coauthors`)
export const createInvite = id => call(`/forms/${id}/invite-link`, 'POST')
export const revokeInvite = id => call(`/forms/${id}/invite-link`, 'DELETE')
export const removeCoauthor = (id, userId) => call(`/forms/${id}/coauthors/${userId}`, 'DELETE')
export const getInvite = code => call(`/invites/${encodeURIComponent(code)}`)
export const acceptInvite = code => call(`/invites/${encodeURIComponent(code)}/accept`, 'POST')
