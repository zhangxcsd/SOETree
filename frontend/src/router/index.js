import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../store/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../views/Login.vue'), meta: { public: true } },
  {
    path: '/',
    component: () => import('../layouts/MainLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/home' },
      { path: 'home', name: 'Home', component: () => import('../views/Home.vue') },
      { path: 'group1', name: 'Group1', component: () => import('../views/Group1List.vue') },
      { path: 'import/equity', name: 'ImportEquity', component: () => import('../views/ImportEquity.vue') },
      { path: 'batch', name: 'Batch', component: () => import('../views/BatchRun.vue') },
      { path: 'hierarchy', name: 'Hierarchy', component: () => import('../views/HierarchyList.vue') },
      { path: 'manual', name: 'ManualEntry', component: () => import('../views/ManualEntry.vue'), meta: { requireAdminOrEntry: true } },
      { path: 'tree', name: 'OrgTree', component: () => import('../views/OrgTree.vue') },
      { path: 'history', name: 'History', component: () => import('../views/HistoryCompare.vue') },
      { path: 'users', name: 'UserMgmt', component: () => import('../views/UserMgmt.vue'), meta: { requireAdmin: true } }
    ]
  }
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to, from, next) => {
  const store = useUserStore()
  if (to.meta.public) {
    if (store.token && to.path === '/login') return next('/')
    return next()
  }
  if (to.meta.requiresAuth && !store.token) {
    return next('/login')
  }
  if (to.meta.requireAdmin && store.role !== 'admin') {
    return next('/home')
  }
  if (to.meta.requireAdminOrEntry && store.role !== 'admin' && store.role !== 'entry') {
    return next('/home')
  }
  next()
})

export default router
