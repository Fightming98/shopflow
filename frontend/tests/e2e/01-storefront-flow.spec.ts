import { expect, test } from '@playwright/test'
import {
  apiFindProductByName,
  apiGetOrder,
  apiGetProduct,
  apiLogin,
  authHeaders,
  API_BASE,
} from './helpers'

/**
 * 测试 A：用户购物流程
 * 打开首页 -> 商品列表 -> 搜索 -> 详情 -> 登录 -> 加购 -> 修改数量
 * -> 结算 -> 地址 -> 创建订单 -> 查看订单详情
 */
test('测试 A：用户购物全流程（真实后端）', async ({ page, request }) => {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 10000)}`
  const email = `flow.${suffix}@example.com`
  const password = 'Passw0rd123'
  const nickname = `流程用户${suffix.slice(-4)}`
  const earphone = await apiFindProductByName(request, 'E2E 蓝牙耳机')
  const stockBefore = earphone.stock

  // 1. 打开首页：商品与分类均来自真实后端接口
  await page.goto('/')
  await expect(page.getByTestId('home-product-grid')).toBeVisible()
  await expect(page.getByTestId('home-product-grid').getByText('E2E 蓝牙耳机')).toBeVisible()
  await expect(page.getByTestId('home-category-grid')).toContainText('E2E数码')

  // 2. 进入商品列表
  await page.getByTestId('home-browse-link').click()
  await expect(page).toHaveURL(/\/products/)
  await expect(page.getByTestId('product-grid')).toBeVisible()

  // 3. 搜索商品（由后端 API-009 完成筛选）
  await page.getByPlaceholder('搜索商品名称', { exact: true }).fill('蓝牙耳机')
  await page.getByTestId('search-submit').click()
  await expect(page).toHaveURL(/keyword=/)
  await expect(page.getByTestId('product-result-count')).toHaveText('共找到 1 件商品')
  await expect(page.getByTestId('product-card')).toHaveCount(1)
  await expect(page.getByTestId('product-card')).toContainText('E2E 蓝牙耳机')

  // 4. 查看商品详情
  await page.getByTestId('product-card').click()
  await expect(page).toHaveURL(new RegExp(`/products/${earphone.id}$`))
  await expect(page.getByTestId('product-detail-name')).toHaveText('E2E 蓝牙耳机')
  await expect(page.getByTestId('product-detail-price')).toHaveText('¥199.00')
  await expect(page.getByTestId('product-detail-stock')).toContainText('库存 50 件')

  // 5. 未登录点击加入购物车会引导登录；通过注册页创建普通用户并登录，登录后回跳商品详情
  await page.getByTestId('add-to-cart-button').click()
  await expect(page).toHaveURL(/\/login\?redirect=/)
  await page.getByTestId('login-register-link').click()
  await expect(page).toHaveURL(/\/register\?redirect=/)
  await page.getByPlaceholder('请输入邮箱，如 user@example.com').fill(email)
  await page.getByPlaceholder('请输入昵称（1–50 个字符）').fill(nickname)
  await page.getByPlaceholder('8–64 位，至少包含一个字母和一个数字').fill(password)
  await page.getByPlaceholder('请再次输入密码').fill(password)
  await page.getByTestId('register-submit-button').click()

  await expect(page).toHaveURL(/\/login\?/)
  await expect(page.getByText('注册成功，请使用新账号登录')).toBeVisible()
  await expect(page.getByPlaceholder('请输入邮箱，如 user@example.com')).toHaveValue(email)
  await page.getByPlaceholder('请输入密码').fill(password)
  await page.getByTestId('login-submit-button').click()
  await expect(page).toHaveURL(new RegExp(`/products/${earphone.id}$`))
  await expect(page.getByTestId('product-detail-name')).toHaveText('E2E 蓝牙耳机')

  // 6. 加入购物车
  await page.getByTestId('add-to-cart-button').click()
  await expect(page.getByText('已将「E2E 蓝牙耳机」加入购物车')).toBeVisible()
  await expect(page.getByTestId('header-cart-link').locator('.el-badge__content')).toHaveText('1')

  // 7. 购物车修改数量（后端 PATCH 后重新拉取权威汇总）
  await page.getByTestId('header-cart-link').click()
  await expect(page).toHaveURL(/\/cart$/)
  const cartRow = page.getByTestId('cart-item-row').filter({ hasText: 'E2E 蓝牙耳机' })
  await expect(cartRow).toBeVisible()
  await expect(cartRow.getByTestId('cart-item-subtotal')).toHaveText('¥199.00')
  await expect(page.getByTestId('summary-amount')).toHaveText('¥199.00')

  await cartRow.locator('.el-input-number__increase').click()
  await expect(cartRow.getByTestId('cart-item-subtotal')).toHaveText('¥398.00')
  await expect(page.getByTestId('summary-quantity')).toHaveText('2 件')
  await expect(page.getByTestId('summary-amount')).toHaveText('¥398.00')

  // 8. 进入结算页面
  await page.getByTestId('cart-checkout-button').click()
  await expect(page).toHaveURL(/\/checkout$/)
  await expect(page.getByTestId('checkout-item-row')).toContainText('E2E 蓝牙耳机')

  // 9. 填写收货地址
  const address = '上海市浦东新区世纪大道 1 号'
  await page
    .getByPlaceholder('请输入详细收货地址，例如：上海市浦东新区世纪大道 1 号')
    .fill(address)

  // 10. 创建订单（带二次确认）
  await page.getByTestId('checkout-submit-button').click()
  const messageBox = page.locator('.el-message-box')
  await expect(messageBox).toBeVisible()
  await messageBox.getByRole('button', { name: '确认提交', exact: true }).click()

  // 11. 跳转订单详情并展示创建成功结果
  await expect(page).toHaveURL(/\/orders\/\d+/)
  const orderId = Number(page.url().match(/\/orders\/(\d+)/)?.[1])
  expect(orderId).toBeGreaterThan(0)
  await expect(page.getByTestId('order-created-banner')).toBeVisible()
  await expect(page.getByTestId('order-detail-no')).toHaveText(/^SF\d+/)
  const orderNo = (await page.getByTestId('order-detail-no').textContent())?.trim() ?? ''
  await expect(page.getByTestId('order-status-tag').first()).toHaveText('待处理')
  await expect(page.getByTestId('order-detail-total')).toHaveText('¥398.00')
  await expect(page.getByTestId('order-detail-address')).toHaveText(address)
  await expect(page.getByTestId('order-items-table')).toContainText('E2E 蓝牙耳机')
  await expect(page.getByTestId('order-items-table')).toContainText('¥199.00')

  // 校验后端真实数据：订单快照、状态、库存扣减与购物车清空
  const token = await apiLogin(request, email, password)
  const orderDetail = await apiGetOrder(request, token, orderId)
  expect(orderDetail.order_no).toBe(orderNo)
  expect(orderDetail.status).toBe('PENDING')
  expect(orderDetail.total_amount_cents).toBe(39800)
  expect(orderDetail.shipping_address).toBe(address)
  expect(orderDetail.items).toHaveLength(1)
  expect(orderDetail.items[0].product_name).toBe('E2E 蓝牙耳机')
  expect(orderDetail.items[0].unit_price_cents).toBe(19900)
  expect(orderDetail.items[0].quantity).toBe(2)

  const cartResponse = await request.get(`${API_BASE}/cart`, { headers: authHeaders(token) })
  expect(cartResponse.status()).toBe(200)
  const cartBody = (await cartResponse.json()) as { items: unknown[]; total_quantity: number }
  expect(cartBody.items).toHaveLength(0)
  expect(cartBody.total_quantity).toBe(0)

  const productAfter = await apiGetProduct(request, earphone.id)
  expect(productAfter.stock).toBe(stockBefore - 2)
})
