<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowRight, ShoppingCart, Trash2 } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import ProductVisual from '@/components/common/ProductVisual.vue'
import CartSummary from '@/components/cart/CartSummary.vue'
import { useCartStore } from '@/stores/cart'
import { getApiErrorMessage, showApiError } from '@/utils/error'
import { formatMoney } from '@/utils/format'
import type { CartItem } from '@/types/cart'

const router = useRouter()
const cartStore = useCartStore()

const loading = ref(true)
const loadError = ref('')
const busyItemId = ref<number | null>(null)
const clearing = ref(false)

const isEmpty = computed(() => cartStore.items.length === 0)

async function loadCart(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    await cartStore.fetchCart()
  } catch (error) {
    loadError.value = getApiErrorMessage(error, '购物车加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadCart()
})

async function handleQuantityChange(item: CartItem, value: number | undefined): Promise<void> {
  if (!item.available || busyItemId.value !== null) return
  if (typeof value !== 'number' || !Number.isInteger(value)) return
  if (value < 1 || value > 99 || value === item.quantity) return
  busyItemId.value = item.id
  try {
    // 数量变更后由 store 重新拉取购物车，合计金额始终使用后端返回结果
    await cartStore.updateItem(item.id, value)
    ElMessage.success('购物车数量已更新')
  } catch (error) {
    showApiError(error, '修改数量失败')
    if (error instanceof Error && 'code' in error && error.code === 'CART_ITEM_NOT_FOUND') {
      void loadCart()
    }
  } finally {
    busyItemId.value = null
  }
}

async function handleRemove(item: CartItem): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `确定要从购物车移除「${item.product_name}」吗？`,
      '移除商品',
      {
        type: 'warning',
        confirmButtonText: '确认移除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  busyItemId.value = item.id
  try {
    await cartStore.removeItem(item.id)
    ElMessage.success('已移除商品')
  } catch (error) {
    showApiError(error, '移除商品失败')
    if (error instanceof Error && 'code' in error && error.code === 'CART_ITEM_NOT_FOUND') {
      void loadCart()
    }
  } finally {
    busyItemId.value = null
  }
}

