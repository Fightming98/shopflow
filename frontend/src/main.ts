import { createApp } from 'vue'
import ElementPlus, { ElMessage } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import './styles/main.css'
import App from './App.vue'
import router from './router'
import { pinia } from './stores'
import { setUnauthorizedHandler } from './api/client'
import { useAuthStore } from './stores/auth'
import { useCartStore } from './stores/cart'

const app = createApp(App)
app.use(pinia)
app.use(router)
app.use(ElementPlus, { locale: zhCn })

/**
 * 统一处理 401 会话失效：
 * 清理 Pinia 登录态与购物车缓存，提示用户重新登录；
 * 若当前处于受保护页面，则带上 redirect 参数跳转登录页。
 * 并发 401 由 Axios 拦截器合并，只会触发一次该回调。
 */
setUnauthorizedHandler((code) => {
  const authStore = useAuthStore(pinia)
  const cartStore = useCartStore(pinia)
  authStore.handleUnauthorized()
  cartStore.reset()

  const message = code === 'TOKEN_EXPIRED' ? '登录已过期，请重新登录' : '登录状态已失效，请重新登录'
  ElMessage.warning({ message, grouping: true })

  const current = router.currentRoute.value
  const isProtectedRoute = current.matched.some(
    (record) => record.meta.requiresAuth || record.meta.requiresAdmin,
  )
  if (isProtectedRoute) {
    void router.replace({ name: 'login', query: { redirect: current.fullPath } })
  }
})

app.mount('#app')
