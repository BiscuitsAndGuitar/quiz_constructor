import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router/index.js'
import './style.css'
import { setUnauthorizedHandler } from './api/client.js'
import { useAuthStore } from './stores/auth.js'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
setUnauthorizedHandler((token, blocked) => {
  const auth = useAuthStore(pinia)
  if (!auth.handleUnauthorized(token, blocked)) return
  if (auth.initialized) {
    const route = router.currentRoute.value
    void router.replace({ path: '/login', query: route.path === '/login' ? route.query : { redirect: route.fullPath } })
  }
})
app.use(router).mount('#app')
