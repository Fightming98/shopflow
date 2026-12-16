import type {
  AddCartItemPayload,
  CartItem,
  CartResponse,
  UpdateCartItemPayload,
} from '@/types/cart'
import { http } from './client'

/** API-015 查看当前用户购物车；total 仅统计 available=true 的行 */
export async function getCart(): Promise<CartResponse> {
  const { data } = await http.get<CartResponse>('/cart')
  return data
}

/** API-016 添加商品到购物车（已存在则累加数量），返回 201 与购物车行 */
export async function addCartItem(payload: AddCartItemPayload): Promise<CartItem> {
  const { data } = await http.post<CartItem>('/cart/items', payload)
  return data
}

/** API-017 修改购物车项数量 */
export async function updateCartItem(
  itemId: number,
  payload: UpdateCartItemPayload,
): Promise<CartItem> {
  const { data } = await http.patch<CartItem>(`/cart/items/${itemId}`, payload)
  return data
}

/** API-018 删除单个购物车项 */
export async function deleteCartItem(itemId: number): Promise<void> {
  await http.delete(`/cart/items/${itemId}`)
}

/** API-019 清空购物车（幂等，空车也返回 204） */
export async function clearCart(): Promise<void> {
  await http.delete('/cart')
}
