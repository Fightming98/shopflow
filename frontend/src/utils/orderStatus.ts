import type { OrderStatus } from '@/types/order'

/** 订单状态展示顺序（筛选下拉与统计标签复用） */
export const ORDER_STATUSES: OrderStatus[] = [
  'PENDING',
  'PAID',
  'SHIPPED',
  'COMPLETED',
  'CANCELLED',
]

/** 状态中文展示映射：仅用于展示，不改变后端状态值 */
export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  PENDING: '待处理',
  PAID: '已付款',
  SHIPPED: '已发货',
  COMPLETED: '已完成',
  CANCELLED: '已取消',
}

export type OrderStatusTagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

export const ORDER_STATUS_TAG_TYPES: Record<OrderStatus, OrderStatusTagType> = {
  PENDING: 'warning',
  PAID: 'primary',
  SHIPPED: 'info',
  COMPLETED: 'success',
  CANCELLED: 'danger',
}

/**
 * 管理员允许推进的订单状态转换表，与后端状态机保持一致。
 * 仅用于决定管理员详情页展示哪些操作按钮，最终校验仍由后端完成。
 */
export const ORDER_STATUS_TRANSITIONS: Record<OrderStatus, OrderStatus[]> = {
  PENDING: ['PAID', 'CANCELLED'],
  PAID: ['SHIPPED', 'CANCELLED'],
  SHIPPED: ['COMPLETED'],
  COMPLETED: [],
  CANCELLED: [],
}

/** 管理员状态推进操作按钮的中文文案 */
export const ORDER_STATUS_ACTION_LABELS: Partial<Record<OrderStatus, string>> = {
  PAID: '确认付款',
  SHIPPED: '确认发货',
  COMPLETED: '确认完成',
  CANCELLED: '取消订单',
}

export function isOrderStatus(value: unknown): value is OrderStatus {
  return typeof value === 'string' && (ORDER_STATUSES as string[]).includes(value)
}

export function getOrderStatusLabel(status: string): string {
  return ORDER_STATUS_LABELS[status as OrderStatus] ?? status
}

export function getOrderStatusTagType(status: string): OrderStatusTagType {
  return ORDER_STATUS_TAG_TYPES[status as OrderStatus] ?? 'info'
}

export function getAllowedNextStatuses(status: OrderStatus): OrderStatus[] {
  return ORDER_STATUS_TRANSITIONS[status] ?? []
}

/**
 * 判断用户是否可以取消订单：仅本人 PENDING 订单可取消。
 * 取消后的库存恢复与重复取消校验均由后端负责。
 */
export function canUserCancelOrder(status: OrderStatus): boolean {
  return status === 'PENDING'
}
