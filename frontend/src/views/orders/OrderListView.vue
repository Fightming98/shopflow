<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ShoppingCart } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import OrderStatusTag from '@/components/common/OrderStatusTag.vue'
import { getMyOrders } from '@/api/orders'
import { getApiErrorMessage } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import { ORDER_STATUSES, ORDER_STATUS_LABELS, isOrderStatus } from '@/utils/orderStatus'
import { DEFAULT_PAGE_SIZE, normalizePage, normalizePageSize } from '@/utils/pagination'
import type { OrderListItem, OrderListParams, OrderStatus } from '@/types/order'

const route = useRoute()
const router = useRouter()

const orders = ref<OrderListItem[]>([])
const total = ref(0)
const loading = ref(true)
const listError = ref('')

let requestSeq = 0

// 筛选与分页状态来自 URL query，便于刷新与返回时保持当前视图
const statusFilter = computed<OrderStatus | null>(() => {
  const raw = Array.isArray(route.query.status) ? route.query.status[0] : route.query.status
  return isOrderStatus(raw) ? raw : null
})
const page = computed(() => normalizePage(route.query.page))
const pageSize = computed(() => normalizePageSize(route.query.page_size))

function buildQuery(
  status: OrderStatus | null,
  currentPage: number,
  currentPageSize: number,
): Record<string, string> {
  const query: Record<string, string> = {}
  if (status) query.status = status
  if (currentPage > 1) query.page = String(currentPage)
  if (currentPageSize !== DEFAULT_PAGE_SIZE) query.page_size = String(currentPageSize)
  return query
}

async function loadOrders(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  listError.value = ''
  try {
    const params: OrderListParams = {
      page: page.value,
      page_size: pageSize.value,
    }
    if (statusFilter.value) params.status = statusFilter.value
    // 使用普通用户接口 GET /orders，后端只返回当前登录用户自己的订单
    const data = await getMyOrders(params)
    if (seq !== requestSeq) return
    orders.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq !== requestSeq) return
    orders.value = []
    total.value = 0
    listError.value = getApiErrorMessage(error, '订单列表加载失败')
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  () => route.query,
  () => {
    void loadOrders()
  },
  { immediate: true },
)

function navigate(nextStatus: OrderStatus | null, nextPage: number, nextSize: number): void {
  const query = buildQuery(nextStatus, nextPage, nextSize)
  const resolved = router.resolve({ name: 'orders', query })
  if (resolved.fullPath === route.fullPath) {
    void loadOrders()
    return
  }
  void router.push({ name: 'orders', query })
}

function selectStatus(status: OrderStatus | null): void {
  navigate(status, 1, pageSize.value)
}

function handlePageChange(nextPage: number): void {
  navigate(statusFilter.value, nextPage, pageSize.value)
}

function handleSizeChange(nextSize: number): void {
  navigate(statusFilter.value, 1, nextSize)
}
</script>

<template>
  <div class="page-container">
    <div class="page-header">
      <div>
        <h1 class="page-title">我的订单</h1>
        <p class="page-subtitle">仅展示当前登录账号的订单记录，支持按状态筛选与查看详情</p>
      </div>
      <RouterLink :to="{ name: 'products' }">
        <el-button type="primary" plain>
          <ShoppingCart :size="15" class="btn-icon" aria-hidden="true" />
          继续购物
        </el-button>
      </RouterLink>
    </div>

    <div class="status-tabs" role="tablist" aria-label="订单状态筛选">
      <button
        type="button"
        class="status-tab"
        :class="{ active: statusFilter === null }"
        role="tab"
        :aria-selected="statusFilter === null"
        data-testid="order-status-tab-ALL"
        @click="selectStatus(null)"
      >
        全部订单
      </button>
      <button
        v-for="status in ORDER_STATUSES"
        :key="status"
        type="button"
        class="status-tab"
        :class="{ active: statusFilter === status }"
        role="tab"
        :aria-selected="statusFilter === status"
        :data-testid="`order-status-tab-${status}`"
        @click="selectStatus(status)"
      >
        {{ ORDER_STATUS_LABELS[status] }}
      </button>
    </div>

    <div class="content-card orders-card">
      <LoadingState v-if="loading" text="正在加载订单…" />
      <ErrorState
        v-else-if="listError"
        title="订单列表加载失败"
        :message="listError"
        @retry="loadOrders"
      />
      <EmptyState
        v-else-if="orders.length === 0"
        :title="statusFilter ? '该状态下暂无订单' : '还没有订单'"
        :description="
          statusFilter
            ? '可以切换其他状态筛选查看订单。'
            : '挑选喜欢的商品下单后，订单会显示在这里。'
        "
        data-testid="order-list-empty"
      >
        <RouterLink :to="{ name: 'products' }">
          <el-button type="primary">去逛逛</el-button>
        </RouterLink>
      </EmptyState>
      <template v-else>
        <el-table :data="orders" stripe style="width: 100%" data-testid="order-list-table">
          <el-table-column label="订单编号" min-width="200">
            <template #default="{ row }">
              <span class="order-no" data-testid="order-row-no">{{ row.order_no }}</span>
            </template>
          </el-table-column>
          <el-table-column label="订单时间" min-width="170">
            <template #default="{ row }">
              {{ formatDateTime(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="商品数量" width="100" align="center">
            <template #default="{ row }">{{ row.item_count }} 件</template>
          </el-table-column>
          <el-table-column label="订单总额" min-width="120" align="right">
            <template #default="{ row }">
              <span class="money">{{ formatMoney(row.total_amount_cents) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="订单状态" width="110" align="center">
            <template #default="{ row }">
              <OrderStatusTag :status="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="110" align="center" fixed="right">
            <template #default="{ row }">
              <RouterLink :to="{ name: 'order-detail', params: { id: row.id } }">
                <el-button
                  text
                  type="primary"
                  size="small"
                  :data-testid="`order-detail-link-${row.id}`"
                >
                  查看详情
                </el-button>
              </RouterLink>
            </template>
          </el-table-column>
        </el-table>
        <div class="pagination-bar">
          <el-pagination
            :current-page="page"
            :page-size="pageSize"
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

.status-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.status-tab {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text-secondary);
  padding: 7px 15px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease,
    border-color 0.15s ease;
}

.status-tab:hover {
  color: var(--color-text);
  border-color: var(--color-border-strong);
}

.status-tab.active {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
  font-weight: 600;
}

.orders-card {
  overflow: hidden;
  padding-top: 4px;
}

.order-no {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-size: 12.5px;
  color: var(--color-text);
  font-weight: 600;
}
</style>
