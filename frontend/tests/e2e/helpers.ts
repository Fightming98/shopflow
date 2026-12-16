import { expect, type APIRequestContext, type Page } from '@playwright/test'

/** 后端 API 基地址（E2E 启动的隔离测试后端，非生产/开发数据库） */
export const API_BASE = 'http://127.0.0.1:8000/api/v1'

export const ADMIN_EMAIL = 'admin.e2e@shopflow-demo.com'
export const ADMIN_PASSWORD = 'AdminE2e123'
export const USER_EMAIL = 'user.e2e@shopflow-demo.com'
export const USER_PASSWORD = 'UserE2e123'
export const DEFAULT_PASSWORD = 'Passw0rd123'

export interface ApiUser {
  id: number
  email: string
  nickname: string
  role: 'user' | 'admin'
  created_at: string
}

export interface ApiProduct {
  id: number
  category_id: number
  name: string
  description: string | null
  price_cents: number
  stock: number
}

export interface ApiOrder {
  id: number
  order_no: string
  status: string
  total_amount_cents: number
  shipping_address: string
  cancelled_at: string | null
  user_id?: number
  items: Array<{
    id: number
    product_id: number
    product_name: string
    unit_price_cents: number
    quantity: number
    subtotal_cents: number
  }>
}

export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details?: Array<Record<string, unknown>>
  }
}

export function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` }
}

export async function apiLogin(
  request: APIRequestContext,
  email: string,
  password: string,
): Promise<string> {
  const response = await request.post(`${API_BASE}/auth/login`, {
    data: { email, password },
  })
  expect(response.status(), `账号 ${email} 登录应返回 200`).toBe(200)
  const body = (await response.json()) as { access_token: string }
  expect(body.access_token).toBeTruthy()
  return body.access_token
}

export async function apiGetMe(request: APIRequestContext, token: string): Promise<ApiUser> {
  const response = await request.get(`${API_BASE}/users/me`, {
    headers: authHeaders(token),
  })
  expect(response.status()).toBe(200)
  return (await response.json()) as ApiUser
}

export async function apiRegister(
  request: APIRequestContext,
  email: string,
  password: string,
  nickname: string,
): Promise<ApiUser> {
  const response = await request.post(`${API_BASE}/auth/register`, {
    data: { email, password, nickname },
  })
  expect(response.status(), `注册 ${email} 应返回 201`).toBe(201)
  return (await response.json()) as ApiUser
}

export interface TestAccount {
  email: string
  password: string
  nickname: string
  user: ApiUser
}

/** 每次创建全新普通用户，避免账号之间的购物车与订单数据互相干扰 */
export async function registerFreshUser(
  request: APIRequestContext,
  prefix: string,
): Promise<TestAccount> {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 10000)}`
  const email = `${prefix}.${suffix}@example.com`
  const password = DEFAULT_PASSWORD
  const nickname = `测试用户${suffix.slice(-4)}`
  const user = await apiRegister(request, email, password, nickname)
  return { email, password, nickname, user }
}

export async function apiGetProducts(
  request: APIRequestContext,
  params: Record<string, string | number> = {},
): Promise<ApiProduct[]> {
  const response = await request.get(`${API_BASE}/products`, { params })
  expect(response.status()).toBe(200)
  const body = (await response.json()) as { items: ApiProduct[] }
  return body.items
}

export async function apiFindProductByName(
  request: APIRequestContext,
  name: string,
): Promise<ApiProduct> {
  const items = await apiGetProducts(request, { keyword: name, page: 1, page_size: 100 })
  const matched = items.find((item) => item.name === name)
  expect(matched, `应能通过公开商品接口找到「${name}」`).toBeTruthy()
  return matched as ApiProduct
}

export async function apiGetProduct(
  request: APIRequestContext,
  productId: number,
): Promise<ApiProduct> {
  const response = await request.get(`${API_BASE}/products/${productId}`)
  expect(response.status()).toBe(200)
  return (await response.json()) as ApiProduct
}

export async function apiClearCart(request: APIRequestContext, token: string): Promise<void> {
  const response = await request.delete(`${API_BASE}/cart`, { headers: authHeaders(token) })
  expect(response.status()).toBe(204)
}

export async function apiAddToCart(
  request: APIRequestContext,
  token: string,
  productId: number,
  quantity: number,
): Promise<void> {
  const response = await request.post(`${API_BASE}/cart/items`, {
    headers: authHeaders(token),
    data: { product_id: productId, quantity },
  })
  expect(response.status(), '加入购物车应返回 201').toBe(201)
}

export async function apiCreateOrder(
  request: APIRequestContext,
  token: string,
  address: string,
): Promise<ApiOrder> {
  const response = await request.post(`${API_BASE}/orders`, {
    headers: authHeaders(token),
    data: { shipping_address: address },
  })
  expect(response.status(), '创建订单应返回 201').toBe(201)
  return (await response.json()) as ApiOrder
}

export async function apiGetOrder(
  request: APIRequestContext,
  token: string,
  orderId: number,
): Promise<ApiOrder> {
  const response = await request.get(`${API_BASE}/orders/${orderId}`, {
    headers: authHeaders(token),
  })
  expect(response.status()).toBe(200)
  return (await response.json()) as ApiOrder
}

/** 通过登录页 UI 完成登录（默认登录成功后会离开 /login） */
export async function loginViaUi(
  page: Page,
  email: string,
  password: string,
): Promise<void> {
  await page.goto('/login')
  await page.getByPlaceholder('请输入邮箱，如 user@example.com').fill(email)
  await page.getByPlaceholder('请输入密码').fill(password)
  await page.getByTestId('login-submit-button').click()
  await expect(page).not.toHaveURL(/\/login/)
}

/** 在 Element Plus 确认弹窗中点击指定文案按钮 */
export async function clickMessageBoxButton(page: Page, text: string): Promise<void> {
  const messageBox = page.locator('.el-message-box')
  await expect(messageBox).toBeVisible()
  await messageBox.getByRole('button', { name: text, exact: true }).click()
}
