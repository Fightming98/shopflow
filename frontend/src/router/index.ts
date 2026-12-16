import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { pinia } from '@/stores'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    /** 页面标题，用于浏览器标签与后台面包屑 */
    title?: string
    /** 需要登录后才能访问 */
    requiresAuth?: boolean
    /** 需要管理员角色；后端仍负责最终权限校验 */
    requiresAdmin?: boolean
    /** 仅未登录用户可访问（登录/注册页） */
    guestOnly?: boolean
  }
}

const MainLayout = () => import('@/layouts/MainLayout.vue')
const AdminLayout = () => import('@/layouts/AdminLayout.vue')

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior(_to, _from, savedPosition) {
    return savedPosition ?? { top: 0 }
  },
  routes: [
    {
      path: '/',
      component: MainLayout,
      children: [
        {
          path: '',
          name: 'home',
          component: () => import('@/views/home/HomeView.vue'),
          meta: { title: '首页' },
        },
        {
          path: 'products',
          name: 'products',
          component: () => import('@/views/products/ProductListView.vue'),
          meta: { title: '全部商品' },
        },
        {
          path: 'products/:id',
          name: 'product-detail',
          component: () => import('@/views/products/ProductDetailView.vue'),
          meta: { title: '商品详情' },
        },
        {
          path: 'login',
          name: 'login',
          component: () => import('@/views/auth/LoginView.vue'),
          meta: { title: '用户登录', guestOnly: true },
        },
        {
          path: 'register',
          name: 'register',
          component: () => import('@/views/auth/RegisterView.vue'),
          meta: { title: '用户注册', guestOnly: true },
        },
        {
          path: 'cart',
          name: 'cart',
          component: () => import('@/views/cart/CartView.vue'),
          meta: { title: '购物车', requiresAuth: true },
        },
        {
          path: 'checkout',
          name: 'checkout',
          component: () => import('@/views/checkout/CheckoutView.vue'),
          meta: { title: '订单结算', requiresAuth: true },
        },
        {
          path: 'orders',
          name: 'orders',
          component: () => import('@/views/orders/OrderListView.vue'),
          meta: { title: '我的订单', requiresAuth: true },
        },
        {
          path: 'orders/:id',
          name: 'order-detail',
          component: () => import('@/views/orders/OrderDetailView.vue'),
          meta: { title: '订单详情', requiresAuth: true },
        },
      ],
    },
    {
      path: '/admin',
      component: AdminLayout,
      meta: { requiresAuth: true, requiresAdmin: true },
      children: [
        {
          path: '',
          name: 'admin-dashboard',
          component: () => import('@/views/admin/DashboardView.vue'),
          meta: { title: '后台首页', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'products',
          name: 'admin-products',
          component: () => import('@/views/admin/ProductManageView.vue'),
          meta: { title: '商品管理', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'products/new',
          name: 'admin-product-new',
          component: () => import('@/views/admin/ProductFormView.vue'),
          meta: { title: '新增商品', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'products/:id/edit',
          name: 'admin-product-edit',
          component: () => import('@/views/admin/ProductFormView.vue'),
          meta: { title: '编辑商品', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'categories',
          name: 'admin-categories',
          component: () => import('@/views/admin/CategoryManageView.vue'),
          meta: { title: '分类管理', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'inventory',
          name: 'admin-inventory',
          component: () => import('@/views/admin/InventoryView.vue'),
          meta: { title: '库存管理', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'orders',
          name: 'admin-orders',
          component: () => import('@/views/admin/OrderManageView.vue'),
          meta: { title: '订单管理', requiresAuth: true, requiresAdmin: true },
        },
        {
          path: 'orders/:id',
          name: 'admin-order-detail',
          component: () => import('@/views/admin/AdminOrderDetailView.vue'),
          meta: { title: '订单详情', requiresAuth: true, requiresAdmin: true },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
      meta: { title: '页面不存在' },
    },
  ],
})

/**
 * 全局路由守卫：仅做前端 UX 控制（登录态与角色可见性），
 * 真正的权限边界始终由 FastAPI 后端校验。
 */
router.beforeEach(async (to) => {
  const authStore = useAuthStore(pinia)
  // 首次进入或刷新页面时先确认会话（有 token 会调用 /users/me 核实身份与角色）
  await authStore.restoreSession()

  if ((to.meta.requiresAuth || to.meta.requiresAdmin) && !authStore.isAuthenticated) {
    // 会话过期已由 401 拦截器提示过，这里不重复弹窗
    if (!authStore.sessionExpired) {
      ElMessage.warning({ message: '请先登录后再继续操作', grouping: true })
    }
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requiresAdmin && !authStore.isAdmin) {
    ElMessage.error({ message: '您没有访问管理后台的权限', grouping: true })
    return { name: 'home' }
  }

  if (to.meta.guestOnly && authStore.isAuthenticated) {
    return { name: 'home' }
  }

  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} - ShopFlow` : 'ShopFlow 商城'
})

export default router
