<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useAuthStore } from '../stores/auth.js'
import { getCoauthors, createInvite, revokeInvite, removeCoauthor } from '../api/collaboration.js'
import { collaborationText as text, invitePath, localDate } from '../utils/collaboration.js'
import { copyParticipantLink } from '../utils/formPublication.js'
import ConfirmDialog from './ConfirmDialog.vue'
const windowOrigin = () => window.location.origin
const props = defineProps({ formId: Number, role: String })
const emit = defineEmits(['close', 'left'])
const auth = useAuthStore(), dialog = ref(null), confirm = ref(null)
const data = ref(null), busy = ref(false), error = ref(''), copied = ref(false)
let active = true
onBeforeUnmount(() => { active = false })
async function run(action) {
  if (busy.value) return
  busy.value = true; error.value = ''; copied.value = false
  try { await action(); if (active) { const result = await getCoauthors(props.formId); if (active) data.value = result } }
  catch (failure) { if (active && !failure.handled) error.value = failure.message }
  finally { if (active) busy.value = false }
}
onMounted(() => { dialog.value.showModal(); run(async () => {}) })
function close() { if (!busy.value) emit('close') }
async function remove(id, self = false) {
  if (!await confirm.value.ask({ title: self ? text.leave : text.remove, message: self ? text.leaveConfirm : text.removeConfirm })) return
  await run(async () => { await removeCoauthor(props.formId, id); if (self && active) { active = false; emit('left') } })
}
async function copy() { copied.value = await copyParticipantLink(window.location.origin + invitePath(data.value.invite.code), navigator.clipboard) }
</script>
<template><dialog ref="dialog" :aria-label="text.title" @cancel.prevent="close" @click="($event.target === dialog) && close()">
<h2>{{ text.title }}</h2><button :disabled="busy" @click="close">{{ text.close }}</button>
<p v-if="error" role="alert">{{ error }}</p><p v-if="busy">Загрузка…</p>
<template v-if="data"><p>Владелец: {{ data.owner.name }}</p><ul><li v-for="person in data.coauthors" :key="person.user_id">
{{ person.name }} <button v-if="role === 'owner'" :disabled="busy" @click="remove(person.user_id)">{{ text.remove }}</button></li></ul>
<template v-if="role === 'owner'">
<button :disabled="busy" @click="run(() => createInvite(formId))">{{ text.create }}</button>
<template v-if="data.invite"><p class="plain-text">{{ windowOrigin() + invitePath(data.invite.code) }}</p><p>Действует до {{ localDate(data.invite.expires_at)?.toLocaleString('ru-RU') }}</p>
<button :disabled="busy" @click="copy">{{ text.copy }}</button><span v-if="copied">{{ text.copied }}</span>
<button :disabled="busy" @click="run(() => revokeInvite(formId))">{{ text.revoke }}</button></template>
</template><button v-if="role === 'coauthor'" :disabled="busy" @click="remove(auth.user.id, true)">{{ text.leave }}</button>
</template></dialog><ConfirmDialog ref="confirm" /></template>
