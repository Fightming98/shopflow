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
import { getAdminOrder, updateAdminOrderStatus } from '@/api/orders'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import {
  getAllowedNextStatuses,
  getOrderStatusLabel,
  ORDER_STATUS_ACTION_LABELS,
} from '@/utils/orderStatus'
import type { AdminOrder, OrderStatus } from '@/types/order'

const route = useRoute()
const router = useRouter()

const order = ref<AdminOrder | null>(null)
const loading = ref(true)
const notFound = ref(false)
const errorMessage = ref('')
const updatingStatus = ref<OrderStatus | null>(null)

let requestSeq = 0

const orderId = computed(() => {
  const raw = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id
  return Number(raw)
})

const allowedNextStatuses = computed<OrderStatus[]>(() =>
  order.value ? getAllowedNextStatuses(order.value.status) : [],
)

const totalItemQuantity = computed(() =>
  order.value ? order.value.items.reduce((sum, item) => sum + item.quantity, 0) : 0,
)

const TRANSITION_CONFIRM_TEXT: Partial<Record<OrderStatus, string>> = {
  PAID: '确认该订单已收到付款？订单状态将推进为「已付款」。',
  SHIPPED: '确认该订单商品已发货？订单状态将推进为「已发货」。',
  COMPLETED: '确认该订单已完成？推进为「已完成」后不允许继续变更状态。',
  CANCELLED: '取消订单会恢复订单内全部商品库存，且取消后不可撤销。确定取消该订单吗？',
}

async function loadOrder(silent = false): Promise<void> {
  const seq = ++requestSeq
  if (!silent) {
    loading.value = true
    notFound.value = false
  }
  errorMessage.value = ''

  if (!Number.isInteger(orderId.value) || orderId.value <= 0) {
    loading.value = false
    notFound.value = true
    return
  }

  try {
    // 管理员详情必须调用 GET /admin/orders/{id}（返回含 user_id 的订单）
    const data = await getAdminOrder(orderId.value)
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
    void loadOrder()
  },
  { immediate: true },
)

function actionType(status: OrderStatus): 'primary' | 'success' | 'danger' {
  if (status === 'COMPLETED') return 'success'
  if (status === 'CANCELLED') return 'danger'
  return 'primary'
}

