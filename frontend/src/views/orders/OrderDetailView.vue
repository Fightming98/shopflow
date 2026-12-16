<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, RefreshCw } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import OrderStatusTag from '@/components/common/OrderStatusTag.vue'
import OrderItemsTable from '@/components/order/OrderItemsTable.vue'
import { cancelOrder, getMyOrder } from '@/api/orders'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import { canUserCancelOrder } from '@/utils/orderStatus'
import type { Order } from '@/types/order'

const route = useRoute()
const router = useRouter()

const order = ref<Order | null>(null)
const loading = ref(true)
const notFound = ref(false)
const errorMessage = ref('')
const cancelling = ref(false)
const showCreatedBanner = ref(route.query.created === '1')

let requestSeq = 0

const orderId = computed(() => {
  const raw = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id
  return Number(raw)
})

const totalItemQuantity = computed(() =>
  order.value ? order.value.items.reduce((sum, item) => sum + item.quantity, 0) : 0,
)

const cancellable = computed(() => Boolean(order.value && canUserCancelOrder(order.value.status)))

/**
 * 加载订单详情。
 * silent=true 用于取消订单后刷新，不在页面上闪现整页 Loading 骨架。
 */
async function loadOrder(silent = false): Promise<void> {
  const seq = ++requestSeq
  if (!silent) {
    loading.value = true
  }
  errorMessage.value = ''
  if (!silent) notFound.value = false

  if (!Number.isInteger(orderId.value) || orderId.value <= 0) {
    loading.value = false
    notFound.value = true
    return
  }

  try {
    const data = await getMyOrder(orderId.value)
    if (seq !== requestSeq) return
    order.value = data
    notFound.value = false
  } catch (error) {
    if (seq !== requestSeq) return
    if (error instanceof ApiError && error.code === 'ORDER_NOT_FOUND') {
      order.value = null
      notFound.value = true
    } else {
      errorMessage.value = getApiErrorMessage(error, '订单详情加载失败')
    }
  } finally {
    if (seq === requestSeq && !silent) loading.value = false
  }
}

watch(
  () => route.params.id,
  () => {
    showCreatedBanner.value = route.query.created === '1'
    void loadOrder()
  },
  { immediate: true },
)

async function handleCancel(): Promise<void> {
  if (!order.value || cancelling.value) return
  try {
    await ElMessageBox.confirm(
      '取消后订单状态将变为「已取消」且无法恢复，订单内商品库存会自动恢复。确定取消该订单吗？',
      '取消订单',
      {
        type: 'warning',
        confirmButtonText: '确认取消订单',
        cancelButtonText: '再想想',
      },
    )
  } catch {
    return
  }

  cancelling.value = true
  try {
    await cancelOrder(order.value.id)
    ElMessage.success('订单已取消')
    // 取消成功后重新获取订单详情，以后端最新状态与取消时间为准
    await loadOrder(true)
  } catch (error) {
    showApiError(error, '取消订单失败')
    // 重复取消或状态已变化时刷新详情，展示后端当前真实状态
    if (error instanceof ApiError && error.code === 'INVALID_ORDER_STATUS') {
      await loadOrder(true)
    } else if (error instanceof ApiError && error.code === 'ORDER_NOT_FOUND') {
      order.value = null
      notFound.value = true
    }
  } finally {
    cancelling.value = false
  }
}

function goOrders(): void {
  void router.push({ name: 'orders' })
}
</script>

