import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router/index.js'
import './style.css'
import { setBlockedHandler } from './api/client.js'
import { useAuthStore } from './stores/auth.js'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)
setBlockedHandler(token => {
  const auth = useAuthStore(pinia)
  // Запоздавший ответ для старого токена не должен завершить новый вход.
  if (auth.token !== token) return
  auth.blockSession()
  if (auth.initialized) {
    const route = router.currentRoute.value
    void router.replace({ path: '/login', query: route.path === '/login' ? route.query : { redirect: route.fullPath } })
  }
})
app.use(router).mount('#app')
