import { expect, test } from '@playwright/test'
import {
  API_BASE,
  apiGetMe,
  apiLogin,
  authHeaders,
  loginViaUi,
  USER_EMAIL,
  USER_PASSWORD,
} from './helpers'

/**
 * 测试 E：权限控制
 * - 匿名用户不能进入用户受保护页面与管理员页面
 * - 普通用户不能进入管理员页面
 * - 普通用户不能直接调用管理员 API
 * - Token 失效后清理登录态并重新登录
 * - 管理员权限不能通过前端本地伪造角色获得
 */
test('测试 E：匿名、普通用户、Token 失效与角色伪造的权限控制', async ({ page, request }) => {
  // 1. 匿名用户不能进入用户受保护页面
  for (const path of ['/orders', '/cart', '/checkout']) {
    await page.goto(path)
    await expect(page).toHaveURL(/\/login/)
    expect(new URL(page.url()).searchParams.get('redirect')).toBe(path)
    await expect(page.getByTestId('login-submit-button')).toBeVisible()
  }

  // 匿名用户不能进入管理员页面
  await page.goto('/admin')
  await expect(page).toHaveURL(/\/login/)
  expect(new URL(page.url()).searchParams.get('redirect')).toBe('/admin')

  // 匿名调用受保护 API 返回 401
  const anonymousOrders = await request.get(`${API_BASE}/orders`)
  expect(anonymousOrders.status()).toBe(401)
  const anonymousBody = (await anonymousOrders.json()) as { error: { code: string } }
  expect(anonymousBody.error.code).toBe('NOT_AUTHENTICATED')

  // 2. 普通用户登录后不能进入管理员页面
  await loginViaUi(page, USER_EMAIL, USER_PASSWORD)
  await expect(page.getByTestId('admin-entry-link')).toHaveCount(0)

  await page.goto('/admin')
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByText('您没有访问管理后台的权限')).toBeVisible()
  await expect(page.getByTestId('dashboard-entry-products')).toHaveCount(0)

  // 3. 普通用户不能直接调用管理员 API（最终由后端拒绝）
  const userToken = await apiLogin(request, USER_EMAIL, USER_PASSWORD)
  const adminOrdersResponse = await request.get(`${API_BASE}/admin/orders`, {
    headers: authHeaders(userToken),
  })
  expect(adminOrdersResponse.status()).toBe(403)
  const adminOrdersBody = (await adminOrdersResponse.json()) as { error: { code: string } }
  expect(adminOrdersBody.error.code).toBe('PERMISSION_DENIED')

  const createCategoryResponse = await request.post(`${API_BASE}/categories`, {
    headers: authHeaders(userToken),
    data: { name: '越权分类', description: null, sort_order: 0 },
  })
  expect(createCategoryResponse.status()).toBe(403)

  const deleteProductResponse = await request.delete(`${API_BASE}/products/1`, {
    headers: authHeaders(userToken),
  })
  expect(deleteProductResponse.status()).toBe(403)
  const deleteProductBody = (await deleteProductResponse.json()) as { error: { code: string } }
  expect(deleteProductBody.error.code).toBe('PERMISSION_DENIED')

  // 4. Token 失效后清理登录态、引导重新登录并成功回跳
  await page.evaluate(() => {
    sessionStorage.setItem('shopflow_access_token', 'invalid.token.value')
  })
  await page.goto('/orders')
  await expect(page).toHaveURL(/\/login/)
  expect(new URL(page.url()).searchParams.get('redirect')).toBe('/orders')
  await expect(page.getByText(/登录状态已失效|登录已过期/)).toBeVisible()
  const tokenAfterInvalid = await page.evaluate(() =>
    sessionStorage.getItem('shopflow_access_token'),
  )
  expect(tokenAfterInvalid).toBeNull()

  await page.getByPlaceholder('请输入邮箱，如 user@example.com').fill(USER_EMAIL)
  await page.getByPlaceholder('请输入密码').fill(USER_PASSWORD)
  await page.getByTestId('login-submit-button').click()
  await expect(page).toHaveURL(/\/orders$/)
  await expect(page.getByRole('heading', { name: '我的订单' })).toBeVisible()

  // 5. 前端本地伪造角色不能获得管理员权限（角色以 /users/me 的数据库返回为准）
  await page.evaluate(() => {
    sessionStorage.setItem('shopflow_role', 'admin')
    localStorage.setItem('shopflow_user', JSON.stringify({ id: 1, role: 'admin' }))
  })
  await page.goto('/admin')
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByText('您没有访问管理后台的权限')).toBeVisible()

  const currentToken = await page.evaluate(() => sessionStorage.getItem('shopflow_access_token'))
  expect(currentToken).toBeTruthy()
  const me = await apiGetMe(request, currentToken as string)
  expect(me.role).toBe('user')

  const forgedAdminCall = await request.get(`${API_BASE}/admin/orders`, {
    headers: authHeaders(currentToken as string),
  })
  expect(forgedAdminCall.status()).toBe(403)
})
