<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Pencil, Plus, RotateCcw, Search, Trash2 } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import { getCategories } from '@/api/categories'
import { deleteProduct, getProducts } from '@/api/products'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import type { Category, Product, ProductListParams } from '@/types/product'

const router = useRouter()

const categories = ref<Category[]>([])
const products = ref<Product[]>([])
const total = ref(0)
const loading = ref(true)
const errorMessage = ref('')
const deletingId = ref<number | null>(null)

const filters = reactive<{
  keyword: string
  categoryId: number | null
  page: number
  pageSize: number
}>({
  keyword: '',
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

const hasFilters = computed(
  () => filters.keyword.trim() !== '' || filters.categoryId !== null,
)

async function loadCategories(): Promise<void> {
  try {
    categories.value = await getCategories()
  } catch {
    // 分类加载失败不阻塞商品列表，表格中会退化为显示分类 ID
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
    // 管理员商品列表复用公开列表接口 API-009，仅返回未软删除（上架）的商品
    const data = await getProducts(params)
    if (seq !== requestSeq) return
    products.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq !== requestSeq) return
    products.value = []
    total.value = 0
    errorMessage.value = getApiErrorMessage(error, '商品列表加载失败')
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

function goCreate(): void {
  void router.push({ name: 'admin-product-new' })
}

function goEdit(product: Product): void {
  void router.push({ name: 'admin-product-edit', params: { id: product.id } })
}

async function handleDelete(product: Product): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `确定删除商品「${product.name}」吗？该操作为软删除，商品将从商城下架，但历史订单明细与快照不受影响。`,
      '删除商品（软删除）',
      {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  deletingId.value = product.id
  try {
    await deleteProduct(product.id)
    ElMessage.success(`商品「${product.name}」已删除并下架`)
    // 删除当前页唯一商品时回到上一页，避免停留在空页
    if (products.value.length === 1 && filters.page > 1) {
      filters.page -= 1
    }
    await loadProducts()
  } catch (error) {
    showApiError(error, '删除商品失败')
    if (error instanceof ApiError && error.code === 'PRODUCT_NOT_FOUND') {
      await loadProducts()
    }
  } finally {
    deletingId.value = null
  }
}
</script>

<template>
  <div class="product-manage-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">商品管理</h1>
        <p class="page-subtitle">创建、编辑与软删除商品；商品删除后将从商城下架且不会物理删除</p>
      </div>
      <el-button type="primary" data-testid="admin-product-create" @click="goCreate">
        <Plus :size="16" class="btn-icon" aria-hidden="true" />
        新增商品
      </el-button>
    </div>

    <div class="filter-bar content-card">
      <div class="filter-item">
        <label for="admin-product-keyword">关键词</label>
        <el-input
          id="admin-product-keyword"
          v-model="filters.keyword"
          placeholder="搜索商品名称"
          maxlength="50"
          clearable
          data-testid="admin-product-keyword"
          @keyup.enter="applySearch"
        />
      </div>
      <div class="filter-item">
        <label for="admin-product-category">商品分类</label>
        <el-select
          id="admin-product-category"
          v-model="filters.categoryId"
          placeholder="全部分类"
          clearable
          style="width: 100%"
          data-testid="admin-product-category"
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
        <el-button type="primary" data-testid="admin-product-search" @click="applySearch">
          <Search :size="15" class="btn-icon" aria-hidden="true" />
          查询
        </el-button>
        <el-button plain data-testid="admin-product-reset" @click="resetFilters">
          <RotateCcw :size="15" class="btn-icon" aria-hidden="true" />
          重置
        </el-button>
      </div>
    </div>

    <div class="content-card table-card">
      <LoadingState v-if="loading" text="正在加载商品…" />
      <ErrorState
        v-else-if="errorMessage"
        title="商品列表加载失败"
        :message="errorMessage"
        @retry="loadProducts"
      />
      <EmptyState
        v-else-if="products.length === 0"
        :title="hasFilters ? '未找到符合条件的商品' : '暂无商品'"
        :description="
          hasFilters ? '请调整筛选条件后重试。' : '点击右上角「新增商品」创建第一个商品。'
        "
        data-testid="admin-product-empty"
      >
        <el-button v-if="hasFilters" plain @click="resetFilters">重置筛选</el-button>
        <el-button v-else type="primary" @click="goCreate">新增商品</el-button>
      </EmptyState>
      <template v-else>
        <el-table :data="products" stripe style="width: 100%" data-testid="admin-product-table">
          <el-table-column prop="id" label="ID" width="70" />
          <el-table-column label="商品名称" min-width="200">
            <template #default="{ row }">
              <div class="product-cell">
                <span class="product-name">{{ row.name }}</span>
                <span class="product-desc">{{ row.description || '暂无描述' }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="所属分类" min-width="110">
            <template #default="{ row }">
              {{ categoryNameMap.get(row.category_id) || `分类 #${row.category_id}` }}
            </template>
          </el-table-column>
          <el-table-column label="价格" min-width="105" align="right">
            <template #default="{ row }">
              <span class="money">{{ formatMoney(row.price_cents) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="库存" width="100" align="center">
            <template #default="{ row }">
              <el-tag
                :type="row.stock <= 0 ? 'danger' : row.stock <= 5 ? 'warning' : 'success'"
                effect="light"
                round
                size="small"
              >
                {{ row.stock }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="更新时间" min-width="165">
            <template #default="{ row }">
              <span class="time-text">{{ formatDateTime(row.updated_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" align="center" fixed="right">
            <template #default="{ row }">
              <el-button
                text
                type="primary"
                size="small"
                :data-testid="`admin-product-edit-${row.id}`"
                @click="goEdit(row)"
              >
                <Pencil :size="14" class="btn-icon" aria-hidden="true" />
                编辑
              </el-button>
              <el-button
                text
                type="danger"
                size="small"
                :loading="deletingId === row.id"
                :data-testid="`admin-product-delete-${row.id}`"
                @click="handleDelete(row)"
              >
                <Trash2 v-if="deletingId !== row.id" :size="14" class="btn-icon" aria-hidden="true" />
                删除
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
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 5px;
}

.filter-actions {
  display: flex;
  gap: 8px;
}

.product-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.product-name {
  font-weight: 600;
  color: var(--color-text);
}

.product-desc {
  font-size: 12px;
  color: var(--color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 280px;
}

.time-text {
  font-size: 12.5px;
  color: var(--color-text-secondary);
}
</style>
