import { ElMessage } from 'element-plus'
import type { ApiErrorDetail } from '@/types/common'

/** 按后端 error.code 映射的友好中文提示，业务分支优先依据 code 而非 message 文本 */
export const ERROR_MESSAGES_BY_CODE: Record<string, string> = {
  VALIDATION_ERROR: '请求参数校验失败，请检查填写内容',
  NOT_AUTHENTICATED: '请先登录后再继续操作',
  TOKEN_EXPIRED: '登录已过期，请重新登录',
  INVALID_CREDENTIALS: '邮箱或密码错误',
  ACCOUNT_DISABLED: '账号已停用，请联系管理员',
  PERMISSION_DENIED: '权限不足，无法执行该操作',
  CATEGORY_NOT_FOUND: '商品分类不存在',
  PRODUCT_NOT_FOUND: '商品不存在或已下架',
  CART_ITEM_NOT_FOUND: '购物车商品不存在',
  ORDER_NOT_FOUND: '订单不存在',
  EMAIL_ALREADY_EXISTS: '该邮箱已注册，请直接登录',
  CATEGORY_NAME_EXISTS: '分类名称已存在，请更换名称',
  CATEGORY_HAS_PRODUCTS: '该分类下仍有商品，无法删除',
  PRODUCT_UNAVAILABLE: '商品已下架，无法购买',
  STOCK_INSUFFICIENT: '商品库存不足，请调整数量后重试',
  CART_EMPTY: '购物车为空，无法创建订单',
  INVALID_ORDER_STATUS: '当前订单状态不允许该操作',
  INTERNAL_ERROR: '服务器内部错误，请稍后重试',
  NETWORK_ERROR: '网络连接失败，请检查网络或确认后端服务已启动',
}

/** 无法从响应体识别错误码时按 HTTP 状态码兜底 */
export const ERROR_MESSAGES_BY_STATUS: Record<number, string> = {
  0: '网络连接失败，请检查网络或确认后端服务已启动',
  400: '请求无法处理，请检查后重试',
  401: '请先登录或重新登录',
  403: '权限不足，无法执行该操作',
  404: '请求的资源不存在',
  405: '请求方法不允许',
  409: '请求与当前资源状态冲突',
  422: '请求参数校验失败',
  500: '服务器内部错误，请稍后重试',
}

/**
 * 前端统一的 API 错误对象。
 * handledGlobally=true 表示该错误（例如会话过期的 401）已由拦截器统一提示与跳转，
 * 页面层调用 showApiError 时不再重复弹出提示。
 */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: ApiErrorDetail[]
  readonly backendMessage: string
  readonly handledGlobally: boolean

  constructor(options: {
    status: number
    code: string
    message: string
    details?: ApiErrorDetail[]
    backendMessage?: string
    handledGlobally?: boolean
  }) {
    super(options.message)
    this.name = 'ApiError'
    this.status = options.status
    this.code = options.code
    this.details = options.details ?? []
    this.backendMessage = options.backendMessage ?? ''
    this.handledGlobally = options.handledGlobally ?? false
  }
}

export interface ParsedApiError {
  code: string
  message: string
  details: ApiErrorDetail[]
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

/**
 * 解析后端统一错误包络 {"error": {"code","message","details"}}。
 * 对非 JSON、结构缺失等情况按 HTTP 状态码兜底，绝不抛出二次异常。
 */
export function parseErrorPayload(payload: unknown, status: number): ParsedApiError {
  let code = status === 0 ? 'NETWORK_ERROR' : `HTTP_${status}`
  let backendMessage = ''
  let details: ApiErrorDetail[] = []

  if (isRecord(payload) && isRecord(payload.error)) {
    const body = payload.error
    if (typeof body.code === 'string' && body.code.length > 0) code = body.code
    if (typeof body.message === 'string') backendMessage = body.message
    if (Array.isArray(body.details)) {
      details = body.details.filter(isRecord).map((item) => item as ApiErrorDetail)
    }
  }

  return {
    code,
    message: resolveErrorMessage(code, status, backendMessage, details),
    details,
  }
}

/** 根据错误码/状态码/字段级明细组合最终展示文案 */
export function resolveErrorMessage(
  code: string,
  status: number,
  backendMessage: string,
  details: ApiErrorDetail[] = [],
): string {
  if (code === 'VALIDATION_ERROR') {
    // 优先使用后端返回的字段级提示（例如“累加后购物车数量不能超过 99”）
    const detailMessage = details.find((item) => typeof item.message === 'string' && item.message)
      ?.message
    return detailMessage ? `请求参数校验失败：${detailMessage}` : ERROR_MESSAGES_BY_CODE.VALIDATION_ERROR
  }
  // 已知业务错误码使用前端固定中文文案，不依赖后端 message 的具体措辞
  if (ERROR_MESSAGES_BY_CODE[code]) return ERROR_MESSAGES_BY_CODE[code]
  if (backendMessage) return backendMessage
  if (ERROR_MESSAGES_BY_STATUS[status]) return ERROR_MESSAGES_BY_STATUS[status]
  return '操作失败，请稍后重试'
}

/** 从任意异常中提取友好的中文错误提示 */
export function getApiErrorMessage(error: unknown, fallback = '操作失败，请稍后重试'): string {
  if (error instanceof ApiError) return error.message || fallback
  if (error instanceof Error) return error.message || fallback
  return fallback
}

/**
 * 统一展示 API 错误提示。
 * 已被拦截器全局处理（handledGlobally）的错误直接返回文案而不重复弹窗；
 * grouping 合并相同文案，避免多个并发请求失败时重复弹出多条提示。
 */
export function showApiError(error: unknown, fallback = '操作失败，请稍后重试'): string {
  const message = getApiErrorMessage(error, fallback)
  if (error instanceof ApiError && error.handledGlobally) return message
  ElMessage.error({ message, grouping: true })
  return message
}
