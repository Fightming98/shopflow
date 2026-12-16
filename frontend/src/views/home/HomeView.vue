<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  ClipboardList,
  LayoutDashboard,
  Package,
  Search,
  ShieldCheck,
  ShoppingCart,
  Tags,
} from 'lucide-vue-next'
import ErrorState from '@/components/common/ErrorState.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ProductCard from '@/components/product/ProductCard.vue'
import { getCategories } from '@/api/categories'
import { getProducts } from '@/api/products'
import { useAuthStore } from '@/stores/auth'
import { getApiErrorMessage } from '@/utils/error'
import type { Category, Product } from '@/types/product'

const router = useRouter()
const authStore = useAuthStore()

const categories = ref<Category[]>([])
const categoriesLoading = ref(true)
const categoriesError = ref('')

const products = ref<Product[]>([])
const productsTotal = ref(0)
const productsLoading = ref(true)
const productsError = ref('')

const heroKeyword = ref('')

const categoryNameMap = computed(() => {
  const map = new Map<number, string>()
  for (const category of categories.value) map.set(category.id, category.name)
  return map
})

async function loadCategories(): Promise<void> {
  categoriesLoading.value = true
  categoriesError.value = ''
  try {
    categories.value = await getCategories()
  } catch (error) {
    categoriesError.value = getApiErrorMessage(error, '商品分类加载失败')
  } finally {
    categoriesLoading.value = false
  }
}

async function loadProducts(): Promise<void> {
  productsLoading.value = true
  productsError.value = ''
  try {
    // 后端无首页推荐接口，使用真实商品列表接口获取最新上架商品展示
    const data = await getProducts({ page: 1, page_size: 8, sort: 'created_desc' })
    products.value = data.items
    productsTotal.value = data.total
  } catch (error) {
    productsError.value = getApiErrorMessage(error, '商品加载失败')
  } finally {
    productsLoading.value = false
  }
}

onMounted(() => {
  void loadCategories()
  void loadProducts()
})

function submitHeroSearch(): void {
  const keyword = heroKeyword.value.trim().slice(0, 50)
  void router.push({ name: 'products', query: keyword ? { keyword } : {} })
}
</script>

