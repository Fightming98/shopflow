import type { Category, CategoryListResponse, CategoryPayload } from '@/types/product'
import { http } from './client'

/** API-004 分类列表（公开、不分页，按 sort_order, id 排序） */
export async function getCategories(): Promise<Category[]> {
  const { data } = await http.get<CategoryListResponse>('/categories')
  return data.items
}

/** API-005 分类详情 */
export async function getCategory(id: number): Promise<Category> {
  const { data } = await http.get<Category>(`/categories/${id}`)
  return data
}

/** API-006 创建分类（管理员） */
export async function createCategory(payload: CategoryPayload): Promise<Category> {
  const { data } = await http.post<Category>('/categories', payload)
  return data
}

/** API-007 更新分类（管理员，整体更新） */
export async function updateCategory(id: number, payload: CategoryPayload): Promise<Category> {
  const { data } = await http.put<Category>(`/categories/${id}`, payload)
  return data
}

/** API-008 删除分类（管理员）；分类下存在商品时后端返回 409 */
export async function deleteCategory(id: number): Promise<void> {
  await http.delete(`/categories/${id}`)
}
