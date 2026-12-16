import type { ProductListParams, ProductSort } from '@/types/product'
import { buildPaginationParams, DEFAULT_PAGE, DEFAULT_PAGE_SIZE } from './pagination'
import { centsToYuanInput, yuanToCents } from './format'

export const PRODUCT_SORT_OPTIONS: Array<{ value: ProductSort; label: string }> = [
  { value: 'created_desc', label: '最新上架' },
  { value: 'price_asc', label: '价格从低到高' },
  { value: 'price_desc', label: '价格从高到低' },
]

export const PRODUCT_SORTS: ProductSort[] = ['created_desc', 'price_asc', 'price_desc']
export const MAX_KEYWORD_LENGTH = 50

/** 商品列表筛选状态（URL query 与服务端查询参数之间的中间表示） */
export interface ProductFilters {
  keyword: string
  categoryId: number | null
  minPriceCents: number | null
  maxPriceCents: number | null
  sort: ProductSort
  page: number
  pageSize: number
}

export function isProductSort(value: unknown): value is ProductSort {
  return typeof value === 'string' && (PRODUCT_SORTS as string[]).includes(value)
}

function parsePositiveInt(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null
  const parsed = typeof value === 'number' ? value : Number(value)
  if (!Number.isInteger(parsed) || parsed <= 0) return null
  return parsed
}

function parseNonNegativeInt(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null
  const parsed = typeof value === 'number' ? value : Number(value)
  if (!Number.isInteger(parsed) || parsed < 0) return null
  return parsed
}

function firstQueryValue(value: unknown): unknown {
  return Array.isArray(value) ? value[0] : value
}

/** 从路由 query 解析筛选条件；非法值回落到默认值，保证页面可正常加载 */
export function parseProductFiltersFromQuery(query: Record<string, unknown>): ProductFilters {
  const pagination = buildPaginationParams(
    firstQueryValue(query.page) ?? DEFAULT_PAGE,
    firstQueryValue(query.page_size) ?? DEFAULT_PAGE_SIZE,
  )
  const rawKeyword = firstQueryValue(query.keyword)
  const keyword = typeof rawKeyword === 'string' ? rawKeyword.trim().slice(0, MAX_KEYWORD_LENGTH) : ''
  const rawSort = firstQueryValue(query.sort)
  return {
    keyword,
    categoryId: parsePositiveInt(firstQueryValue(query.category_id)),
    minPriceCents: parseNonNegativeInt(firstQueryValue(query.min_price_cents)),
    maxPriceCents: parseNonNegativeInt(firstQueryValue(query.max_price_cents)),
    sort: isProductSort(rawSort) ? rawSort : 'created_desc',
    page: pagination.page,
    pageSize: pagination.page_size,
  }
}

/** 生成 API-009 查询参数，省略空值参数，避免发送空字符串等后端不接受的内容 */
export function buildProductListParams(filters: ProductFilters): ProductListParams {
  const params: ProductListParams = {
    page: normalizePageValue(filters.page),
    page_size: normalizePageSizeValue(filters.pageSize),
    sort: isProductSort(filters.sort) ? filters.sort : 'created_desc',
  }
  const keyword = filters.keyword.trim()
  if (keyword) params.keyword = keyword.slice(0, MAX_KEYWORD_LENGTH)
  if (filters.categoryId !== null && Number.isInteger(filters.categoryId) && filters.categoryId > 0) {
    params.category_id = filters.categoryId
  }
  if (
    filters.minPriceCents !== null &&
    Number.isInteger(filters.minPriceCents) &&
    filters.minPriceCents >= 0
  ) {
    params.min_price_cents = filters.minPriceCents
  }
  if (
    filters.maxPriceCents !== null &&
    Number.isInteger(filters.maxPriceCents) &&
    filters.maxPriceCents >= 0
  ) {
    params.max_price_cents = filters.maxPriceCents
  }
  return params
}

function normalizePageValue(page: number): number {
  return buildPaginationParams(page, DEFAULT_PAGE_SIZE).page
}

function normalizePageSizeValue(pageSize: number): number {
  return buildPaginationParams(DEFAULT_PAGE, pageSize).page_size
}

/** 商品筛选表单的界面输入状态（价格以元为单位的字符串，提交前转换为整数分） */
export interface ProductFilterForm {
  keyword: string
  categoryId: number | null
  minPriceYuan: string
  maxPriceYuan: string
  sort: ProductSort
}

/** 路由筛选状态 -> 表单输入状态 */
export function filtersToForm(filters: ProductFilters): ProductFilterForm {
  return {
    keyword: filters.keyword,
    categoryId: filters.categoryId,
    minPriceYuan: filters.minPriceCents === null ? '' : centsToYuanInput(filters.minPriceCents),
    maxPriceYuan: filters.maxPriceCents === null ? '' : centsToYuanInput(filters.maxPriceCents),
    sort: filters.sort,
  }
}

export type FilterFormResult =
  | { ok: true; filters: ProductFilters }
  | { ok: false; message: string }

/**
 * 表单输入状态 -> 路由筛选状态（价格复选框转换为整数分）。
 * 在前端提前拦截非法价格与区间，避免向后端发送注定 422 的请求。
 */
export function formToFilters(form: ProductFilterForm, pageSize: number): FilterFormResult {
  const keyword = form.keyword.trim()
  if (keyword.length > MAX_KEYWORD_LENGTH) {
    return { ok: false, message: `关键词最多 ${MAX_KEYWORD_LENGTH} 个字符` }
  }
  let minPriceCents: number | null = null
  let maxPriceCents: number | null = null
  if (form.minPriceYuan.trim() !== '') {
    minPriceCents = yuanToCents(form.minPriceYuan)
    if (minPriceCents === null) {
      return { ok: false, message: '最低价格式不正确，请输入非负金额（最多两位小数）' }
    }
  }
  if (form.maxPriceYuan.trim() !== '') {
    maxPriceCents = yuanToCents(form.maxPriceYuan)
    if (maxPriceCents === null) {
      return { ok: false, message: '最高价格式不正确，请输入非负金额（最多两位小数）' }
    }
  }
  if (minPriceCents !== null && maxPriceCents !== null && minPriceCents > maxPriceCents) {
    return { ok: false, message: '最低价不能高于最高价' }
  }
  return {
    ok: true,
    filters: {
      keyword,
      categoryId: form.categoryId,
      minPriceCents,
      maxPriceCents,
      sort: isProductSort(form.sort) ? form.sort : 'created_desc',
      page: DEFAULT_PAGE,
      pageSize,
    },
  }
}

/** 将筛选状态转换为路由 query（省略默认值，保持 URL 简洁可分享） */
export function buildProductRouteQuery(filters: Partial<ProductFilters>): Record<string, string> {
  const query: Record<string, string> = {}
  if (filters.keyword?.trim()) query.keyword = filters.keyword.trim().slice(0, MAX_KEYWORD_LENGTH)
  if (filters.categoryId) query.category_id = String(filters.categoryId)
  if (filters.minPriceCents !== null && filters.minPriceCents !== undefined) {
    query.min_price_cents = String(filters.minPriceCents)
  }
  if (filters.maxPriceCents !== null && filters.maxPriceCents !== undefined) {
    query.max_price_cents = String(filters.maxPriceCents)
  }
  if (filters.sort && filters.sort !== 'created_desc') query.sort = filters.sort
  if (filters.page && filters.page > 1) query.page = String(filters.page)
  if (filters.pageSize && filters.pageSize !== DEFAULT_PAGE_SIZE) {
    query.page_size = String(filters.pageSize)
  }
  return query
}
