<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft, ShoppingCart } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import CartSummary from '@/components/cart/CartSummary.vue'
import { createOrder } from '@/api/orders'
import { useCartStore } from '@/stores/cart'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatMoney } from '@/utils/format'
import { isValidShippingAddress } from '@/utils/validators'

const router = useRouter()
const cartStore = useCartStore()

interface CheckoutForm {
  shipping_address: string
}

const formRef = ref<FormInstance>()
const form = reactive<CheckoutForm>({ shipping_address: '' })
const loading = ref(true)
const loadError = ref('')
const submitting = ref(false)

const rules: FormRules<CheckoutForm> = {
  shipping_address: [
    {
      validator: (_rule, value, callback) => {
        if (!isValidShippingAddress(String(value))) {
          callback(new Error('请填写收货地址（1–255 个字符，不能全为空格）'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const isEmpty = computed(() => cartStore.items.length === 0)
const canSubmit = computed(
  () => !isEmpty.value && !cartStore.hasUnavailableItems && !submitting.value,
)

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

/** 库存不足错误附带商品与可用库存明细，便于用户调整购物车 */
function handleCheckoutError(error: unknown): void {
  if (error instanceof ApiError && error.code === 'STOCK_INSUFFICIENT') {
    const lines = error.details.map((detail) => {
      const matched = cartStore.items.find((item) => item.product_id === detail.product_id)
      const name = matched?.product_name ?? `商品 #${detail.product_id ?? '未知'}`
      return `${name}（需要 ${detail.requested ?? '-'} 件，仅剩 ${detail.available ?? 0} 件）`
    })
    ElMessage.error({
      message: lines.length > 0 ? `库存不足：${lines.join('；')}` : '商品库存不足，请调整数量后重试',
      grouping: true,
      duration: 5000,
    })
    return
  }

  showApiError(error, '订单创建失败')

  // 购物车为空或商品下架时重新拉取购物车，让页面展示最新状态
  if (
    error instanceof ApiError &&
    (error.code === 'CART_EMPTY' || error.code === 'PRODUCT_UNAVAILABLE')
  ) {
    void cartStore.fetchCart().catch(() => cartStore.reset())
  }
}

async function handleSubmit(): Promise<void> {
  if (!formRef.value || submitting.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  if (isEmpty.value) {
    ElMessage.warning('购物车为空，无法创建订单')
    return
  }
  if (cartStore.hasUnavailableItems) {
    ElMessage.warning('购物车中存在已下架商品，请先返回购物车移除')
    return
  }

  const address = form.shipping_address.trim()
  try {
    // 提交前二次确认，明确告知整单结算商品数量与参考金额
    await ElMessageBox.confirm(
      `将整单结算 ${cartStore.totalQuantity} 件商品，参考金额 ${formatMoney(
        cartStore.totalAmountCents,
      )}，收货地址：${address}。最终订单金额以商品价格快照为准，确认提交吗？`,
      '确认提交订单',
      {
        confirmButtonText: '确认提交',
        cancelButtonText: '再检查一下',
        type: 'info',
      },
    )
  } catch {
    return
  }

  submitting.value = true
  try {
    // 后端只接收收货地址，按当前购物车全部商品创建订单并原子扣减库存
    const order = await createOrder({ shipping_address: address })
    ElMessage.success(`订单创建成功，订单号：${order.order_no}`)
    // 订单创建成功后后端已清空购物车，刷新本地购物车状态（含导航栏角标）
    void cartStore.fetchCart().catch(() => cartStore.reset())
    await router.replace({
      name: 'order-detail',
      params: { id: order.id },
      query: { created: '1' },
    })
  } catch (error) {
    handleCheckoutError(error)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">确认订单</h1>
        <p class="page-subtitle">整单结算：将提交购物车中的全部商品，暂不支持勾选部分商品结算</p>
      </div>
    </div>

    <div v-if="loading" class="content-card">
      <LoadingState text="正在加载结算信息…" />
    </div>

    <div v-else-if="loadError && isEmpty" class="content-card">
      <ErrorState title="结算信息加载失败" :message="loadError" @retry="loadCart" />
    </div>

    <div v-else-if="isEmpty" class="content-card">
      <EmptyState
        title="购物车为空，无法结算"
        description="请先前往商品列表挑选商品并加入购物车。"
        data-testid="checkout-empty-state"
      >
        <RouterLink :to="{ name: 'products' }">
          <el-button type="primary">
            <ShoppingCart :size="16" class="btn-icon" aria-hidden="true" />
            去选购商品
          </el-button>
        </RouterLink>
        <RouterLink :to="{ name: 'cart' }">
          <el-button plain>返回购物车</el-button>
        </RouterLink>
      </EmptyState>
    </div>

    <div v-else class="checkout-layout">
      <div class="checkout-main">
        <section class="content-card form-card">
          <h2 class="card-title">收货信息</h2>
          <el-form
            ref="formRef"
            :model="form"
            :rules="rules"
            label-position="top"
            @submit.prevent="handleSubmit"
          >
            <el-form-item label="收货地址" prop="shipping_address">
              <el-input
                v-model="form.shipping_address"
                type="textarea"
                :rows="3"
                maxlength="255"
                show-word-limit
                placeholder="请输入详细收货地址，例如：上海市浦东新区世纪大道 1 号"
                data-testid="checkout-address-input"
              />
            </el-form-item>
            <p class="field-hint">收货地址需为 1–255 个字符，提交订单前会再次确认。</p>
          </el-form>
        </section>

        <section class="content-card items-card">
          <h2 class="card-title">商品清单</h2>

          <el-alert
            v-if="cartStore.hasUnavailableItems"
            class="unavailable-alert"
            type="warning"
            :closable="false"
            show-icon
            title="购物车中存在已下架商品"
            description="后端按整单全部商品创建订单，请返回购物车移除已下架商品后再结算。"
            data-testid="checkout-unavailable-alert"
          />

          <div class="checkout-items">
            <div
              v-for="item in cartStore.items"
              :key="item.id"
              class="checkout-item"
              :class="{ unavailable: !item.available }"
              data-testid="checkout-item-row"
            >
              <div class="checkout-item-info">
                <span class="checkout-item-name">{{ item.product_name }}</span>
                <el-tag
                  v-if="!item.available"
                  type="danger"
                  size="small"
                  effect="light"
                >
                  已下架 · 不可购买
                </el-tag>
                <span class="checkout-item-unit muted">
                  {{ formatMoney(item.unit_price_cents) }} × {{ item.quantity }}
                </span>
              </div>
              <span class="money">{{ formatMoney(item.subtotal_cents) }}</span>
            </div>
          </div>
        </section>
      </div>

      <aside class="checkout-aside">
        <CartSummary
          title="订单金额参考"
          :total-quantity="cartStore.totalQuantity"
          :total-amount-cents="cartStore.totalAmountCents"
        >
          <el-button
            type="primary"
            size="large"
            :loading="submitting"
            :disabled="!canSubmit"
            data-testid="checkout-submit-button"
            @click="handleSubmit"
          >
            {{ submitting ? '正在提交…' : '提交订单' }}
          </el-button>
          <el-button plain :disabled="submitting" @click="router.push({ name: 'cart' })">
            <ArrowLeft :size="15" class="btn-icon" aria-hidden="true" />
            返回购物车
          </el-button>
          <p class="payment-note">
            本系统不提供在线支付功能，订单创建后状态为「待处理」，由管理员在后台确认付款与发货。
          </p>
        </CartSummary>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 5px;
}

.checkout-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 330px;
  gap: 20px;
  align-items: start;
}

.checkout-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.form-card,
.items-card {
  padding: 20px;
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 14px;
}

.field-hint {
  margin-top: -6px;
  font-size: 12px;
  color: var(--color-text-muted);
}

.unavailable-alert {
  margin-bottom: 14px;
}

.checkout-items {
  display: flex;
  flex-direction: column;
}

.checkout-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 0;
  border-bottom: 1px solid var(--color-border);
}

.checkout-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.checkout-item:first-child {
  padding-top: 0;
}

.checkout-item.unavailable {
  opacity: 0.75;
}

.checkout-item-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.checkout-item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}

.checkout-item-unit {
  font-size: 12.5px;
}

.checkout-aside {
  position: sticky;
  top: 84px;
}

.payment-note {
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.65;
}

@media (max-width: 900px) {
  .checkout-layout {
    grid-template-columns: 1fr;
  }

  .checkout-aside {
    position: static;
  }
}

@media (max-width: 520px) {
  .form-card,
  .items-card {
    padding: 16px;
  }
}
</style>
