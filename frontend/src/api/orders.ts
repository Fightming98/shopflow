import type {
  AdminOrder,
  AdminOrderListParams,
  AdminOrderListResponse,
  CreateOrderPayload,
  Order,
  OrderListParams,
  OrderListResponse,
  OrderStatusUpdatePayload,
} from '@/types/order'
import { http } from './client'

/** API-020 创建订单（整单结算当前购物车全部商品，无需传商品明细） */
export async function createOrder(payload: CreateOrderPayload): Promise<Order> {
  const { data } = await http.post<Order>('/orders', payload)
  return data
}

/** API-021 我的订单列表（始终只返回当前 token 对应用户自己的订单） */
export async function getMyOrders(params: OrderListParams = {}): Promise<OrderListResponse> {
  const { data } = await http.get<OrderListResponse>('/orders', { params })
  return data
}

/** API-022 我的订单详情；他人订单返回 404 */
export async function getMyOrder(orderId: number): Promise<Order> {
  const { data } = await http.get<Order>(`/orders/${orderId}`)
  return data
}

/** API-023 取消订单；仅 PENDING 状态可取消，成功后库存由后端恢复 */
export async function cancelOrder(orderId: number): Promise<Order> {
  const { data } = await http.post<Order>(`/orders/${orderId}/cancel`)
  return data
}

/**
 * API-024 管理员全局订单列表。
 * 注意：普通用户接口 GET /orders 即使由管理员调用也只返回其本人订单，
 * 管理后台必须使用 /admin/orders。
 */
export async function getAdminOrders(
  params: AdminOrderListParams = {},
): Promise<AdminOrderListResponse> {
  const { data } = await http.get<AdminOrderListResponse>('/admin/orders', { params })
  return data
}

/** API-026 管理员订单详情（返回含 user_id 的 AdminOrder） */
export async function getAdminOrder(orderId: number): Promise<AdminOrder> {
  const { data } = await http.get<AdminOrder>(`/admin/orders/${orderId}`)
  return data
}

/** API-025 管理员推进订单状态；状态转换是否合法由后端状态机校验 */
export async function updateAdminOrderStatus(
  orderId: number,
  payload: OrderStatusUpdatePayload,
): Promise<AdminOrder> {
  const { data } = await http.patch<AdminOrder>(`/admin/orders/${orderId}/status`, payload)
  return data
}
