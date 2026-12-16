<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Boxes, RotateCcw, Search } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import { getCategories } from '@/api/categories'
import { adjustProductStock, getProducts } from '@/api/products'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatMoney } from '@/utils/format'
import { isValidStockDelta } from '@/utils/validators'
import type { Category, Product, ProductListParams } from '@/types/product'

const route = useRoute()

interface AdjustFormValues {
  amount: number
  reason: string
}

const initialKeyword = typeof route.query.keyword === 'string' ? route.query.keyword : ''

const categories = ref<Category[]>([])
const products = ref<Product[]>([])
const total = ref(0)
const loading = ref(true)
const errorMessage = ref('')

const filters = reactive<{
  keyword: string
  categoryId: number | null
  page: number
  pageSize: number
}>({
  keyword: initialKeyword,
  categoryId: null,
  page: 1,
  pageSize: 20,
})

let requestSeq = 0

const categoryNameMap = computed(() => {
  const map = new Map<number, string>()
  for (const category of categories.value) map.set(category.id, category.name)
  return map
})

// 调整库存弹窗状态
const dialogVisible = ref(false)
const selectedProduct = ref<Product | null>(null)
const mode = ref<'increase' | 'decrease'>('increase')
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive<AdjustFormValues>({ amount: 1, reason: '' })

