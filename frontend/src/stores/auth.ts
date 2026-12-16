import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as authApi from '@/api/auth'
import { getCurrentUser } from '@/api/users'
import { ApiError } from '@/utils/error'
import { clearStoredToken, getStoredToken, setStoredToken } from '@/utils/token'
import type { LoginRequest, RegisterRequest, User } from '@/types/auth'

/**
 * 用户认证状态管理。
 * - token 仅保存在 sessionStorage，页面刷新后从 sessionStorage 恢复；
 * - 恢复后必须调用 /users/me 重新核实身份与角色，不信任前端缓存的 role；
 * - 后端无 refresh token，token 过期或无效时直接清空登录态并引导重新登录。
 */
export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getStoredToken())
  const user = ref<User | null>(null)
  /** 是否已完成首次会话恢复（无论是否登录成功），路由守卫依赖该标记避免重复请求 */
  const initialized = ref(false)
  const loading = ref(false)
  /** 标记当前登出是否由 401 会话失效触发，避免路由守卫与拦截器重复弹窗 */
  const sessionExpired = ref(false)

  let restorePromise: Promise<void> | null = null

  const isAuthenticated = computed(() => Boolean(token.value && user.value))
  /** 管理员身份完全以 /users/me 返回的数据库当前角色为准 */
  const isAdmin = computed(() => user.value?.role === 'admin')
  const displayName = computed(() => user.value?.nickname || user.value?.email || '')

  function applyToken(accessToken: string): void {
    token.value = accessToken
    setStoredToken(accessToken)
  }

  function clearAuth(): void {
    token.value = null
    user.value = null
    clearStoredToken()
  }

  /** 登录：先获取 JWT，再立即调用 /users/me 获取当前用户与角色 */
  async function login(payload: LoginRequest): Promise<User> {
    loading.value = true
    try {
      const tokenResponse = await authApi.login(payload)
      applyToken(tokenResponse.access_token)
      try {
        const currentUser = await getCurrentUser()
        user.value = currentUser
      } catch (error) {
        // 获取用户信息失败时不能保留半登录状态
        clearAuth()
        throw error
      }
      sessionExpired.value = false
      initialized.value = true
      return user.value
    } finally {
      loading.value = false
    }
  }

  /** 注册：后端固定创建普通用户，不允许选择管理员角色 */
  async function register(payload: RegisterRequest): Promise<User> {
    return authApi.register(payload)
  }

  /**
   * 页面刷新后恢复会话：存在 token 时调用 /users/me 重新核实身份。
   * 并发调用（路由守卫与组件同时触发）复用同一个 Promise，避免重复请求。
   */
  async function restoreSession(): Promise<void> {
    if (initialized.value) return
    if (restorePromise) return restorePromise
    restorePromise = (async () => {
      if (!token.value) {
        initialized.value = true
        restorePromise = null
        return
      }
      try {
        user.value = await getCurrentUser()
      } catch (error) {
        // 401/403 等鉴权失败必须清除本地登录态；网络异常保留 token 但用户未核实，视为未登录
        if (error instanceof ApiError && (error.status === 401 || error.code === 'ACCOUNT_DISABLED')) {
          clearAuth()
        } else {
          user.value = null
        }
      } finally {
        initialized.value = true
        restorePromise = null
      }
    })()
    return restorePromise
  }

  /** 401 拦截器回调：立即清空登录态，标记会话过期 */
  function handleUnauthorized(): void {
    clearAuth()
    initialized.value = true
    sessionExpired.value = true
  }

  /** 主动退出登录：后端无黑名单，仅清理本地会话状态 */
  function logout(): void {
    clearAuth()
    initialized.value = true
    sessionExpired.value = false
  }

  return {
    token,
    user,
    initialized,
    loading,
    sessionExpired,
    isAuthenticated,
    isAdmin,
    displayName,
    login,
    register,
    restoreSession,
    handleUnauthorized,
    logout,
  }
})
