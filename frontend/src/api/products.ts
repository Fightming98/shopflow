import type {
  Product,
  ProductCreatePayload,
  ProductListParams,
  ProductUpdatePayload,
  StockAdjustPayload,
} from '@/types/product'
import type { PaginatedResponse } from '@/types/common'
import { http } from './client'

/** API-009 商品列表（公开，仅上架商品；筛选/排序/分页均由后端完成） */
export async function getProducts(params: ProductListParams = {}): Promise<PaginatedResponse<Product>> {
  const { data } = await http.get<PaginatedResponse<Product>>('/products', { params })
  return data
}

/** API-010 商品详情（公开）；下架或不存在返回 404 PRODUCT_NOT_FOUND */
export async function getProduct(id: number): Promise<Product> {
  const { data } = await http.get<Product>(`/products/${id}`)
  return data
}

/** API-011 创建商品（管理员），金额使用整数分 */
export async function createProduct(payload: ProductCreatePayload): Promise<Product> {
  const { data } = await http.post<Product>('/products', payload)
  return data
}

/** API-012 修改商品（管理员，部分更新）；不允许在此接口修改库存 */
export async function updateProduct(id: number, payload: ProductUpdatePayload): Promise<Product> {
  const { data } = await http.patch<Product>(`/products/${id}`, payload)
  return data
}

/** API-013 删除商品（管理员，软删除，非物理删除） */
export async function deleteProduct(id: number): Promise<void> {
  await http.delete(`/products/${id}`)
}

/** API-014 调整库存（管理员），delta 为非零整数 */
export async function adjustProductStock(
  productId: number,
  payload: StockAdjustPayload,
): Promise<Product> {
  const { data } = await http.patch<Product>(`/admin/products/${productId}/stock`, payload)
  return data
}
