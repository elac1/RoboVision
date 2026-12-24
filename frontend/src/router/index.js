import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { public: true, title: '注册' },
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: { title: '工作台总览' },
      },
      {
        path: 'datasets',
        name: 'datasets',
        component: () => import('@/views/DatasetsView.vue'),
        meta: { title: '数据集管理' },
      },
      {
        path: 'experiments',
        name: 'experiments',
        component: () => import('@/views/ExperimentsView.vue'),
        meta: { title: '视觉实验' },
      },
      {
        path: 'camera',
        name: 'camera',
        component: () => import('@/views/LiveCameraView.vue'),
        meta: { title: '实时相机' },
      },
      {
        path: 'experiments/:id',
        name: 'experiment-detail',
        component: () => import('@/views/ExperimentDetailView.vue'),
        meta: { title: '实验详情' },
      },
      {
        path: 'users',
        name: 'users',
        component: () => import('@/views/UsersView.vue'),
        meta: { title: '用户管理', admin: true },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/dashboard',
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  const token = localStorage.getItem('rv_token')
  let user = null
  try {
    user = JSON.parse(localStorage.getItem('rv_user') || 'null')
  } catch {
    user = null
  }

  if (!to.meta.public && !token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if ((to.path === '/login' || to.path === '/register') && token) {
    return '/dashboard'
  }
  if (to.meta.admin && user?.role !== 'admin') {
    return '/dashboard'
  }
  document.title = to.meta.title
    ? `${to.meta.title} · RoboVision`
    : 'RoboVision · 视觉感知实验平台'
  return true
})

export default router
