import type { LoginRequest, RegisterRequest, TokenResponse, User } from '@/types/auth'
import { http } from './client'

/** API-001 用户注册（后端固定创建 user 角色） */
export async function register(payload: RegisterRequest): Promise<User> {
  const { data } = await http.post<User>('/auth/register', payload)
  return data
}

/** API-002 用户登录，返回短时效 JWT access token */
export async function login(payload: LoginRequest): Promise<TokenResponse> {
  const { data } = await http.post<TokenResponse>('/auth/login', payload)
  return data
}