async function handleTransition(next: OrderStatus): Promise<void> {
  if (!order.value || updatingStatus.value !== null) return
  const label = ORDER_STATUS_ACTION_LABELS[next] ?? getOrderStatusLabel(next)
  try {
    await ElMessageBox.confirm(
      TRANSITION_CONFIRM_TEXT[next] ?? `确认将订单状态变更为「${getOrderStatusLabel(next)}」吗？`,
      '订单状态变更确认',
      {
        type: next === 'CANCELLED' ? 'warning' : 'info',
        confirmButtonText: label,
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  updatingStatus.value = next
  try {
    // 状态流转是否合法完全由后端状态机校验，前端只提交目标状态并展示返回结果
    const updated = await updateAdminOrderStatus(order.value.id, { status: next })
    order.value = updated
    ElMessage.success(`订单状态已更新为「${getOrderStatusLabel(next)}」`)
  } catch (error) {
    showApiError(error, '订单状态更新失败')
    // 并发操作或状态已变化时重新获取订单，展示后端当前真实状态
    if (error instanceof ApiError && error.code === 'INVALID_ORDER_STATUS') {
      await loadOrder(true)
    } else if (error instanceof ApiError && error.code === 'ORDER_NOT_FOUND') {
      order.value = null
      notFound.value = true
    }
  } finally {
    updatingStatus.value = null
  }
}

function goOrders(): void {
  void router.push({ name: 'admin-orders' })
}
</script>

<template>
  <div class="admin-order-detail-page">
    <RouterLink :to="{ name: 'admin-orders' }" class="back-link">
      <ArrowLeft :size="16" aria-hidden="true" />
      返回订单管理
    </RouterLink>

    <div v-if="loading" class="content-card">
      <LoadingState text="正在加载订单详情…" />
    </div>

    <div v-else-if="notFound" class="content-card">
      <EmptyState
        title="订单不存在"
        description="未找到对应订单，可能已被删除或订单号有误。"
        data-testid="admin-order-not-found"
      >
        <el-button type="primary" @click="goOrders">返回订单管理</el-button>
      </EmptyState>
    </div>

    <div v-else-if="errorMessage" class="content-card">
      <ErrorState
        title="订单详情加载失败"
        :message="errorMessage"
        @retry="() => loadOrder()"
      />
    </div>

    <template v-else-if="order">
      <div class="page-header">
        <div>
          <h1 class="page-title">订单详情</h1>
          <p class="page-subtitle">
            订单号：<span class="order-no" data-testid="admin-order-detail-no">{{ order.order_no }}</span>
          </p>
        </div>
        <OrderStatusTag :status="order.status" />
      </div>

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
                <dt>下单用户 ID</dt>
                <dd data-testid="admin-order-detail-user">#{{ order.user_id }}</dd>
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
                <dd>{{ formatDateTime(order.cancelled_at) }}</dd>
              </div>
              <div class="full-row">
                <dt>收货地址</dt>
                <dd data-testid="admin-order-detail-address">{{ order.shipping_address }}</dd>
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
                <span class="total-value money" data-testid="admin-order-detail-total">
                  {{ formatMoney(order.total_amount_cents) }}
                </span>
              </div>
            </div>
            <p class="snapshot-note">
              明细中的商品名称与单价为下单时的快照；取消订单时后端会自动恢复商品库存。
            </p>
          </section>
        </div>

        <aside class="detail-aside">
          <div class="content-card action-card">
            <h2 class="card-title">订单状态操作</h2>

            <template v-if="allowedNextStatuses.length > 0">
              <p class="action-desc">
                仅展示当前状态允许的流转操作。提交后由后端状态机校验并持久化，前端不会模拟状态变化。
              </p>
              <div class="action-buttons">
                <el-button
                  v-for="next in allowedNextStatuses"
                  :key="next"
                  :type="actionType(next)"
                  :plain="next === 'CANCELLED'"
                  size="large"
                  :loading="updatingStatus === next"
                  :disabled="updatingStatus !== null && updatingStatus !== next"
                  :data-testid="`order-action-${next}`"
                  @click="handleTransition(next)"
                >
                  {{ ORDER_STATUS_ACTION_LABELS[next] ?? getOrderStatusLabel(next) }}
                </el-button>
              </div>
              <p v-if="allowedNextStatuses.includes('CANCELLED')" class="cancel-hint">
                取消订单将恢复订单全部商品库存，且不可撤销。
              </p>
            </template>

            <el-alert
              v-else
              type="info"
              :closable="false"
              show-icon
              :title="`订单状态为「${getOrderStatusLabel(order.status)}」`"
              description="当前状态已结束，不允许继续变更。"
              data-testid="order-no-actions"
            />

            <el-button plain @click="goOrders">
              <RefreshCw :size="14" class="btn-icon" aria-hidden="true" />
              返回订单列表
            </el-button>
          </div>

          <div class="content-card rules-card">
            <h3 class="rules-title">状态流转规则</h3>
            <ul class="rules-list">
              <li><span>待处理</span> → 已付款 / 已取消</li>
              <li><span>已付款</span> → 已发货 / 已取消</li>
              <li><span>已发货</span> → 已完成</li>
              <li><span>已完成 / 已取消</span> → 不可继续变更</li>
            </ul>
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

.detail-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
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
.action-card,
.rules-card {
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

.detail-aside {
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: sticky;
  top: 84px;
}

.action-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.action-card .card-title {
  margin-bottom: 0;
}

.action-desc {
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.action-buttons {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.action-buttons :deep(.el-button) {
  margin-left: 0;
  width: 100%;
}

.cancel-hint {
  font-size: 12px;
  color: var(--color-warning);
  line-height: 1.6;
}

.btn-icon {
  margin-right: 5px;
}

.rules-title {
  font-size: 13.5px;
  font-weight: 700;
  margin-bottom: 8px;
}

.rules-list {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.rules-list span {
  font-weight: 600;
  color: var(--color-text);
}

@media (max-width: 900px) {
  .detail-layout {
    grid-template-columns: 1fr;
  }

  .detail-aside {
    position: static;
  }
}

@media (max-width: 560px) {
  .info-grid {
    grid-template-columns: 1fr;
  }

  .info-card,
  .items-card,
  .action-card,
  .rules-card {
    padding: 16px;
  }
}
</style>
