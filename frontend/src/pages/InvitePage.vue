<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getInvite, acceptInvite } from '../api/collaboration.js'
import { collaborationText as text, inviteError, setInviteNotice } from '../utils/collaboration.js'
const route = useRoute(), router = useRouter()
const info = ref(null), error = ref(''), busy = ref(false), loading = ref(true)
let generation = 0
onBeforeUnmount(() => generation++)
async function load() {
  const current = ++generation; info.value = null; error.value = ''; loading.value = true
  try { const data = await getInvite(route.params.code); if (current === generation) info.value = data }
  catch (failure) { if (current === generation && !failure.handled) error.value = inviteError(failure) }
  finally { if (current === generation) loading.value = false }
}
async function accept() {
  if (busy.value) return
  const current = generation; busy.value = true
  try {
    await acceptInvite(route.params.code)
    if (current !== generation) return
    setInviteNotice(info.value.is_published); await router.push('/my/forms')
  } catch (failure) { if (current === generation && !failure.handled) error.value = inviteError(failure) }
  finally { if (current === generation) busy.value = false }
}
watch(() => route.params.code, load, { immediate: true })
</script>
<template><section><h1>Приглашение соавтора</h1><p v-if="loading">Загрузка…</p>
<template v-else-if="error"><p role="alert">{{ error }}</p><RouterLink to="/my/forms">{{ text.list }}</RouterLink></template>
<template v-else-if="info"><p>Вас приглашают стать соавтором формы «{{ info.form_title }}» ({{ info.is_test ? 'тест' : 'опрос' }}). Владелец: {{ info.owner_name }}</p>
<button :disabled="busy" @click="accept">{{ text.accept }}</button> <RouterLink to="/my/forms">{{ text.reject }}</RouterLink></template>
</section></template>
