/** 商品分类（API-004/005） */
export interface Category {
  id: number
  name: string
  description: string | null
  sort_order: number
}

export interface CategoryListResponse {
  items: Category[]
}

/** 分类创建/更新请求体（API-006 / API-007 整体更新） */
export interface CategoryPayload {
  name: string
  description?: string | null
  sort_order?: number
}

/** 商品列表排序值（API-009 仅接受以下三种） */
export type ProductSort = 'created_desc' | 'price_asc' | 'price_desc'

/** 商品结构（API-009/010/011/012/014）；金额字段为整数分 */
export interface Product {
  id: number
  category_id: number
  name: string
  description: string | null
  price_cents: number
  stock: number
  created_at: string
  updated_at: string
}

/** API-009 查询参数 */
export interface ProductListParams {
  page?: number
  page_size?: number
  category_id?: number
  keyword?: string
  min_price_cents?: number
  max_price_cents?: number
  sort?: ProductSort
}

/** API-011 创建商品请求体（stock 仅创建时可设置） */
export interface ProductCreatePayload {
  category_id: number
  name: string
  description?: string | null
  price_cents: number
  stock?: number
}

/** API-012 部分更新请求体：只允许这四个字段，不能修改库存 */
export interface ProductUpdatePayload {
  category_id?: number
  name?: string
  description?: string | null
  price_cents?: number
}

/** API-014 库存调整请求体：delta 必须为非零整数 */
export interface StockAdjustPayload {
  delta: number
  reason?: string | null
}
