/** 通用分页响应结构（与后端所有分页接口一致） */
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

/**
 * 统一错误响应中的 details 元素。
 * 校验错误包含 field/message；库存不足包含 product_id/requested/available；
 * 商品下架包含 product_id。字段均可选以兼容不同错误码。
 */
export interface ApiErrorDetail {
  field?: string
  message?: string
  product_id?: number
  requested?: number
  available?: number
}

/** 后端统一错误响应包络 */
export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details?: ApiErrorDetail[]
  }
}
