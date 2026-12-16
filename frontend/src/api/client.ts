import axios, { type AxiosError } from 'axios'
import { clearStoredToken, getStoredToken } from '@/utils/token'
import { ApiError, ERROR_MESSAGES_BY_CODE, parseErrorPayload } from '@/utils/error'

/**
 * 全局唯一的 Axios 实例，所有 API 模块必须通过这里访问后端。
 * baseURL 默认 /api/v1，开发环境由 Vite 代理转发到 http://127.0.0.1:8000。
 */
const rawBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()
export const API_BASE_URL = rawBaseUrl && rawBaseUrl.length > 0 ? rawBaseUrl : '/api/v1'

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
})

/** 会话失效回调：由 main.ts 注入，负责清理 Pinia 状态并引导用户重新登录 */
type UnauthorizedHandler = (code: string) => void
let unauthorizedHandler: UnauthorizedHandler | null = null
/** 并发请求同时返回 401 时，避免重复弹窗和重复跳转 */
let handlingUnauthorized = false

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler
}

function handleUnauthorizedGlobally(code: string): boolean {
  if (!handlingUnauthorized) {
    handlingUnauthorized = true
    clearStoredToken()
    unauthorizedHandler?.(code)
    // 在短时间窗口内合并并发的 401，窗口结束后允许下一次会话过期再次提示。
    setTimeout(() => {
      handlingUnauthorized = false
    }, 1500)
  }
  // 所有在窗口内失败且携带 token 的 401 都标记为已全局处理，页面不再重复 toast。
  return true
}

// 请求拦截器：自动为需要认证的请求附加当前 JWT
http.interceptors.request.use((config) => {
  const token = getStoredToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器：统一将网络失败与业务错误转换为 ApiError，并集中处理 401 会话失效
http.interceptors.response.use(
  (response) => response,
  (error: AxiosError<unknown>) => {
    // 请求被主动取消时保持原始错误，不当作业务失败提示
    if (axios.isCancel(error)) {
      return Promise.reject(error)
    }

    const status = error.response?.status ?? 0
    if (!error.response) {
      const message = ERROR_MESSAGES_BY_CODE.NETWORK_ERROR
      return Promise.reject(
        new ApiError({
          status: 0,
          code: 'NETWORK_ERROR',
          message,
          backendMessage: error.message,
        }),
      )
    }

    const parsed = parseErrorPayload(error.response.data, status)
    const requestUrl = error.config?.url ?? ''
    // 登录/注册接口自身的 401 属于表单错误，不触发全局“会话过期”处理
    const isAuthEndpoint = requestUrl.startsWith('/auth/')
    const hadToken = Boolean(getStoredToken() || error.config?.headers?.Authorization)
    const handledGlobally =
      status === 401 && !isAuthEndpoint && hadToken
        ? handleUnauthorizedGlobally(parsed.code)
        : false

    return Promise.reject(
      new ApiError({
        status,
        code: parsed.code,
        message: parsed.message,
        details: parsed.details,
        handledGlobally,
      }),
    )
  },
)
