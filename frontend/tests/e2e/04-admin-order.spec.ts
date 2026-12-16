import { expect, test } from '@playwright/test'
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  API_BASE,
  apiAddToCart,
  apiClearCart,
  apiCreateOrder,
  apiFindProductByName,
  apiGetMe,
  apiLogin,
  authHeaders,
  clickMessageBoxButton,
  loginViaUi,
  USER_EMAIL,
  USER_PASSWORD,
} from './helpers'

/**
 * 测试 D：管理员订单管理
 * 管理员登录 -> 全部订单 -> 筛选订单 -> 订单详情 -> PENDING -> PAID -> SHIPPED -> COMPLETED
 */
test('测试 D：管理员全局订单筛选与状态机推进', async ({ page, request }) => {
  // 使用真实用户接口创建一个新的 PENDING 订单作为测试对象
  const userToken = await apiLogin(request, USER_EMAIL, USER_PASSWORD)
  const user = await apiGetMe(request, userToken)
  await apiClearCart(request, userToken)
  const coffee = await apiFindProductByName(request, 'E2E 精品咖啡豆')
  await apiAddToCart(request, userToken, coffee.id, 2)
  const order = await apiCreateOrder(request, userToken, '上海市浦东新区世纪大道 100 号 2 栋 302')
  expect(order.status).toBe('PENDING')
  expect(order.total_amount_cents).toBe(13600)

  // 1. 管理员登录
  await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD)
  await page.getByTestId('admin-entry-link').click()
  await expect(page).toHaveURL(/\/admin$/)

  // 2. 查看全部订单（必须来自管理员接口 /admin/orders）
  await page.getByTestId('admin-nav-admin-orders').click()
  await expect(page).toHaveURL(/\/admin\/orders$/)
  await expect(page.getByTestId('admin-order-table')).toBeVisible()
  const targetRow = page.locator('.el-table__row').filter({ hasText: order.order_no })
  await expect(targetRow).toBeVisible()
  await expect(targetRow).toContainText(`#${user.id}`)
  await expect(targetRow.getByTestId('order-status-tag')).toHaveText('待处理')
  await expect(targetRow).toContainText('¥136.00')

  // 3. 按状态与用户 ID 筛选订单
  const statusField = page.locator('.filter-item').filter({ hasText: '订单状态' })
  await statusField.locator('.el-select').click()
  await page.locator('.el-select-dropdown__item').filter({ hasText: '待处理' }).click()
  await page.getByPlaceholder('输入正整数用户 ID').fill(String(user.id))

  const [filterResponse] = await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().includes('/api/v1/admin/orders') &&
        response.url().includes('status=PENDING') &&
        response.url().includes(`user_id=${user.id}`),
    ),
    page.getByTestId('admin-order-search').click(),
  ])
  expect(filterResponse.status()).toBe(200)
  await expect(page.locator('.el-table__row').filter({ hasText: order.order_no })).toBeVisible()

  // 4. 打开订单详情
  await page.locator('.el-table__row').filter({ hasText: order.order_no }).getByTestId(`admin-order-detail-link-${order.id}`).click()
  await expect(page).toHaveURL(new RegExp(`/admin/orders/${order.id}$`))
  await expect(page.getByTestId('admin-order-detail-no')).toHaveText(order.order_no)
  await expect(page.getByTestId('admin-order-detail-user')).toHaveText(`#${user.id}`)
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('待处理')
  await expect(page.getByTestId('admin-order-detail-total')).toHaveText('¥136.00')

  // 仅展示当前状态允许的流转按钮
  await expect(page.getByTestId('order-action-PAID')).toBeVisible()
  await expect(page.getByTestId('order-action-CANCELLED')).toBeVisible()
  await expect(page.getByTestId('order-action-SHIPPED')).toHaveCount(0)
  await expect(page.getByTestId('order-action-COMPLETED')).toHaveCount(0)

  // 5. PENDING -> PAID（确认付款）
  await page.getByTestId('order-action-PAID').click()
  await clickMessageBoxButton(page, '确认付款')
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('已付款')
  await expect(page.getByTestId('order-action-SHIPPED')).toBeVisible()
  await expect(page.getByTestId('order-action-CANCELLED')).toBeVisible()
  await expect(page.getByTestId('order-action-PAID')).toHaveCount(0)

  // 6. PAID -> SHIPPED（确认发货）
  await page.getByTestId('order-action-SHIPPED').click()
  await clickMessageBoxButton(page, '确认发货')
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('已发货')
  await expect(page.getByTestId('order-action-COMPLETED')).toBeVisible()
  await expect(page.getByTestId('order-action-CANCELLED')).toHaveCount(0)
  await expect(page.getByTestId('order-action-SHIPPED')).toHaveCount(0)

  // 7. SHIPPED -> COMPLETED（确认完成，终态）
  await page.getByTestId('order-action-COMPLETED').click()
  await clickMessageBoxButton(page, '确认完成')
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('已完成')
  await expect(page.getByTestId('order-no-actions')).toBeVisible()
  await expect(page.getByTestId('order-action-PAID')).toHaveCount(0)
  await expect(page.getByTestId('order-action-SHIPPED')).toHaveCount(0)
  await expect(page.getByTestId('order-action-COMPLETED')).toHaveCount(0)
  await expect(page.getByTestId('order-action-CANCELLED')).toHaveCount(0)

  // 校验后端权威状态
  const adminToken = await apiLogin(request, ADMIN_EMAIL, ADMIN_PASSWORD)
  const adminOrderResponse = await request.get(`${API_BASE}/admin/orders/${order.id}`, {
    headers: authHeaders(adminToken),
  })
  expect(adminOrderResponse.status()).toBe(200)
  const adminOrder = (await adminOrderResponse.json()) as { status: string; user_id: number }
  expect(adminOrder.status).toBe('COMPLETED')
  expect(adminOrder.user_id).toBe(user.id)
})
