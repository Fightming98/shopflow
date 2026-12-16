import type { PaginatedResponse } from './common'

/** 订单状态枚举：展示文案可中文映射，状态值保持与后端一致 */
export type OrderStatus = 'PENDING' | 'PAID' | 'SHIPPED' | 'COMPLETED' | 'CANCELLED'

/** 订单明细（商品名称与单价为下单时的快照） */
export interface OrderItem {
  id: number
  product_id: number
  product_name: string
  unit_price_cents: number
  quantity: number
  subtotal_cents: number
}

/** API-020/022/023 返回的订单详情 */
export interface Order {
  id: number
  order_no: string
  status: OrderStatus
  total_amount_cents: number
  shipping_address: string
  items: OrderItem[]
  created_at: string
  updated_at: string
  cancelled_at: string | null
}

/** API-025/026 返回的管理员订单详情（比用户订单多 user_id） */
export interface AdminOrder extends Order {
  user_id: number
}

/** API-021 订单列表项（不含 items，使用 item_count） */
export interface OrderListItem {
  id: number
  order_no: string
  status: OrderStatus
  total_amount_cents: number
  item_count: number
  created_at: string
}

/** API-024 管理员订单列表项 */
export interface AdminOrderListItem extends OrderListItem {
  user_id: number
}

export type OrderListResponse = PaginatedResponse<OrderListItem>
export type AdminOrderListResponse = PaginatedResponse<AdminOrderListItem>

/** API-020 创建订单请求体（整单结算，仅收货地址） */
export interface CreateOrderPayload {
  shipping_address: string
}

export interface OrderListParams {
  page?: number
  page_size?: number
  status?: OrderStatus
}

export interface AdminOrderListParams extends OrderListParams {
  user_id?: number
}

/** API-025 状态推进请求体 */
export interface OrderStatusUpdatePayload {
  status: OrderStatus
}
