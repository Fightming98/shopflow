import { describe, expect, it, vi } from 'vitest'

const { errorToast } = vi.hoisted(() => ({ errorToast: vi.fn() }))

vi.mock('element-plus', () => ({
  ElMessage: { error: errorToast },
}))

import {
  ApiError,
  getApiErrorMessage,
  parseErrorPayload,
  resolveErrorMessage,
  showApiError,
} from '@/utils/error'

describe('API 错误响应解析', () => {
  it('解析统一错误包络与库存不足明细', () => {
    const parsed = parseErrorPayload(
      {
        error: {
          code: 'STOCK_INSUFFICIENT',
          message: '商品库存不足',
          details: [{ product_id: 3, requested: 5, available: 2 }],
        },
      },
      409,
    )
    expect(parsed.code).toBe('STOCK_INSUFFICIENT')
    expect(parsed.message).toBe('商品库存不足，请调整数量后重试')
    expect(parsed.details).toEqual([{ product_id: 3, requested: 5, available: 2 }])
  })

  it('校验错误优先展示字段级提示', () => {
    const parsed = parseErrorPayload(
      {
        error: {
          code: 'VALIDATION_ERROR',
          message: '请求参数校验失败',
          details: [{ field: 'quantity', message: '累加后购物车数量不能超过 99' }],
        },
      },
      422,
    )
    expect(parsed.code).toBe('VALIDATION_ERROR')
    expect(parsed.message).toBe('请求参数校验失败：累加后购物车数量不能超过 99')
  })

  it('对未知错误码使用后端 message 作为兜底', () => {
    const parsed = parseErrorPayload(
      { error: { code: 'SOME_NEW_CODE', message: '新的业务错误说明' } },
      409,
    )
    expect(parsed.code).toBe('SOME_NEW_CODE')
    expect(parsed.message).toBe('新的业务错误说明')
  })

  it('响应体缺失或非 JSON 时按 HTTP 状态码兜底', () => {
    const notFound = parseErrorPayload('<html>Not Found</html>', 404)
    expect(notFound.code).toBe('HTTP_404')
    expect(notFound.message).toBe('请求的资源不存在')

    const serverError = parseErrorPayload(null, 500)
    expect(serverError.code).toBe('HTTP_500')
    expect(serverError.message).toBe('服务器内部错误，请稍后重试')

    const networkError = parseErrorPayload(undefined, 0)
    expect(networkError.code).toBe('NETWORK_ERROR')
    expect(networkError.message).toContain('网络连接失败')
  })

  it('过滤 details 中的非对象元素', () => {
    const parsed = parseErrorPayload(
      { error: { code: 'VALIDATION_ERROR', message: '', details: ['bad', { field: 'x' }] } },
      422,
    )
    expect(parsed.details).toEqual([{ field: 'x' }])
    expect(parsed.message).toBe('请求参数校验失败，请检查填写内容')
  })

  it('resolveErrorMessage 优先依据业务错误码映射', () => {
    expect(resolveErrorMessage('INVALID_ORDER_STATUS', 409, '任何后端文案', [])).toBe(
      '当前订单状态不允许该操作',
    )
    expect(resolveErrorMessage('UNKNOWN', 418, '', [])).toBe('操作失败，请稍后重试')
  })
})

describe('ApiError 与错误提示', () => {
  it('ApiError 保留状态码、错误码、明细与后端文案', () => {
    const error = new ApiError({
      status: 409,
      code: 'CART_EMPTY',
      message: '购物车为空，无法创建订单',
      details: [],
      handledGlobally: false,
    })
    expect(error).toBeInstanceOf(Error)
    expect(error.status).toBe(409)
    expect(error.code).toBe('CART_EMPTY')
    expect(error.message).toBe('购物车为空，无法创建订单')
    expect(getApiErrorMessage(error)).toBe('购物车为空，无法创建订单')
    expect(getApiErrorMessage(new Error('普通异常'))).toBe('普通异常')
    expect(getApiErrorMessage('未知错误', '默认提示')).toBe('默认提示')
  })

  it('showApiError 展示一次分组提示，已全局处理时不重复弹窗', () => {
    errorToast.mockClear()
    const normalError = new ApiError({
      status: 409,
      code: 'STOCK_INSUFFICIENT',
      message: '商品库存不足，请调整数量后重试',
    })
    const message = showApiError(normalError)
    expect(message).toBe('商品库存不足，请调整数量后重试')
    expect(errorToast).toHaveBeenCalledTimes(1)
    expect(errorToast).toHaveBeenCalledWith({
      message: '商品库存不足，请调整数量后重试',
      grouping: true,
    })

    errorToast.mockClear()
    const handledError = new ApiError({
      status: 401,
      code: 'TOKEN_EXPIRED',
      message: '登录已过期，请重新登录',
      handledGlobally: true,
    })
    showApiError(handledError)
    expect(errorToast).not.toHaveBeenCalled()
  })
})
