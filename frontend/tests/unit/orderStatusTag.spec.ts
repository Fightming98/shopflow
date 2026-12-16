import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import OrderStatusTag from '@/components/common/OrderStatusTag.vue'

function mountTag(status: string) {
  return mount(OrderStatusTag, {
    props: { status },
    global: { plugins: [ElementPlus] },
  })
}

describe('OrderStatusTag 组件', () => {
  it.each([
    ['PENDING', '待处理'],
    ['PAID', '已付款'],
    ['SHIPPED', '已发货'],
    ['COMPLETED', '已完成'],
    ['CANCELLED', '已取消'],
  ])('状态 %s 展示中文文案「%s」', (status, label) => {
    const wrapper = mountTag(status)
    expect(wrapper.text()).toContain(label)
    expect(wrapper.find('[data-testid="order-status-tag"]').exists()).toBe(true)
  })

  it('已取消状态使用危险色标签样式', () => {
    const wrapper = mountTag('CANCELLED')
    expect(wrapper.find('.el-tag--danger').exists()).toBe(true)
  })
})