<template>
  <div class="home-page">
    <!-- Hero 区域：品牌信息、搜索入口与真实接口数量 -->
    <section class="hero">
      <div class="hero-inner">
        <div class="hero-copy">
          <span class="hero-eyebrow">Modern Minimal Commerce</span>
          <h1 class="hero-title">发现值得入手的品质好物</h1>
          <p class="hero-desc">
            浏览精选商品、加入购物车并一键完成整单结算。商品、价格与库存均实时来自 ShopFlow 后端服务。
          </p>
          <form class="hero-search" role="search" @submit.prevent="submitHeroSearch">
            <el-input
              v-model="heroKeyword"
              size="large"
              placeholder="搜索你感兴趣的商品，例如：耳机、咖啡…"
              maxlength="50"
              clearable
              aria-label="搜索商品"
              data-testid="home-search-input"
            >
              <template #prefix>
                <Search :size="17" aria-hidden="true" />
              </template>
            </el-input>
            <el-button type="primary" size="large" native-type="submit" data-testid="home-search-button">
              搜索商品
            </el-button>
          </form>
          <div class="hero-actions">
            <RouterLink to="/products">
              <el-button size="large" data-testid="home-browse-link">
                浏览全部商品
                <ArrowRight :size="16" class="btn-icon-right" aria-hidden="true" />
              </el-button>
            </RouterLink>
            <RouterLink v-if="authStore.isAdmin" to="/admin">
              <el-button type="primary" plain size="large" data-testid="home-admin-entry">
                <LayoutDashboard :size="16" class="btn-icon" aria-hidden="true" />
                进入管理后台
              </el-button>
            </RouterLink>
          </div>
          <div class="hero-facts">
            <div class="fact">
              <span class="fact-value">{{ productsTotal }}</span>
              <span class="fact-label">在售商品（实时接口）</span>
            </div>
            <div class="fact-divider" aria-hidden="true"></div>
            <div class="fact">
              <span class="fact-value">{{ categories.length }}</span>
              <span class="fact-label">商品分类（实时接口）</span>
            </div>
          </div>
        </div>

        <div class="hero-panel" aria-hidden="true">
          <div class="panel-card panel-card-main">
            <div class="panel-icon-box">
              <ShoppingCart :size="28" />
            </div>
            <div>
              <div class="panel-label">整单结算</div>
              <div class="panel-value">快捷下单流程</div>
            </div>
          </div>
          <div class="panel-card panel-card-top">
            <Package :size="20" />
            <span>真实商品数据</span>
          </div>
          <div class="panel-card panel-card-bottom">
            <ShieldCheck :size="20" />
            <span>订单快照保障</span>
          </div>
          <div class="panel-ring"></div>
        </div>
      </div>
    </section>

    <!-- 分类导航：来自 API-004 -->
    <section class="section page-container">
      <div class="section-heading">
        <div>
          <h2 class="section-title">商品分类</h2>
          <p class="section-subtitle">按分类快速找到想要的商品</p>
        </div>
        <RouterLink to="/products" class="link-primary more-link">
          全部商品
          <ArrowRight :size="15" aria-hidden="true" />
        </RouterLink>
      </div>

      <LoadingState v-if="categoriesLoading && categories.length === 0" text="正在加载分类…" />
      <ErrorState
        v-else-if="categoriesError && categories.length === 0"
        title="分类加载失败"
        :message="categoriesError"
        @retry="loadCategories"
      />
      <EmptyState
        v-else-if="categories.length === 0"
        title="暂无商品分类"
        description="管理员在后台创建分类后会显示在这里。"
      />
      <div v-else class="category-grid" data-testid="home-category-grid">
        <RouterLink
          v-for="(category, index) in categories"
          :key="category.id"
          :to="{ name: 'products', query: { category_id: String(category.id) } }"
          class="category-card"
          :class="`cat-palette-${index % 4}`"
          :data-testid="`home-category-${category.id}`"
        >
          <span class="category-icon" aria-hidden="true">
            <Tags :size="20" />
          </span>
          <div class="category-info">
            <h3 class="category-name">{{ category.name }}</h3>
            <p class="category-desc">{{ category.description || '探索该分类下的商品' }}</p>
          </div>
          <ArrowRight :size="16" class="category-arrow" aria-hidden="true" />
        </RouterLink>
      </div>
    </section>

    <!-- 精选商品（最新上架）：来自 API-009 -->
    <section class="section page-container products-section">
      <div class="section-heading">
        <div>
          <h2 class="section-title">精选商品</h2>
          <p class="section-subtitle">最新上架的商品，数据实时来自商品列表接口</p>
        </div>
        <RouterLink to="/products" class="link-primary more-link">
          查看全部
          <ArrowRight :size="15" aria-hidden="true" />
        </RouterLink>
      </div>

      <LoadingState v-if="productsLoading && products.length === 0" text="正在加载商品…" />
      <ErrorState
        v-else-if="productsError && products.length === 0"
        title="商品加载失败"
        :message="productsError"
        @retry="loadProducts"
      />
      <EmptyState
        v-else-if="products.length === 0"
        title="暂无上架商品"
        description="商品上架后会第一时间展示在这里。"
      >
        <RouterLink to="/products">
          <el-button type="primary">前往商品列表</el-button>
        </RouterLink>
      </EmptyState>
      <div v-else class="product-grid" data-testid="home-product-grid">
        <ProductCard
          v-for="product in products"
          :key="product.id"
          :product="product"
          :category-name="categoryNameMap.get(product.category_id)"
        />
      </div>
    </section>

    <!-- 平台能力说明：如实描述当前已实现的后端能力 -->
    <section class="section page-container">
      <div class="feature-grid">
        <div class="feature-card content-card">
          <span class="feature-icon" aria-hidden="true"><Package :size="20" /></span>
          <h3>真实商品目录</h3>
          <p>商品、分类、价格与库存全部来自后端接口，支持关键词、分类、价格区间筛选与排序。</p>
        </div>
        <div class="feature-card content-card">
          <span class="feature-icon" aria-hidden="true"><ClipboardList :size="20" /></span>
          <h3>整单安全结算</h3>
          <p>下单时后端原子扣减库存、固化商品名称与成交价格快照，并同步清空购物车。</p>
        </div>
        <div class="feature-card content-card">
          <span class="feature-icon" aria-hidden="true"><ShieldCheck :size="20" /></span>
          <h3>订单清晰可查</h3>
          <p>我的订单支持按状态筛选、查看快照明细，待处理订单可在确认后取消并恢复库存。</p>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.home-page {
  padding-bottom: 12px;
}

