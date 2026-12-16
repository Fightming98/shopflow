import { expect, test } from '@playwright/test'
import {
  apiAddToCart,
  apiCreateOrder,
  apiFindProductByName,
  apiGetOrder,
  apiGetProduct,
  apiLogin,
  API_BASE,
  authHeaders,
  clickMessageBoxButton,
  loginViaUi,
  registerFreshUser,
} from './helpers'

/**
 * 测试 B：用户取消订单
 * 预置 PENDING 订单 -> 登录 -> 我的订单 -> 查看待处理订单 -> 取消 -> 二次确认
 * -> 后端成功 -> 状态刷新为 CANCELLED 且库存恢复
 */
test('测试 B：用户取消待处理订单并恢复库存', async ({ page, request }) => {
  const account = await registerFreshUser(request, 'cancel')
  const token = await apiLogin(request, account.email, account.password)
  const earphone = await apiFindProductByName(request, 'E2E 蓝牙耳机')
  const stockBefore = earphone.stock

  // 通过真实 API 准备一个 PENDING 订单
  await apiAddToCart(request, token, earphone.id, 1)
  const order = await apiCreateOrder(request, token, '北京市朝阳区建国路 88 号 1 栋 501')
  expect(order.status).toBe('PENDING')
  const stockAfterOrder = await apiGetProduct(request, earphone.id)
  expect(stockAfterOrder.stock).toBe(stockBefore - 1)

  // 1. 登录
  await loginViaUi(page, account.email, account.password)

  // 2. 进入我的订单
  await page.locator('header').getByRole('link', { name: '我的订单' }).click()
  await expect(page).toHaveURL(/\/orders$/)
  await expect(page.getByTestId('order-list-table')).toBeVisible()

  // 3. 查看 PENDING 订单
  const orderRow = page.locator('.el-table__row').filter({ hasText: order.order_no })
  await expect(orderRow).toBeVisible()
  await expect(orderRow.getByTestId('order-status-tag')).toHaveText('待处理')

  // 打开订单详情
  await orderRow.getByTestId(`order-detail-link-${order.id}`).click()
  await expect(page).toHaveURL(new RegExp(`/orders/${order.id}$`))
  await expect(page.getByTestId('cancel-order-button')).toBeVisible()

  // 4-5. 点击取消并二次确认
  await page.getByTestId('cancel-order-button').click()
  await expect(page.locator('.el-message-box')).toContainText('取消后订单状态将变为')
  await clickMessageBoxButton(page, '确认取消订单')

  // 6. 后端返回成功提示
  await expect(page.getByText('订单已取消')).toBeVisible()

  // 7. 订单状态刷新为 CANCELLED（取消后重新 GET /orders/{id}）
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('已取消')
  await expect(page.getByTestId('cancel-order-button')).toHaveCount(0)
  await expect(page.getByTestId('order-cancelled-at')).toBeVisible()

  // 校验后端真实状态、取消时间与库存恢复
  const cancelledOrder = await apiGetOrder(request, token, order.id)
  expect(cancelledOrder.status).toBe('CANCELLED')
  expect(cancelledOrder.cancelled_at).toBeTruthy()
  const stockAfterCancel = await apiGetProduct(request, earphone.id)
  expect(stockAfterCancel.stock).toBe(stockBefore)

  // 重复取消必须由后端拒绝（409 INVALID_ORDER_STATUS）
  const repeatCancel = await request.post(`${API_BASE}/orders/${order.id}/cancel`, {
    headers: authHeaders(token),
  })
  expect(repeatCancel.status()).toBe(409)
  const repeatBody = (await repeatCancel.json()) as { error: { code: string } }
  expect(repeatBody.error.code).toBe('INVALID_ORDER_STATUS')
})
