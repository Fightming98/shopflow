import { describe, expect, it } from 'vitest'
import {
  canUserCancelOrder,
  getAllowedNextStatuses,
  getOrderStatusLabel,
  getOrderStatusTagType,
  isOrderStatus,
  ORDER_STATUS_ACTION_LABELS,
  ORDER_STATUS_LABELS,
  ORDER_STATUS_TRANSITIONS,
} from '@/utils/orderStatus'
import type { OrderStatus } from '@/types/order'

describe('订单状态中文映射', () => {
  it('覆盖全部后端状态值且仅用于展示', () => {
    expect(ORDER_STATUS_LABELS).toEqual({
      PENDING: '待处理',
      PAID: '已付款',
      SHIPPED: '已发货',
      COMPLETED: '已完成',
      CANCELLED: '已取消',
    })
    expect(getOrderStatusLabel('PENDING')).toBe('待处理')
    expect(getOrderStatusLabel('COMPLETED')).toBe('已完成')
    expect(getOrderStatusLabel('UNKNOWN')).toBe('UNKNOWN')
  })

  it('校验状态枚举严格区分大小写', () => {
    expect(isOrderStatus('PENDING')).toBe(true)
    expect(isOrderStatus('pending')).toBe(false)
    expect(isOrderStatus('')).toBe(false)
    expect(isOrderStatus(null)).toBe(false)
  })

  it('为每个状态提供标签样式类型', () => {
    const statuses: OrderStatus[] = ['PENDING', 'PAID', 'SHIPPED', 'COMPLETED', 'CANCELLED']
    for (const status of statuses) {
      expect(getOrderStatusTagType(status)).toBeTruthy()
    }
    expect(getOrderStatusTagType('CANCELLED')).toBe('danger')
    expect(getOrderStatusTagType('COMPLETED')).toBe('success')
  })
})

describe('订单状态流转规则', () => {
  it('与后端状态机保持一致', () => {
    expect(ORDER_STATUS_TRANSITIONS).toEqual({
      PENDING: ['PAID', 'CANCELLED'],
      PAID: ['SHIPPED', 'CANCELLED'],
      SHIPPED: ['COMPLETED'],
      COMPLETED: [],
      CANCELLED: [],
    })
  })

  it('返回当前状态允许的下一状态', () => {
    expect(getAllowedNextStatuses('PENDING')).toEqual(['PAID', 'CANCELLED'])
    expect(getAllowedNextStatuses('PAID')).toEqual(['SHIPPED', 'CANCELLED'])
    expect(getAllowedNextStatuses('SHIPPED')).toEqual(['COMPLETED'])
    expect(getAllowedNextStatuses('COMPLETED')).toEqual([])
    expect(getAllowedNextStatuses('CANCELLED')).toEqual([])
  })

  it('管理员操作按钮文案覆盖所有可推进目标状态', () => {
    expect(ORDER_STATUS_ACTION_LABELS.PAID).toBe('确认付款')
    expect(ORDER_STATUS_ACTION_LABELS.SHIPPED).toBe('确认发货')
    expect(ORDER_STATUS_ACTION_LABELS.COMPLETED).toBe('确认完成')
    expect(ORDER_STATUS_ACTION_LABELS.CANCELLED).toBe('取消订单')
    expect(ORDER_STATUS_ACTION_LABELS.PENDING).toBeUndefined()
  })
})

describe('用户取消订单条件', () => {
  it('仅 PENDING 订单允许用户取消', () => {
    expect(canUserCancelOrder('PENDING')).toBe(true)
    expect(canUserCancelOrder('PAID')).toBe(false)
    expect(canUserCancelOrder('SHIPPED')).toBe(false)
    expect(canUserCancelOrder('COMPLETED')).toBe(false)
    expect(canUserCancelOrder('CANCELLED')).toBe(false)
  })
})
