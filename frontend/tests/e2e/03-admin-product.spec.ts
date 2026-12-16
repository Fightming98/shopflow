import { expect, test } from '@playwright/test'
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  API_BASE,
  apiGetProduct,
  apiLogin,
  authHeaders,
  clickMessageBoxButton,
  loginViaUi,
} from './helpers'

/**
 * 测试 C：管理员商品管理
 * 管理员登录 -> 后台 -> 新建分类 -> 新建商品 -> 修改商品 -> 调整库存 -> 软删除商品
 */
test('测试 C：管理员分类、商品、库存与软删除全流程', async ({ page, request }) => {
  const suffix = `${Date.now()}`.slice(-6)
  const categoryName = `E2E测试分类${suffix}`
  const productName = `E2E 测试商品 ${suffix}`
  const editedProductName = `${productName} 已修改`

  // 1. 使用管理员账号登录
  await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD)
  await expect(page.getByTestId('admin-entry-link')).toBeVisible()

  // 2. 进入管理后台
  await page.getByTestId('admin-entry-link').click()
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByTestId('dashboard-entry-products')).toBeVisible()

  // 3. 新建商品分类
  await page.getByTestId('admin-nav-admin-categories').click()
  await expect(page).toHaveURL(/\/admin\/categories$/)
  await page.getByTestId('category-create-button').click()
  const categoryDialog = page.locator('.el-dialog')
  await expect(categoryDialog).toBeVisible()
  await categoryDialog.getByPlaceholder('请输入分类名称（1–50 个字符）').fill(categoryName)
  await categoryDialog
    .getByPlaceholder('请输入分类描述（最多 255 个字符）')
    .fill('E2E 自动化测试创建的临时分类')
  await page.getByTestId('category-form-submit').click()
  await expect(page.getByText('分类创建成功')).toBeVisible()
  await expect(page.getByTestId('category-table').getByText(categoryName)).toBeVisible()

  const categoriesResponse = await request.get(`${API_BASE}/categories`)
  expect(categoriesResponse.status()).toBe(200)
  const categoriesBody = (await categoriesResponse.json()) as {
    items: Array<{ id: number; name: string }>
  }
  const categoryId = categoriesBody.items.find((item) => item.name === categoryName)?.id
  expect(categoryId, '新建分类应真实写入后端').toBeTruthy()

  // 4. 新建商品
  await page.getByTestId('admin-nav-admin-products').click()
  await expect(page).toHaveURL(/\/admin\/products$/)
  await page.getByTestId('admin-product-create').click()
  await expect(page).toHaveURL(/\/admin\/products\/new$/)

  const categoryField = page.locator('.el-form-item').filter({ hasText: '商品分类' })
  await categoryField.locator('.el-select').click()
  await page.locator('.el-select-dropdown__item').filter({ hasText: categoryName }).click()
  await expect(categoryField).toContainText(categoryName)
  await page.getByPlaceholder('请输入商品名称（1–100 个字符）').fill(productName)
  await page
    .getByPlaceholder('请输入商品描述（最多 2000 个字符）')
    .fill('用于 E2E 商品管理流程测试')
  await page.getByPlaceholder('例如 199.00').fill('123.45')
  const stockInput = page.locator('.el-form-item').filter({ hasText: '初始库存' }).locator('input')
  await stockInput.fill('10')
  await stockInput.press('Tab')
  await page.getByTestId('product-form-submit').click()

  await expect(page).toHaveURL(/\/admin\/products$/)
  await expect(page.getByTestId('admin-product-table').getByText(productName)).toBeVisible()

  const searchResponse = await request.get(`${API_BASE}/products`, {
    params: { keyword: productName, page: 1, page_size: 20 },
  })
  expect(searchResponse.status()).toBe(200)
  const searchBody = (await searchResponse.json()) as {
    items: Array<{ id: number; name: string; price_cents: number; stock: number }>
  }
  const created = searchBody.items.find((item) => item.name === productName)
  expect(created, '新建商品应真实写入后端').toBeTruthy()
  const productId = created!.id
  expect(created!.price_cents).toBe(12345)
  expect(created!.stock).toBe(10)

  const productRow = page.locator('.el-table__row').filter({ hasText: productName })
  await expect(productRow.getByText('¥123.45')).toBeVisible()

  // 5. 修改商品（编辑页库存只读，不允许通过 PATCH 修改库存）
  await productRow.getByTestId(`admin-product-edit-${productId}`).click()
  await expect(page).toHaveURL(new RegExp(`/admin/products/${productId}/edit$`))
  await expect(page.getByTestId('product-form-stock-readonly')).toBeVisible()
  await expect(page.getByPlaceholder('例如 199.00')).toHaveValue('123.45')
  await page.getByPlaceholder('请输入商品名称（1–100 个字符）').fill(editedProductName)
  await page.getByPlaceholder('例如 199.00').fill('234.50')
  await page.getByTestId('product-form-submit').click()

  await expect(page).toHaveURL(/\/admin\/products$/)
  const editedRow = page.locator('.el-table__row').filter({ hasText: editedProductName })
  await expect(editedRow).toBeVisible()
  await expect(editedRow.getByText('¥234.50')).toBeVisible()

  const afterEdit = await apiGetProduct(request, productId)
  expect(afterEdit.name).toBe(editedProductName)
  expect(afterEdit.price_cents).toBe(23450)
  expect(afterEdit.stock).toBe(10)

  // 6. 调整库存（减少 3 件，填写调整原因）
  await page.getByTestId('admin-nav-admin-inventory').click()
  await expect(page).toHaveURL(/\/admin\/inventory$/)
  await page.getByPlaceholder('搜索商品名称', { exact: true }).fill('已修改')
  await page.getByTestId('inventory-search').click()
  const inventoryRow = page.locator('.el-table__row').filter({ hasText: editedProductName })
  await expect(inventoryRow).toBeVisible()
  await page.getByTestId(`inventory-adjust-${productId}`).click()

  const adjustDialog = page.locator('.el-dialog')
  await expect(adjustDialog).toBeVisible()
  await adjustDialog.getByText('减少库存').click()
  const amountInput = adjustDialog.locator('.el-input-number input')
  await amountInput.fill('3')
  await amountInput.press('Tab')
  await adjustDialog.getByPlaceholder('例如：盘点损耗、补货入库（最多 100 个字符）').fill('盘点损耗')
  await expect(adjustDialog.getByTestId('inventory-preview')).toContainText('调整后库存')
  await expect(adjustDialog.getByTestId('inventory-preview')).toContainText('7 件')
  await page.getByTestId('inventory-submit').click()

  await expect(page.getByText('库存调整成功，当前库存 7 件')).toBeVisible()
  await expect(inventoryRow.getByText('7 件')).toBeVisible()
  const afterAdjust = await apiGetProduct(request, productId)
  expect(afterAdjust.stock).toBe(7)

  // 7. 软删除商品（下架而非物理删除）
  await page.getByTestId('admin-nav-admin-products').click()
  await expect(page).toHaveURL(/\/admin\/products$/)
  await page.getByPlaceholder('搜索商品名称', { exact: true }).fill('已修改')
  await page.getByTestId('admin-product-search').click()
  const rowToDelete = page.locator('.el-table__row').filter({ hasText: editedProductName })
  await expect(rowToDelete).toBeVisible()
  await rowToDelete.getByTestId(`admin-product-delete-${productId}`).click()
  await clickMessageBoxButton(page, '确认删除')
  await expect(page.getByText(/已删除并下架/)).toBeVisible()
  await expect(rowToDelete).toHaveCount(0)

  const afterDelete = await request.get(`${API_BASE}/products/${productId}`)
  expect(afterDelete.status()).toBe(404)
  const afterDeleteBody = (await afterDelete.json()) as { error: { code: string } }
  expect(afterDeleteBody.error.code).toBe('PRODUCT_NOT_FOUND')

  // 分类下存在已软删除商品时仍不可删除（后端外键 RESTRICT 约束）
  const adminToken = await apiLogin(request, ADMIN_EMAIL, ADMIN_PASSWORD)
  const deleteCategoryResponse = await request.delete(`${API_BASE}/categories/${categoryId}`, {
    headers: authHeaders(adminToken),
  })
  expect(deleteCategoryResponse.status()).toBe(409)
  const deleteCategoryBody = (await deleteCategoryResponse.json()) as { error: { code: string } }
  expect(deleteCategoryBody.error.code).toBe('CATEGORY_HAS_PRODUCTS')
})
