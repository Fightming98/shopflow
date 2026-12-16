/**
 * 表单校验规则：尽量与后端 Pydantic 校验保持一致，
 * 前端校验用于即时 UX 反馈，最终有效性仍以后端 422/409 响应为准。
 */
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function isValidEmail(value: string): boolean {
  return value.length <= 255 && EMAIL_PATTERN.test(value)
}

/** 密码 8–64 位，至少包含一个英文字母和一个数字（与后端规则一致） */
export function isValidPassword(value: string): boolean {
  if (value.length < 8 || value.length > 64) return false
  return /[A-Za-z]/.test(value) && /[0-9]/.test(value)
}

/** 昵称 1–50 字符，去除首尾空白后不能为空 */
export function isValidNickname(value: string): boolean {
  const trimmed = value.trim()
  return trimmed.length >= 1 && trimmed.length <= 50
}

/** 收货地址 1–255 字符，去除首尾空白后不能为空 */
export function isValidShippingAddress(value: string): boolean {
  const trimmed = value.trim()
  return trimmed.length >= 1 && trimmed.length <= 255
}

export function isValidCategoryName(value: string): boolean {
  return value.length >= 1 && value.length <= 50
}

export function isValidProductName(value: string): boolean {
  return value.length >= 1 && value.length <= 100
}

export function isValidProductDescription(value: string): boolean {
  return value.length <= 2000
}

export function isValidStockDelta(delta: number | null): delta is number {
  return delta !== null && Number.isInteger(delta) && delta !== 0
}

/** 只允许站内相对路径跳转，防止 open redirect */
export function sanitizeRedirectPath(value: unknown, fallback = '/'): string {
  if (typeof value !== 'string') return fallback
  if (!value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) return fallback
  return value
}