const rules: FormRules<AdjustFormValues> = {
  amount: [
    {
      validator: (_rule, value, callback) => {
        if (typeof value !== 'number' || !Number.isInteger(value) || value < 1) {
          callback(new Error('调整数量必须为正整数'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
  reason: [
    {
      validator: (_rule, value, callback) => {
        if (String(value ?? '').length > 100) {
          callback(new Error('调整原因不能超过 100 个字符'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const delta = computed(() => {
  if (!Number.isInteger(form.amount) || form.amount < 1) return 0
  return mode.value === 'increase' ? form.amount : -form.amount
})

const newStock = computed(() => (selectedProduct.value?.stock ?? 0) + delta.value)
const wouldGoNegative = computed(
  () => Boolean(selectedProduct.value) && delta.value !== 0 && newStock.value < 0,
)

const canSubmitAdjust = computed(
  () =>
    Boolean(selectedProduct.value) &&
    isValidStockDelta(delta.value) &&
    !wouldGoNegative.value &&
    !submitting.value,
)

async function loadCategories(): Promise<void> {
  try {
    categories.value = await getCategories()
  } catch {
    categories.value = []
  }
}

async function loadProducts(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  errorMessage.value = ''
  try {
    const params: ProductListParams = {
      page: filters.page,
      page_size: filters.pageSize,
      sort: 'created_desc',
    }
    const keyword = filters.keyword.trim()
    if (keyword) params.keyword = keyword.slice(0, 50)
    if (filters.categoryId) params.category_id = filters.categoryId
    const data = await getProducts(params)
    if (seq !== requestSeq) return
    products.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq !== requestSeq) return
    products.value = []
    total.value = 0
    errorMessage.value = getApiErrorMessage(error, '库存列表加载失败')
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

onMounted(() => {
  void loadCategories()
  void loadProducts()
})

function applySearch(): void {
  filters.page = 1
  void loadProducts()
}

function resetFilters(): void {
  filters.keyword = ''
  filters.categoryId = null
  filters.page = 1
  void loadProducts()
}

function handlePageChange(page: number): void {
  filters.page = page
  void loadProducts()
}

function handleSizeChange(size: number): void {
  filters.pageSize = size
  filters.page = 1
  void loadProducts()
}

function openAdjust(product: Product): void {
  selectedProduct.value = product
  mode.value = 'increase'
  form.amount = 1
  form.reason = ''
  dialogVisible.value = true
  void nextTick(() => formRef.value?.clearValidate())
}

async function handleAdjust(): Promise<void> {
  if (!formRef.value || !selectedProduct.value || submitting.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  if (!Number.isInteger(form.amount) || form.amount < 1) {
    ElMessage.warning('调整数量必须为正整数')
    return
  }
  const computedDelta = mode.value === 'increase' ? form.amount : -form.amount
  if (!isValidStockDelta(computedDelta)) {
    ElMessage.warning('库存调整量必须为非零整数')
    return
  }
  if (wouldGoNegative.value) {
    ElMessage.warning(`减少数量不能超过当前库存 ${selectedProduct.value.stock} 件`)
    return
  }

  const targetProduct = selectedProduct.value
  submitting.value = true
  try {
    // 库存只能通过 API-014 调整：提交非零整数 delta 与可选原因，由后端校验并落库
    const updated = await adjustProductStock(targetProduct.id, {
      delta: computedDelta,
      reason: form.reason.trim() ? form.reason.trim() : null,
    })
    ElMessage.success(`库存调整成功，当前库存 ${updated.stock} 件`)
    dialogVisible.value = false
    // 调整成功后重新拉取列表，确保展示的库存与后端完全一致
    await loadProducts()
  } catch (error) {
    if (error instanceof ApiError && error.code === 'STOCK_INSUFFICIENT') {
      ElMessage.error({
        message: `库存不足：调整后库存不能为负数，当前库存 ${targetProduct.stock} 件`,
        grouping: true,
      })
    } else if (error instanceof ApiError && error.code === 'PRODUCT_NOT_FOUND') {
      showApiError(error)
      dialogVisible.value = false
      await loadProducts()
    } else {
      showApiError(error, '库存调整失败')
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="inventory-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">库存管理</h1>
        <p class="page-subtitle">通过库存调整接口增减商品库存，所有变更由后端校验并持久化</p>
      </div>
    </div>

    <el-alert
      class="inventory-tip"
      type="info"
      :closable="false"
      show-icon
      title="库存只能通过库存调整接口修改"
      description="每次调整需要填写非零整数增减量与可选原因；调整成功后页面会重新获取商品当前库存。"
    />

    <div class="filter-bar content-card">
      <div class="filter-item">
        <label for="inventory-keyword">关键词</label>
        <el-input
          id="inventory-keyword"
          v-model="filters.keyword"
          placeholder="搜索商品名称"
          maxlength="50"
          clearable
          data-testid="inventory-keyword"
          @keyup.enter="applySearch"
        />
      </div>
      <div class="filter-item">
        <label for="inventory-category">商品分类</label>
        <el-select
          id="inventory-category"
          v-model="filters.categoryId"
          placeholder="全部分类"
          clearable
          style="width: 100%"
          data-testid="inventory-category"
        >
          <el-option
            v-for="category in categories"
            :key="category.id"
            :label="category.name"
            :value="category.id"
          />
        </el-select>
      </div>
      <div class="filter-actions">
        <el-button type="primary" data-testid="inventory-search" @click="applySearch">
          <Search :size="15" class="btn-icon" aria-hidden="true" />
          查询
        </el-button>
        <el-button plain data-testid="inventory-reset" @click="resetFilters">
          <RotateCcw :size="15" class="btn-icon" aria-hidden="true" />
          重置
        </el-button>
      </div>
    </div>

    <div class="content-card table-card">
      <LoadingState v-if="loading" text="正在加载库存列表…" />
      <ErrorState
        v-else-if="errorMessage"
        title="库存列表加载失败"
        :message="errorMessage"
        @retry="loadProducts"
      />
      <EmptyState
        v-else-if="products.length === 0"
        title="没有找到商品"
        description="请调整筛选条件，或先前往商品管理创建商品。"
        data-testid="inventory-empty"
      >
        <el-button plain @click="resetFilters">重置筛选</el-button>
      </EmptyState>
      <template v-else>
        <el-table :data="products" stripe style="width: 100%" data-testid="inventory-table">
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column label="商品名称" min-width="200">
            <template #default="{ row }">
              <span class="product-name">{{ row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="所属分类" min-width="110">
            <template #default="{ row }">
              {{ categoryNameMap.get(row.category_id) || `分类 #${row.category_id}` }}
            </template>
          </el-table-column>
          <el-table-column label="单价" min-width="105" align="right">
            <template #default="{ row }">
              <span class="money">{{ formatMoney(row.price_cents) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="当前库存" width="130" align="center">
            <template #default="{ row }">
              <el-tag
                :type="row.stock <= 0 ? 'danger' : row.stock <= 5 ? 'warning' : 'success'"
                effect="light"
                round
                data-testid="inventory-stock-tag"
              >
                {{ row.stock }} 件
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="130" align="center" fixed="right">
            <template #default="{ row }">
              <el-button
                type="primary"
                plain
                size="small"
                :data-testid="`inventory-adjust-${row.id}`"
                @click="openAdjust(row)"
              >
                <Boxes :size="14" class="btn-icon" aria-hidden="true" />
                调整库存
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="pagination-bar">
          <el-pagination
            :current-page="filters.page"
            :page-size="filters.pageSize"
            :page-sizes="[10, 20, 40]"
            :total="total"
            layout="total, sizes, prev, pager, next"
            background
            @current-change="handlePageChange"
            @size-change="handleSizeChange"
          />
        </div>
      </template>
    </div>

    <el-dialog
      v-model="dialogVisible"
      title="调整库存"
      width="500px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <template v-if="selectedProduct">
        <div class="adjust-product">
          <div>
            <div class="adjust-product-name">{{ selectedProduct.name }}</div>
            <div class="adjust-product-meta muted">商品 ID：{{ selectedProduct.id }}</div>
          </div>
          <el-tag
            :type="selectedProduct.stock <= 0 ? 'danger' : selectedProduct.stock <= 5 ? 'warning' : 'success'"
            effect="light"
            round
          >
            当前库存 {{ selectedProduct.stock }} 件
          </el-tag>
        </div>

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
          <el-form-item label="调整方式">
            <el-radio-group v-model="mode" data-testid="inventory-mode-group">
              <el-radio-button value="increase" data-testid="inventory-mode-increase">
                增加库存
              </el-radio-button>
              <el-radio-button value="decrease" data-testid="inventory-mode-decrease">
                减少库存
              </el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="调整数量" prop="amount">
            <el-input-number
              v-model="form.amount"
              :min="1"
              :step="1"
              step-strictly
              data-testid="inventory-amount"
            />
            <span class="amount-unit">件</span>
          </el-form-item>

          <el-form-item label="调整原因（可选）" prop="reason">
            <el-input
              v-model="form.reason"
              placeholder="例如：盘点损耗、补货入库（最多 100 个字符）"
              maxlength="100"
              show-word-limit
              data-testid="inventory-reason"
            />
          </el-form-item>
        </el-form>

        <div class="stock-preview" :class="{ danger: wouldGoNegative }" data-testid="inventory-preview">
          <template v-if="wouldGoNegative">
            调整后库存将为 {{ newStock }} 件，不能为负数；当前库存最多可减少
            {{ selectedProduct.stock }} 件。
          </template>
          <template v-else>
            本次调整量：<strong>{{ delta > 0 ? `+${delta}` : delta }}</strong> 件，调整后库存：
            <strong>{{ newStock }} 件</strong>
          </template>
        </div>
      </template>

      <template #footer>
        <el-button :disabled="submitting" data-testid="inventory-cancel" @click="dialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          :disabled="!canSubmitAdjust"
          data-testid="inventory-submit"
          @click="handleAdjust"
        >
          {{ submitting ? '提交中…' : '确认调整' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 5px;
}

.inventory-tip {
  margin-bottom: 16px;
}

.filter-actions {
  display: flex;
  gap: 8px;
}

.product-name {
  font-weight: 600;
  color: var(--color-text);
}

.adjust-product {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  margin-bottom: 16px;
}

.adjust-product-name {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--color-text);
}

.adjust-product-meta {
  font-size: 12px;
  margin-top: 2px;
}

.amount-unit {
  margin-left: 8px;
  font-size: 13px;
  color: var(--color-text-secondary);
}

.stock-preview {
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
  font-size: 13px;
  line-height: 1.6;
}

.stock-preview.danger {
  background: var(--color-danger-soft);
  color: var(--color-danger);
}
</style>
