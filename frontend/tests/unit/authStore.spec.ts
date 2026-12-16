import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { ApiError } from '@/utils/error'
import type { User } from '@/types/auth'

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

import { useAuthStore } from '@/stores/auth'

const normalUser: User = {
  id: 7,
  email: 'user@example.com',
  nickname: '普通用户',
  role: 'user',
  created_at: '2026-01-15T08:30:00Z',
}

const adminUser: User = {
  id: 1,
  email: 'admin@example.com',
  nickname: '管理员',
  role: 'admin',
  created_at: '2026-01-01T00:00:00Z',
}

const TOKEN_KEY = 'shopflow_access_token'

beforeEach(() => {
  setActivePinia(createPinia())
  loginMock.mockReset()
  registerMock.mockReset()
  getMeMock.mockReset()
  sessionStorage.clear()
  localStorage.clear()
})

describe('用户认证 Store', () => {
  it('初始状态未登录且不读取 localStorage 中的长期 token', () => {
    localStorage.setItem(TOKEN_KEY, 'should-not-be-used')
    const store = useAuthStore()
    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.isAdmin).toBe(false)
  })

  it('登录成功后保存 token 到 sessionStorage，并以 /users/me 返回的角色为准', async () => {
    loginMock.mockResolvedValue({ access_token: 'jwt-admin', token_type: 'bearer', expires_in: 1800 })
    getMeMock.mockResolvedValue(adminUser)
    const store = useAuthStore()

    await store.login({ email: 'admin@example.com', password: 'Passw0rd123' })

    expect(loginMock).toHaveBeenCalledWith({
      email: 'admin@example.com',
      password: 'Passw0rd123',
    })
    expect(getMeMock).toHaveBeenCalledTimes(1)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBe('jwt-admin')
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull()
    expect(store.token).toBe('jwt-admin')
    expect(store.user).toEqual(adminUser)
    expect(store.isAuthenticated).toBe(true)
    expect(store.isAdmin).toBe(true)
    expect(store.initialized).toBe(true)
    expect(store.sessionExpired).toBe(false)
  })

  it('普通用户登录后 isAdmin 为 false', async () => {
    loginMock.mockResolvedValue({ access_token: 'jwt-user', token_type: 'bearer', expires_in: 1800 })
    getMeMock.mockResolvedValue(normalUser)
    const store = useAuthStore()

    await store.login({ email: 'user@example.com', password: 'Passw0rd123' })

    expect(store.isAuthenticated).toBe(true)
    expect(store.isAdmin).toBe(false)
  })

  it('登录后获取用户信息失败时清理半登录状态', async () => {
    loginMock.mockResolvedValue({ access_token: 'jwt-bad', token_type: 'bearer', expires_in: 1800 })
    getMeMock.mockRejectedValue(
      new ApiError({ status: 401, code: 'TOKEN_EXPIRED', message: '登录已过期，请重新登录' }),
    )
    const store = useAuthStore()

    await expect(
      store.login({ email: 'user@example.com', password: 'Passw0rd123' }),
    ).rejects.toMatchObject({ code: 'TOKEN_EXPIRED' })

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('注册调用注册接口且不会自动登录', async () => {
    registerMock.mockResolvedValue(normalUser)
    const store = useAuthStore()

    const created = await store.register({
      email: 'user@example.com',
      password: 'Passw0rd123',
      nickname: '普通用户',
    })

    expect(registerMock).toHaveBeenCalledWith({
      email: 'user@example.com',
      password: 'Passw0rd123',
      nickname: '普通用户',
    })
    expect(created).toEqual(normalUser)
    expect(store.token).toBeNull()
    expect(store.isAuthenticated).toBe(false)
  })

  it('restoreSession 检测到 sessionStorage 中的 token 后重新调用 /users/me', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'jwt-restored')
    getMeMock.mockResolvedValue(normalUser)
    const store = useAuthStore()

    await store.restoreSession()

    expect(getMeMock).toHaveBeenCalledTimes(1)
    expect(store.token).toBe('jwt-restored')
    expect(store.user).toEqual(normalUser)
    expect(store.isAuthenticated).toBe(true)
    expect(store.initialized).toBe(true)
  })

  it('restoreSession 并发调用只请求一次 /users/me', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'jwt-restored')
    getMeMock.mockResolvedValue(normalUser)
    const store = useAuthStore()

    await Promise.all([store.restoreSession(), store.restoreSession(), store.restoreSession()])

    expect(getMeMock).toHaveBeenCalledTimes(1)
    expect(store.isAuthenticated).toBe(true)
  })

  it('无 token 时 restoreSession 不请求后端直接完成初始化', async () => {
    const store = useAuthStore()
    await store.restoreSession()
    expect(getMeMock).not.toHaveBeenCalled()
    expect(store.initialized).toBe(true)
    expect(store.isAuthenticated).toBe(false)
  })

  it('退出登录清空 Pinia 状态与 sessionStorage', async () => {
    sessionStorage.setItem(TOKEN_KEY, 'jwt-user')
    getMeMock.mockResolvedValue(normalUser)
    const store = useAuthStore()
    await store.restoreSession()
    expect(store.isAuthenticated).toBe(true)

    store.logout()

    expect(store.token).toBeNull()
    expect(store.user).toBeNull()
    expect(store.isAuthenticated).toBe(false)
    expect(store.sessionExpired).toBe(false)
    expect(sessionStorage.getItem(TOKEN_KEY)).toBeNull()
  })
})
