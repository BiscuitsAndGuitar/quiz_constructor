import InvitePage from '../pages/InvitePage.vue'
import AdminFormsPage from '../pages/AdminFormsPage.vue'
import AdminLibraryPage from '../pages/AdminLibraryPage.vue'
import AdminActionsPage from '../pages/AdminActionsPage.vue'
import AdminLayout from '../pages/AdminLayout.vue'
import AdminSummaryPage from '../pages/AdminSummaryPage.vue'
import AdminUsersPage from '../pages/AdminUsersPage.vue'
import PasswordPage from '../pages/PasswordPage.vue'
import { accessMessage } from '../utils/access.js'
import { createRouter, createWebHistory } from 'vue-router'
import HomePage from '../pages/HomePage.vue'
import LoginPage from '../pages/LoginPage.vue'
import RegisterPage from '../pages/RegisterPage.vue'
import MyFormsPage from '../pages/MyFormsPage.vue'
import FormEditorPage from '../pages/FormEditorPage.vue'
import FormStatisticsPage from '../pages/FormStatisticsPage.vue'
import LibraryPage from '../pages/LibraryPage.vue'
import MyAttemptsPage from '../pages/MyAttemptsPage.vue'
import NotFoundPage from '../pages/NotFoundPage.vue'
import { useAuthStore } from '../stores/auth.js'
import PublicFormPage from '../pages/PublicFormPage.vue'
import AttemptPage from '../pages/AttemptPage.vue'
import AttemptResultPage from '../pages/AttemptResultPage.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: HomePage },
    { path: '/invite/:code', component: InvitePage, meta: { requiresAuth: true, inviteOnly: true } },
    { path: '/f/:code', component: PublicFormPage, meta: { publicForm: true } },
    { path: '/attempt/:id', component: AttemptPage, meta: { participantOnly: true } },
    { path: '/attempt/:id/result', component: AttemptResultPage, meta: { participantOnly: true } },
    { path: '/login', component: LoginPage, meta: { guestOnly: true } },
    { path: '/register', component: RegisterPage, meta: { guestOnly: true } },
    { path: '/my/forms', component: MyFormsPage, meta: { requiresAuth: true, authorOnly: true } },
    { path: '/library', component: LibraryPage, meta: { requiresAuth: true, authorOnly: true } },
    { path: '/forms/:id/edit', component: FormEditorPage, meta: { requiresAuth: true, formManager: true } },
    { path: '/forms/:id/stats', component: FormStatisticsPage, meta: { requiresAuth: true, formManager: true } },
    { path: '/my/attempts', component: MyAttemptsPage, meta: { requiresAuth: true, participantOnly: true } },
    { path: '/account/password', component: PasswordPage, meta: { requiresAuth: true } },
    { path: '/admin', component: AdminLayout, meta: { adminOnly: true }, children: [
      { path: '', component: AdminSummaryPage },
      { path: 'users', component: AdminUsersPage },
      { path: 'actions', component: AdminActionsPage },
      { path: 'library', component: AdminLibraryPage },
      { path: 'forms', component: AdminFormsPage },
    ] },
    { path: '/:pathMatch(.*)*', component: NotFoundPage },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const restoring = !auth.initialized
  await auth.initialize()
  if (restoring && auth.blockedMessage && to.path !== '/login') return { path: '/login', query: { redirect: to.fullPath } }
  if (auth.initializationError) return
  if (to.path === '/' && auth.logoutRequested) auth.logout()
  if (!auth.user && (to.meta.requiresAuth || to.path.startsWith('/my/'))) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (auth.user && to.meta.guestOnly) return auth.homePath
  // App не монтирует запрещённую страницу, поэтому её запросы не выполняются.
  to.meta.accessDenied = accessMessage(auth.user, to.meta)
})

export default router
