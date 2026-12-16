/**
 * JWT access token 的会话级存储封装。
 * 仅使用 sessionStorage 保存 access token，不保存密码或其他敏感信息；
 * 注意 sessionStorage 只是降低持久化风险，并不能防御 XSS。
 */
const TOKEN_STORAGE_KEY = 'shopflow_access_token'

export function getStoredToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    // 浏览器禁用存储或隐私模式时退化为无 token 状态，由用户重新登录。
    return null
  }
}

export function setStoredToken(token: string): void {
  try {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token)
  } catch {
    // 存储不可用时仍保留 Pinia 内存中的 token，当前会话可继续使用。
  }
}

export function clearStoredToken(): void {
  try {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // 忽略存储清理异常，内存状态仍会被调用方清除。
  }
}
