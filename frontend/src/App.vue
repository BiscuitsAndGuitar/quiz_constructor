<script setup>
import { ref } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import AppHeader from './components/AppHeader.vue'
import NoAccessPage from './pages/NoAccessPage.vue'
import { useAuthStore } from './stores/auth.js'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const retrying = ref(false)
async function retry() {
  if (retrying.value) return
  retrying.value = true
  try {
    await auth.loadUser()
    if (!auth.initializationError) {
      // Повторяем проверки доступа для исходного адреса, включая query и hash.
      await router.replace({ path: route.path, query: route.query, hash: route.hash, force: true })
    }
  } finally { retrying.value = false }
}
</script>

<template>
  <AppHeader v-if="!auth.initializationError && !retrying" />
  <main>
    <div v-if="auth.initializationError || retrying" role="alert" class="error">
      <p>{{ retrying ? 'Загрузка…' : auth.initializationError }}</p><button :disabled="retrying" @click="retry">Повторить</button>
    </div>
    <NoAccessPage v-else-if="route.meta.accessDenied" :message="route.meta.accessDenied" />
    <RouterView v-else />
  </main>
</template>
