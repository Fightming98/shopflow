<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ShoppingCart } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ProductVisual from '@/components/common/ProductVisual.vue'
import { getCategories } from '@/api/categories'
import { getProduct } from '@/api/products'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import type { Category, Product } from '@/types/product'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

const product = ref<Product | null>(null)
const categoryName = ref('')
const loading = ref(true)
const notFound = ref(false)
const errorMessage = ref('')
const quantity = ref(1)
const adding = ref(false)
/** 确保快速切换商品 ID 时只接受最后一次请求的结果 */
let requestSeq = 0

const productId = computed(() => {
  const raw = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id
  return Number(raw)
})

const purchasable = computed(() => Boolean(product.value && product.value.stock > 0))
const maxQuantity = computed(() => Math.max(1, Math.min(99, product.value?.stock ?? 1)))

const stockInfo = computed(() => {
  const stock = product.value?.stock ?? 0
  if (stock <= 0) return { label: '暂时缺货', type: 'danger' as const }
  if (stock <= 5) return { label: `库存紧张 · 仅剩 ${stock} 件`, type: 'warning' as const }
  return { label: `有货 · 库存 ${stock} 件`, type: 'success' as const }
})

async function loadProduct(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  errorMessage.value = ''
  notFound.value = false
  product.value = null
  categoryName.value = ''
  quantity.value = 1

  if (!Number.isInteger(productId.value) || productId.value <= 0) {
    loading.value = false
    notFound.value = true
    return
  }

  try {
    // 商品详情为主请求；分类接口失败时仅退化为显示分类 ID，不影响商品展示
    const [detail, categories] = await Promise.all([
      getProduct(productId.value),
      getCategories().catch((): Category[] => []),
    ])
    if (seq !== requestSeq) return
    product.value = detail
    categoryName.value =
      categories.find((item) => item.id === detail.category_id)?.name ??
      `分类 #${detail.category_id}`
    quantity.value = 1
  } catch (error) {
    if (seq !== requestSeq) return
    if (error instanceof ApiError && error.code === 'PRODUCT_NOT_FOUND') {
      notFound.value = true
    } else {
      errorMessage.value = getApiErrorMessage(error, '商品详情加载失败')
    }
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  () => route.params.id,
  () => {
    void loadProduct()
  },
  { immediate: true },
)

function handleQuantityChange(value: number | undefined): void {
  if (typeof value === 'number' && Number.isInteger(value)) {
    quantity.value = Math.min(maxQuantity.value, Math.max(1, value))
  }
}

async function handleAddToCart(): Promise<void> {
  if (!product.value || !purchasable.value || adding.value) return
  if (!authStore.isAuthenticated) {
    ElMessage.info('请先登录后再加入购物车')
    await router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }

  adding.value = true
  try {
    await cartStore.addItem(product.value.id, quantity.value)
    ElMessage.success(`已将「${product.value.name}」加入购物车`)
  } catch (error) {
    showApiError(error, '加入购物车失败')
    // 商品可能已被管理员下架或删除，刷新详情以展示最新可购买状态
    if (
      error instanceof ApiError &&
      (error.code === 'PRODUCT_NOT_FOUND' || error.code === 'PRODUCT_UNAVAILABLE')
    ) {
      void loadProduct()
    }
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <div class="page-container">
    <RouterLink :to="{ name: 'products' }" class="back-link" data-testid="product-back-link">
      <ArrowLeft :size="16" aria-hidden="true" />
      返回商品列表
    </RouterLink>

    <div class="detail-shell content-card">
      <LoadingState v-if="loading" text="正在加载商品详情…" />

      <EmptyState
        v-else-if="notFound"
        title="商品不存在或已下架"
        description="该商品可能已被下架，去看看其他商品吧。"
        data-testid="product-not-found"
      >
        <RouterLink :to="{ name: 'products' }">
          <el-button type="primary">返回商品列表</el-button>
        </RouterLink>
      </EmptyState>

      <ErrorState
        v-else-if="errorMessage"
        title="商品详情加载失败"
        :message="errorMessage"
        @retry="loadProduct"
      />

      <div v-else-if="product" class="detail-grid">
        <div class="visual-column">
          <ProductVisual :name="product.name" :product-id="product.id" size="lg" />
          <p class="visual-note">
            后端商品数据暂不包含图片字段，此图为本地生成的示意图，不代表真实商品照片。
          </p>
        </div>

        <div class="info-column">
          <span class="category-chip">{{ categoryName }}</span>
          <h1 class="product-title" data-testid="product-detail-name">{{ product.name }}</h1>
          <p class="product-description">
            {{ product.description?.trim() || '暂无商品描述' }}
          </p>

          <div class="price-box">
            <span class="price-label">商品单价</span>
            <span class="price-value money" data-testid="product-detail-price">
              {{ formatMoney(product.price_cents) }}
            </span>
          </div>

          <div class="stock-row">
            <span class="info-label">库存状态</span>
            <el-tag :type="stockInfo.type" effect="light" round data-testid="product-detail-stock">
              {{ stockInfo.label }}
            </el-tag>
          </div>

          <el-alert
            v-if="!purchasable"
            class="stock-alert"
            type="error"
            :closable="false"
            show-icon
            title="该商品暂时缺货，无法购买"
            description="可以先将商品加入收藏或稍后再来查看库存情况。"
            data-testid="product-out-of-stock-alert"
          />

          <div class="purchase-row">
            <span class="info-label">购买数量</span>
            <el-input-number
              :model-value="quantity"
              :min="1"
              :max="maxQuantity"
              :disabled="!purchasable || adding"
              data-testid="product-quantity-input"
              @update:model-value="handleQuantityChange"
            />
            <span class="muted quantity-hint">单次最多购买 99 件</span>
          </div>

          <div class="action-row">
            <el-button
              type="primary"
              size="large"
              :disabled="!purchasable"
              :loading="adding"
              data-testid="add-to-cart-button"
              @click="handleAddToCart"
            >
              <ShoppingCart v-if="!adding" :size="17" class="btn-icon" aria-hidden="true" />
              {{ adding ? '加入中…' : purchasable ? '加入购物车' : '暂时缺货' }}
            </el-button>
            <RouterLink v-if="authStore.isAuthenticated" to="/cart">
              <el-button size="large">查看购物车</el-button>
            </RouterLink>
          </div>

          <p v-if="!authStore.isAuthenticated && purchasable" class="login-hint">
            登录后即可加入购物车并下单，点击「加入购物车」将前往登录页面。
          </p>

          <dl class="meta-list">
            <div>
              <dt>所属分类</dt>
              <dd>{{ categoryName }}</dd>
            </div>
            <div>
              <dt>商品编号</dt>
              <dd>#{{ product.id }}</dd>
            </div>
            <div>
              <dt>上架时间</dt>
              <dd>{{ formatDateTime(product.created_at) }}</dd>
            </div>
            <div>
              <dt>最近更新</dt>
              <dd>{{ formatDateTime(product.updated_at) }}</dd>
            </div>
          </dl>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 16px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.back-link:hover {
  color: var(--color-primary);
}

.detail-shell {
  overflow: hidden;
  min-height: 360px;
}

.detail-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr);
  gap: 36px;
  padding: 28px;
}

.visual-column {
  min-width: 0;
}

.visual-note {
  margin-top: 10px;
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.6;
}

.info-column {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.category-chip {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  padding: 3px 10px;
  border-radius: 999px;
}

.product-title {
  margin-top: 12px;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.3;
  color: var(--color-text);
}

.product-description {
  margin-top: 12px;
  font-size: 14px;
  line-height: 1.75;
  color: var(--color-text-secondary);
  white-space: pre-wrap;
}

.price-box {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 20px;
  padding: 14px 18px;
  border-radius: 12px;
  background: var(--color-bg);
  border: 1px solid var(--color-border);
  width: 100%;
}

.price-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.price-value {
  font-size: 30px;
  color: var(--color-primary-dark);
  letter-spacing: -0.02em;
}

.stock-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
}

.info-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-secondary);
  white-space: nowrap;
}

.stock-alert {
  margin-top: 14px;
}

.purchase-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 18px;
  flex-wrap: wrap;
}

.quantity-hint {
  font-size: 12px;
}

.action-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 18px;
  flex-wrap: wrap;
}

.btn-icon {
  margin-right: 6px;
}

.login-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.meta-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 20px;
  width: 100%;
  margin: 22px 0 0;
  padding-top: 18px;
  border-top: 1px solid var(--color-border);
}

.meta-list div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.meta-list dt {
  font-size: 11.5px;
  color: var(--color-text-muted);
}

.meta-list dd {
  margin: 0;
  font-size: 13px;
  color: var(--color-text);
  font-weight: 500;
}

@media (max-width: 860px) {
  .detail-grid {
    grid-template-columns: 1fr;
    gap: 22px;
    padding: 18px;
  }

  .product-title {
    font-size: 23px;
  }
}
</style>
