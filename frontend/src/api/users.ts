import type { User } from '@/types/auth'
import { http } from './client'

/** API-003 获取当前登录用户信息，角色以数据库当前值为准 */
export async function getCurrentUser(): Promise<User> {
  const { data } = await http.get<User>('/users/me')
  return data
}