.hero {
  background:
    radial-gradient(circle at 85% 20%, rgba(37, 99, 235, 0.09), transparent 42%),
    linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  border-bottom: 1px solid var(--color-border);
}

.hero-inner {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  align-items: center;
  gap: 48px;
  max-width: var(--container-width);
  margin: 0 auto;
  padding: 56px 24px 48px;
}

.hero-eyebrow {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  padding: 5px 11px;
  border-radius: 999px;
}

.hero-title {
  margin-top: 16px;
  font-size: 42px;
  line-height: 1.18;
  font-weight: 800;
  letter-spacing: -0.035em;
  color: var(--color-text);
}

.hero-desc {
  margin-top: 14px;
  max-width: 520px;
  font-size: 15px;
  line-height: 1.75;
  color: var(--color-text-secondary);
}

.hero-search {
  display: flex;
  gap: 10px;
  margin-top: 24px;
  max-width: 540px;
}

.hero-search :deep(.el-input) {
  flex: 1;
}

.hero-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.btn-icon {
  margin-right: 6px;
}

.btn-icon-right {
  margin-left: 6px;
}

.hero-facts {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-top: 30px;
}

.fact {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.fact-value {
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--color-text);
  font-variant-numeric: tabular-nums;
}

.fact-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.fact-divider {
  width: 1px;
  height: 34px;
  background: var(--color-border);
}

.hero-panel {
  position: relative;
  height: 320px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.panel-ring {
  position: absolute;
  width: 280px;
  height: 280px;
  border-radius: 50%;
  background: linear-gradient(145deg, #dbeafe 0%, #eff6ff 60%, #ffffff 100%);
  border: 1px solid #e0ecff;
}

.panel-card {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 14px;
  box-shadow: var(--shadow-md);
  padding: 12px 16px;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}

.panel-card-main {
  padding: 18px 20px;
  gap: 14px;
  z-index: 2;
}

.panel-icon-box {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 14px;
  background: var(--color-primary);
  color: #fff;
}

.panel-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.panel-value {
  font-size: 16px;
  font-weight: 700;
}

.panel-card-top {
  position: absolute;
  top: 28px;
  right: 12px;
  color: var(--color-primary-dark);
}

.panel-card-bottom {
  position: absolute;
  bottom: 28px;
  left: 8px;
  color: var(--color-success);
}

.section {
  padding-top: 38px;
  padding-bottom: 8px;
}

.section-subtitle {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-text-secondary);
}

.more-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13.5px;
  white-space: nowrap;
}

.category-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 14px;
}

.category-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  box-shadow: var(--shadow-sm);
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease,
    border-color 0.16s ease;
  --cat-bg: var(--color-primary-soft);
  --cat-fg: var(--color-primary);
}

.category-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: #bfdbfe;
}

.category-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: var(--cat-bg);
  color: var(--cat-fg);
  flex-shrink: 0;
}

.category-info {
  min-width: 0;
  flex: 1;
}

.category-name {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--color-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.category-desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.category-arrow {
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.cat-palette-1 {
  --cat-bg: #effaf5;
  --cat-fg: #0f766e;
}

.cat-palette-2 {
  --cat-bg: #fff7ed;
  --cat-fg: #c2410c;
}

.cat-palette-3 {
  --cat-bg: #f5f3ff;
  --cat-fg: #6d28d9;
}

.products-section {
  padding-top: 42px;
}

.product-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  padding-top: 18px;
}

.feature-card {
  padding: 20px;
}

.feature-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  margin-bottom: 12px;
}

.feature-card h3 {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 6px;
}

.feature-card p {
  font-size: 13px;
  line-height: 1.7;
  color: var(--color-text-secondary);
}

@media (max-width: 1024px) {
  .hero-title {
    font-size: 34px;
  }

  .product-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .hero-inner {
    grid-template-columns: 1fr;
    gap: 28px;
    padding: 38px 20px 34px;
  }

  .hero-panel {
    display: none;
  }

  .product-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .feature-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .hero-inner {
    padding: 30px 16px 28px;
  }

  .hero-title {
    font-size: 28px;
  }

  .hero-search {
    flex-direction: column;
  }

  .category-grid {
    grid-template-columns: 1fr;
  }

  .product-grid {
    gap: 12px;
  }

  .page-container {
    padding-left: 16px;
    padding-right: 16px;
  }
}
</style>
