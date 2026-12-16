export type UserRole = 'user' | 'admin'

/** API-003 / API-001 返回的用户结构（绝不含密码或 password_hash） */
export interface User {
  id: number
  email: string
  nickname: string
  role: UserRole
  created_at: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  nickname: string
}

/** API-002 登录响应 */
export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
}
