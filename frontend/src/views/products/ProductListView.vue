<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ProductCard from '@/components/product/ProductCard.vue'
import ProductFiltersPanel from '@/components/product/ProductFilters.vue'
import { getCategories } from '@/api/categories'
import { getProducts } from '@/api/products'
import { getApiErrorMessage } from '@/utils/error'
import {
  buildProductListParams,
  buildProductRouteQuery,
  formToFilters,
  parseProductFiltersFromQuery,
  type ProductFilterForm,
  type ProductFilters,
} from '@/utils/productQuery'
import type { Category, Product } from '@/types/product'

const route = useRoute()
const router = useRouter()

// 筛选状态完全由 URL query 驱动，保证刷新、前进后退与复制链接结果一致
const filters = computed(() => parseProductFiltersFromQuery(route.query as Record<string, unknown>))

const categories = ref<Category[]>([])
const categoriesLoading = ref(true)
const categoriesError = ref('')

const products = ref<Product[]>([])
const total = ref(0)
const loading = ref(false)
const listError = ref('')

// 防止快速切换筛选时旧请求晚于新请求返回而覆盖列表
let requestSeq = 0

const categoryNameMap = computed(() => {
  const map = new Map<number, string>()
  for (const category of categories.value) map.set(category.id, category.name)
  return map
})

const hasActiveFilters = computed(
  () =>
    filters.value.keyword !== '' ||
    filters.value.categoryId !== null ||
    filters.value.minPriceCents !== null ||
    filters.value.maxPriceCents !== null ||
    filters.value.sort !== 'created_desc',
)

async function loadCategories(): Promise<void> {
  categoriesLoading.value = true
  categoriesError.value = ''
  try {
    categories.value = await getCategories()
  } catch (error) {
    categoriesError.value = getApiErrorMessage(error, '分类加载失败')
  } finally {
    categoriesLoading.value = false
  }
}

async function loadProducts(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  listError.value = ''
  try {
    // 所有筛选、排序、分页都交给后端 API-009 处理，不在前端对当前页数据做假分页
    const data = await getProducts(buildProductListParams(filters.value))
    if (seq !== requestSeq) return
    products.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq !== requestSeq) return
    products.value = []
    total.value = 0
    listError.value = getApiErrorMessage(error, '商品列表加载失败')
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

onMounted(() => {
  void loadCategories()
})

// 路由 query 变化时重新请求后端
watch(
  () => route.query,
  () => {
    void loadProducts()
  },
  { immediate: true },
)

function navigateWithFilters(next: ProductFilters): void {
  const query = buildProductRouteQuery(next)
  const resolved = router.resolve({ name: 'products', query })
  if (resolved.fullPath === route.fullPath) {
    void loadProducts()
    return
  }
  // 使用 push 让浏览器前进/后退可以恢复上一次筛选条件
  void router.push({ name: 'products', query })
}

function handleSearch(form: ProductFilterForm): void {
  const result = formToFilters(form, filters.value.pageSize)
  if (!result.ok) {
    ElMessage.warning(result.message)
    return
  }
  navigateWithFilters(result.filters)
}

function handleReset(): void {
  navigateWithFilters({
    keyword: '',
    categoryId: null,
    minPriceCents: null,
    maxPriceCents: null,
    sort: 'created_desc',
    page: 1,
    pageSize: filters.value.pageSize,
  })
}

function handlePageChange(page: number): void {
  navigateWithFilters({ ...filters.value, page })
}

function handleSizeChange(pageSize: number): void {
  navigateWithFilters({ ...filters.value, page: 1, pageSize })
}
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">全部商品</h1>
        <p class="page-subtitle">支持关键词、分类与价格区间筛选，结果由后端接口实时计算</p>
      </div>
    </div>

    <div class="products-layout">
      <aside class="filters-column">
        <ProductFiltersPanel
          :categories="categories"
          :filters="filters"
          :loading="loading"
          @search="handleSearch"
          @reset="handleReset"
        />
        <p v-if="categoriesError" class="category-error">
          分类加载失败：{{ categoriesError }}
          <button type="button" class="text-btn" @click="loadCategories">重试</button>
        </p>
      </aside>

      <section class="products-column">
        <div class="toolbar content-card">
          <span class="result-summary" data-testid="product-result-count">
            <template v-if="loading">正在查询商品…</template>
            <template v-else-if="!listError">共找到 {{ total }} 件商品</template>
            <template v-else>商品加载失败</template>
          </span>
          <span v-if="categoriesLoading" class="muted small-text">分类加载中…</span>
        </div>

        <div class="results content-card">
          <LoadingState v-if="loading" text="正在加载商品列表…" />
          <ErrorState
            v-else-if="listError"
            title="商品列表加载失败"
            :message="listError"
            @retry="loadProducts"
          />
          <EmptyState
            v-else-if="products.length === 0"
            title="没有找到符合条件的商品"
            :description="
              hasActiveFilters
                ? '可以尝试调整关键词、分类或价格区间后重新搜索。'
                : '当前暂无上架商品，请稍后再来看看。'
            "
            data-testid="product-empty-state"
          >
            <el-button v-if="hasActiveFilters" type="primary" @click="handleReset">
              重置筛选条件
            </el-button>
          </EmptyState>
          <template v-else>
            <div class="product-grid" data-testid="product-grid">
              <ProductCard
                v-for="product in products"
                :key="product.id"
                :product="product"
                :category-name="categoryNameMap.get(product.category_id)"
              />
            </div>
            <div class="pagination-bar" data-testid="product-pagination">
              <el-pagination
                :current-page="filters.page"
                :page-size="filters.pageSize"
                :page-sizes="[12, 20, 40]"
                :total="total"
                layout="total, sizes, prev, pager, next, jumper"
                background
                @current-change="handlePageChange"
                @size-change="handleSizeChange"
              />
            </div>
          </template>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.products-layout {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
}

.filters-column {
  min-width: 0;
}

.category-error {
  margin-top: 10px;
  font-size: 12px;
  color: var(--color-warning);
  line-height: 1.6;
}

.text-btn {
  border: none;
  background: transparent;
  padding: 0 2px;
  color: var(--color-primary);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: underline;
}

.products-column {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 18px;
}

.result-summary {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--color-text);
}

.small-text {
  font-size: 12px;
}

.results {
  overflow: hidden;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(196px, 1fr));
  gap: 16px;
  padding: 18px;
}

@media (max-width: 960px) {
  .products-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .product-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
    padding: 12px;
  }
}
</style>
