import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '@/utils/error'
import { useAuthStore } from '@/stores/auth'

const { loginMock, registerMock, getMeMock } = vi.hoisted(() => ({
  loginMock: vi.fn(),
  registerMock: vi.fn(),
  getMeMock: vi.fn(),
}))

vi.mock('@/api/auth', () => ({
  login: loginMock,
  register: registerMock,
}))

vi.mock('@/api/users', () => ({
  getCurrentUser: getMeMock,
}))

const TOKEN_KEY = 'shopflow_access_token'

beforeEach(() => {
  setActivePinia(createPinia())
  loginMock.mockReset()
  registerMock.mockReset()
  getMeMock.mockReset()
  sessionStorage.clear()
})

describe('Token 过期与失效处理', () => {
  it('页面刷新恢复会话时 token 过期：清除本地 token 并回到未登录状态', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'expired-token')
    getMeMock.mockRejectedValue(
      new ApiError({ status: 401, code: 'TOKEN_EXPIRED', message: '登录已过期，请重新登录' }),
    )
    const store = useAuthStore()

    await store.restoreSession()

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.initialized).toBe(true)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('刷新恢复时 token 无效（401 NOT_AUTHENTICATED）：同样清除登录状态', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'invalid-token')
    getMeMock.mockRejectedValue(
      new ApiError({ status: 401, code: 'NOT_AUTHENTICATED', message: '请先登录后再继续操作' }),
    )
    const store = useAuthStore()

    await store.restoreSession()

    expect(store.isAuthenticated).toBe(false)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('登录后任意请求触发 401：handleUnauthorized 立即清空登录态并标记会话过期', async () => {
    loginMock.mockResolvedValue({ access_token: 'jwt-user', token_type: 'bearer', expires_in: 1800 })
    getMeMock.mockResolvedValue({
      id: 7,
      email: 'user@example.com',
      nickname: '普通用户',
      role: 'user',
      created_at: '2026-01-15T08:30:00Z',
    })
    const store = useAuthStore()
    await store.login({ email: 'user@example.com', password: 'Passw0rd123' })
    expect(store.isAuthenticated).toBe(true)

    store.handleUnauthorized()

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.sessionExpired).toBe(true)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('重新登录成功后重置 sessionExpired 标记', async () => {
    const store = useAuthStore()
    store.handleUnauthorized()
    expect(store.sessionExpired).toBe(true)

    loginMock.mockResolvedValue({ access_token: 'jwt-new', token_type: 'bearer', expires_in: 1800 })
    getMeMock.mockResolvedValue({
      id: 7,
      email: 'user@example.com',
      nickname: '普通用户',
      role: 'user',
      created_at: '2026-01-15T08:30:00Z',
    })
    await store.login({ email: 'user@example.com', password: 'Passw0rd123' })

    expect(store.sessionExpired).toBe(false)
    expect(store.isAuthenticated).toBe(true)
  })

  it('网络异常（非 401）不清除 token，但不视为已认证', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'jwt-user')
    getMeMock.mockRejectedValue(
      new ApiError({ status: 0, code: 'NETWORK_ERROR', message: '网络连接失败' }),
    )
    const store = useAuthStore()

    await store.restoreSession()

    expect(store.token).toBe('jwt-user')
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBe('jwt-user')
  })
})
