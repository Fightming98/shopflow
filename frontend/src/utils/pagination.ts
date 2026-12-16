/** 分页参数统一处理，边界与后端约定一致：page >= 1，page_size 1..100 */
export const DEFAULT_PAGE = 1
export const DEFAULT_PAGE_SIZE = 20
export const MAX_PAGE_SIZE = 100

export interface PaginationParams {
  page: number
  page_size: number
}

/** 将任意输入规范化为合法的页码 */
export function normalizePage(value: unknown, fallback = DEFAULT_PAGE): number {
  const parsed = typeof value === 'number' ? value : Number(value)
  if (!Number.isInteger(parsed) || parsed < 1) return fallback
  return parsed
}

/** 将任意输入规范化为合法的每页条数（限制在 1–100） */
export function normalizePageSize(value: unknown, fallback = DEFAULT_PAGE_SIZE): number {
  const parsed = typeof value === 'number' ? value : Number(value)
  if (!Number.isInteger(parsed) || parsed < 1) return fallback
  return Math.min(parsed, MAX_PAGE_SIZE)
}

/** 生成后端分页查询参数，避免把非法页码或超限 page_size 发送给后端触发 422 */
export function buildPaginationParams(page: unknown, pageSize: unknown): PaginationParams {
  return {
    page: normalizePage(page),
    page_size: normalizePageSize(pageSize),
  }
}

/** 计算总页数；total 为 0 时返回 0 */
export function getTotalPages(total: number, pageSize: number): number {
  if (!Number.isFinite(total) || total <= 0) return 0
  if (!Number.isFinite(pageSize) || pageSize <= 0) return 0
  return Math.ceil(total / pageSize)
}