<template>
  <div class="page-container">
    <RouterLink :to="{ name: 'orders' }" class="back-link">
      <ArrowLeft :size="16" aria-hidden="true" />
      返回我的订单
    </RouterLink>

    <div v-if="loading" class="content-card">
      <LoadingState text="正在加载订单详情…" />
    </div>

    <div v-else-if="notFound" class="content-card">
      <EmptyState
        title="订单不存在"
        description="该订单可能不存在，或当前账号无权查看。"
        data-testid="order-not-found"
      >
        <el-button type="primary" @click="goOrders">返回我的订单</el-button>
      </EmptyState>
    </div>

    <div v-else-if="errorMessage" class="content-card">
      <ErrorState title="订单详情加载失败" :message="errorMessage" @retry="() => loadOrder()" />
    </div>

    <template v-else-if="order">
      <div class="page-header">
        <div>
          <h1 class="page-title">订单详情</h1>
          <p class="page-subtitle">
            订单号：<span class="order-no" data-testid="order-detail-no">{{ order.order_no }}</span>
          </p>
        </div>
        <OrderStatusTag :status="order.status" />
      </div>

      <el-alert
        v-if="showCreatedBanner"
        class="created-banner"
        type="success"
        show-icon
        title="订单创建成功"
        :description="`订单已创建，当前状态为「待处理」，可在管理员确认付款前取消订单。`"
        data-testid="order-created-banner"
        @close="showCreatedBanner = false"
      />

      <div class="detail-layout">
        <div class="detail-main">
          <section class="content-card info-card">
            <h2 class="card-title">订单信息</h2>
            <dl class="info-grid">
              <div>
                <dt>订单编号</dt>
                <dd class="order-no">{{ order.order_no }}</dd>
              </div>
              <div>
                <dt>订单状态</dt>
                <dd><OrderStatusTag :status="order.status" /></dd>
              </div>
              <div>
                <dt>创建时间</dt>
                <dd>{{ formatDateTime(order.created_at) }}</dd>
              </div>
              <div>
                <dt>更新时间</dt>
                <dd>{{ formatDateTime(order.updated_at) }}</dd>
              </div>
              <div v-if="order.cancelled_at">
                <dt>取消时间</dt>
                <dd data-testid="order-cancelled-at">{{ formatDateTime(order.cancelled_at) }}</dd>
              </div>
              <div class="full-row">
                <dt>收货地址</dt>
                <dd data-testid="order-detail-address">{{ order.shipping_address }}</dd>
              </div>
            </dl>
          </section>

          <section class="content-card items-card">
            <h2 class="card-title">商品明细</h2>
            <OrderItemsTable :items="order.items" />
            <div class="items-footer">
              <span class="muted">
                共 {{ order.items.length }} 种商品，合计 {{ totalItemQuantity }} 件
              </span>
              <div class="total-box">
                <span class="total-label">订单总金额</span>
                <span class="total-value money" data-testid="order-detail-total">
                  {{ formatMoney(order.total_amount_cents) }}
                </span>
              </div>
            </div>
            <p class="snapshot-note">
              以上商品名称与单价为下单时的订单快照，不随商品后续改名、调价或下架而变化。
            </p>
          </section>
        </div>

        <aside class="detail-aside">
          <div class="content-card action-card">
            <h2 class="card-title">订单操作</h2>
            <template v-if="cancellable">
              <p class="action-desc">
                订单当前为「待处理」状态，尚未付款，可以取消订单。取消后订单内商品库存会自动恢复。
              </p>
              <el-button
                type="danger"
                plain
                size="large"
                :loading="cancelling"
                data-testid="cancel-order-button"
                @click="handleCancel"
              >
                {{ cancelling ? '正在取消…' : '取消订单' }}
              </el-button>
            </template>
            <template v-else>
              <p class="action-desc">
                当前订单状态为「{{ order.status === 'CANCELLED' ? '已取消' : order.status === 'PAID' ? '已付款' : order.status === 'SHIPPED' ? '已发货' : '已完成' }}」，仅待处理订单支持用户取消。
              </p>
            </template>
            <el-button plain @click="goOrders">
              <RefreshCw :size="14" class="btn-icon" aria-hidden="true" />
              查看全部订单
            </el-button>
          </div>
        </aside>
      </div>
    </template>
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

.order-no {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-weight: 600;
  font-size: 13px;
}

.created-banner {
  margin-bottom: 16px;
}

.detail-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: 20px;
  align-items: start;
}

.detail-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.info-card,
.items-card,
.action-card {
  padding: 20px;
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 14px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 24px;
  margin: 0;
}

.info-grid div {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.info-grid .full-row {
  grid-column: 1 / -1;
}

.info-grid dt {
  font-size: 12px;
  color: var(--color-text-muted);
}

.info-grid dd {
  margin: 0;
  font-size: 14px;
  color: var(--color-text);
  word-break: break-word;
}

.items-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-top: 16px;
  margin-top: 4px;
  border-top: 1px solid var(--color-border);
}

.total-box {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.total-label {
  font-size: 13px;
  color: var(--color-text-secondary);
}

.total-value {
  font-size: 24px;
  color: var(--color-primary-dark);
}

.snapshot-note {
  margin-top: 12px;
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.6;
}

.action-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  position: sticky;
  top: 84px;
}

.action-card .card-title {
  margin-bottom: 0;
}

.action-desc {
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.btn-icon {
  margin-right: 5px;
}

@media (max-width: 900px) {
  .detail-layout {
    grid-template-columns: 1fr;
  }

  .action-card {
    position: static;
  }
}

@media (max-width: 560px) {
  .info-grid {
    grid-template-columns: 1fr;
  }

  .info-card,
  .items-card,
  .action-card {
    padding: 16px;
  }
}
</style>