async function handleClear(): Promise<void> {
  if (isEmpty.value) return
  try {
    await ElMessageBox.confirm('确定要清空购物车中的全部商品吗？', '清空购物车', {
      type: 'warning',
      confirmButtonText: '确认清空',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  clearing.value = true
  try {
    await cartStore.clearAll()
    ElMessage.success('购物车已清空')
  } catch (error) {
    showApiError(error, '清空购物车失败')
  } finally {
    clearing.value = false
  }
}

function goCheckout(): void {
  if (cartStore.totalQuantity <= 0 || cartStore.hasUnavailableItems) return
  void router.push({ name: 'checkout' })
}
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">购物车</h1>
        <p class="page-subtitle">
          <template v-if="!loading && !loadError && !isEmpty">
            共 {{ cartStore.totalQuantity }} 件可购商品
          </template>
          <template v-else>管理你准备购买的商品</template>
        </p>
      </div>
      <el-button
        v-if="!loading && !loadError && !isEmpty"
        plain
        type="danger"
        :loading="clearing"
        data-testid="cart-clear-button"
        @click="handleClear"
      >
        <Trash2 :size="15" class="btn-icon" aria-hidden="true" />
        清空购物车
      </el-button>
    </div>

    <div v-if="loading" class="content-card">
      <LoadingState text="正在加载购物车…" />
    </div>

    <div v-else-if="loadError && isEmpty" class="content-card">
      <ErrorState title="购物车加载失败" :message="loadError" @retry="loadCart" />
    </div>

    <div v-else-if="isEmpty" class="content-card">
      <EmptyState
        title="购物车还是空的"
        description="去商品列表挑选心仪的商品加入购物车吧。"
        data-testid="cart-empty-state"
      >
        <RouterLink :to="{ name: 'products' }">
          <el-button type="primary">
            <ShoppingCart :size="16" class="btn-icon" aria-hidden="true" />
            去逛逛
          </el-button>
        </RouterLink>
      </EmptyState>
    </div>

    <div v-else class="cart-layout">
      <section class="cart-list content-card">
        <el-alert
          v-if="cartStore.hasUnavailableItems"
          class="unavailable-alert"
          type="warning"
          :closable="false"
          show-icon
          title="购物车中包含已下架商品"
          :description="`有 ${cartStore.unavailableItems.length} 件商品已下架，不计入合计金额与数量，请移除后再提交订单。`"
          data-testid="cart-unavailable-alert"
        />

        <div class="cart-list-header">
          <span>商品信息</span>
          <span>数量</span>
          <span>小计</span>
          <span>操作</span>
        </div>

        <div
          v-for="item in cartStore.items"
          :key="item.id"
          class="cart-row"
          :class="{ unavailable: !item.available }"
          data-testid="cart-item-row"
        >
          <div class="item-main">
            <div class="item-thumb">
              <ProductVisual :name="item.product_name" :product-id="item.product_id" size="sm" />
            </div>
            <div class="item-info">
              <RouterLink
                v-if="item.available"
                :to="{ name: 'product-detail', params: { id: item.product_id } }"
                class="item-name link-primary"
              >
                {{ item.product_name }}
              </RouterLink>
              <span v-else class="item-name">{{ item.product_name }}</span>
              <div class="item-meta">
                <span>单价：{{ formatMoney(item.unit_price_cents) }}</span>
                <el-tag
                  v-if="!item.available"
                  type="danger"
                  size="small"
                  effect="light"
                  data-testid="cart-item-unavailable-tag"
                >
                  已下架 · 不可购买
                </el-tag>
              </div>
            </div>
          </div>

          <div class="item-qty">
            <span class="mobile-label">数量</span>
            <el-input-number
              :model-value="item.quantity"
              :min="1"
              :max="99"
              size="small"
              :disabled="!item.available || busyItemId === item.id"
              data-testid="cart-item-quantity"
              @update:model-value="handleQuantityChange(item, $event)"
            />
          </div>

          <div class="item-subtotal">
            <span class="mobile-label">小计</span>
            <span class="money" data-testid="cart-item-subtotal">
              {{ formatMoney(item.subtotal_cents) }}
            </span>
          </div>

          <div class="item-action">
            <el-button
              text
              type="danger"
              size="small"
              :disabled="busyItemId === item.id"
              :loading="busyItemId === item.id"
              data-testid="cart-item-delete"
              @click="handleRemove(item)"
            >
              <Trash2 v-if="busyItemId !== item.id" :size="15" class="btn-icon" aria-hidden="true" />
              移除
            </el-button>
          </div>
        </div>
      </section>

      <aside class="cart-aside">
        <CartSummary
          :total-quantity="cartStore.totalQuantity"
          :total-amount-cents="cartStore.totalAmountCents"
        >
          <el-button
            type="primary"
            size="large"
            :disabled="cartStore.totalQuantity <= 0 || cartStore.hasUnavailableItems"
            data-testid="cart-checkout-button"
            @click="goCheckout"
          >
            去结算
            <ArrowRight :size="16" class="btn-icon-right" aria-hidden="true" />
          </el-button>
          <p v-if="cartStore.hasUnavailableItems" class="checkout-blocked-hint">
            请先移除已下架商品后再进行结算（后端仅支持整单结算全部商品）。
          </p>
          <RouterLink :to="{ name: 'products' }" class="continue-link">
            继续选购商品
          </RouterLink>
        </CartSummary>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 5px;
}

.btn-icon-right {
  margin-left: 5px;
}

.btn-icon-right:first-child {
  margin-left: 0;
}

.cart-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 330px;
  gap: 20px;
  align-items: start;
}

.cart-list {
  overflow: hidden;
}

.unavailable-alert {
  margin: 16px 16px 0;
  width: auto;
}

.cart-list-header {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 140px 120px 84px;
  gap: 12px;
  padding: 14px 18px;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-text-secondary);
  border-bottom: 1px solid var(--color-border);
  background: #fbfcfe;
}

.cart-list-header span:nth-child(3) {
  text-align: right;
}

.cart-list-header span:nth-child(4) {
  text-align: center;
}

.cart-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 140px 120px 84px;
  gap: 12px;
  align-items: center;
  padding: 16px 18px;
  border-bottom: 1px solid var(--color-border);
}

.cart-row:last-child {
  border-bottom: none;
}

.cart-row.unavailable {
  background: #fffbfb;
}

.item-main {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.item-thumb {
  width: 64px;
  flex-shrink: 0;
}

.item-info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
  line-height: 1.4;
  word-break: break-word;
}

.item-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.item-qty {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.item-subtotal {
  display: flex;
  flex-direction: column;
  gap: 4px;
  text-align: right;
  font-size: 15px;
}

.item-action {
  display: flex;
  justify-content: center;
}

.mobile-label {
  display: none;
  font-size: 11px;
  color: var(--color-text-muted);
}

.cart-aside {
  position: sticky;
  top: 84px;
}

.continue-link {
  display: block;
  text-align: center;
  font-size: 13px;
  color: var(--color-text-secondary);
  padding: 2px 0;
}

.continue-link:hover {
  color: var(--color-primary);
}

.checkout-blocked-hint {
  font-size: 12px;
  color: var(--color-warning);
  line-height: 1.6;
  text-align: center;
}

@media (max-width: 900px) {
  .cart-layout {
    grid-template-columns: 1fr;
  }

  .cart-aside {
    position: static;
  }
}

@media (max-width: 720px) {
  .cart-list-header {
    display: none;
  }

  .cart-row {
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    padding: 14px;
  }

  .item-main {
    grid-column: 1 / -1;
  }

  .item-subtotal {
    text-align: left;
  }

  .item-action {
    justify-content: flex-end;
    align-items: end;
  }

  .mobile-label {
    display: block;
  }
}
</style>
