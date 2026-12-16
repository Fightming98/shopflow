<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { RotateCcw, Search } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import OrderStatusTag from '@/components/common/OrderStatusTag.vue'
import { getAdminOrders } from '@/api/orders'
import { getApiErrorMessage } from '@/utils/error'
import { formatDateTime, formatMoney } from '@/utils/format'
import { ORDER_STATUSES, ORDER_STATUS_LABELS } from '@/utils/orderStatus'
import type { AdminOrderListParams, AdminOrderListItem, OrderStatus } from '@/types/order'

const router = useRouter()

const orders = ref<AdminOrderListItem[]>([])
const total = ref(0)
const loading = ref(true)
const errorMessage = ref('')

// 查询表单（草稿）与已生效筛选条件分离，只有点击查询后才触发请求
const searchForm = reactive<{ status: OrderStatus | ''; userId: string }>({
  status: '',
  userId: '',
})

const applied = reactive<{
  status: OrderStatus | null
  userId: number | null
  page: number
  pageSize: number
}>({
  status: null,
  userId: null,
  page: 1,
  pageSize: 20,
})

let requestSeq = 0

async function loadOrders(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  errorMessage.value = ''
  try {
    const params: AdminOrderListParams = {
      page: applied.page,
      page_size: applied.pageSize,
    }
    if (applied.status) params.status = applied.status
    if (applied.userId !== null) params.user_id = applied.userId
    // 必须使用管理员全局订单接口 GET /admin/orders；GET /orders 只返回当前 token 用户自己的订单
    const data = await getAdminOrders(params)
    if (seq !== requestSeq) return
    orders.value = data.items
    total.value = data.total
  } catch (error) {
    if (seq !== requestSeq) return
    orders.value = []
    total.value = 0
    errorMessage.value = getApiErrorMessage(error, '全局订单列表加载失败')
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

onMounted(() => {
  void loadOrders()
})

function applyFilters(): void {
  const rawUserId = searchForm.userId.trim()
  let parsedUserId: number | null = null
  if (rawUserId !== '') {
    if (!/^[1-9]\d*$/.test(rawUserId)) {
      ElMessage.warning('用户 ID 必须为正整数')
      return
    }
    const parsed = Number(rawUserId)
    if (!Number.isSafeInteger(parsed)) {
      ElMessage.warning('用户 ID 数值过大')
      return
    }
    parsedUserId = parsed
  }

  applied.status = searchForm.status || null
  applied.userId = parsedUserId
  applied.page = 1
  void loadOrders()
}

function resetFilters(): void {
  searchForm.status = ''
  searchForm.userId = ''
  applied.status = null
  applied.userId = null
  applied.page = 1
  void loadOrders()
}

function handlePageChange(page: number): void {
  applied.page = page
  void loadOrders()
}

function handleSizeChange(size: number): void {
  applied.pageSize = size
  applied.page = 1
  void loadOrders()
}

function goDetail(order: AdminOrderListItem): void {
  void router.push({ name: 'admin-order-detail', params: { id: order.id } })
}
</script>

<template>
  <div class="order-manage-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">订单管理</h1>
        <p class="page-subtitle">
          全局订单列表来自管理员接口 GET /admin/orders，可按状态与用户 ID 筛选
        </p>
      </div>
    </div>

    <div class="filter-bar content-card">
      <div class="filter-item">
        <label for="admin-order-status">订单状态</label>
        <el-select
          id="admin-order-status"
          v-model="searchForm.status"
          style="width: 100%"
          data-testid="admin-order-status-filter"
        >
          <el-option label="全部状态" value="" />
          <el-option
            v-for="status in ORDER_STATUSES"
            :key="status"
            :label="ORDER_STATUS_LABELS[status]"
            :value="status"
          />
        </el-select>
      </div>
      <div class="filter-item">
        <label for="admin-order-user-id">用户 ID</label>
        <el-input
          id="admin-order-user-id"
          v-model="searchForm.userId"
          placeholder="输入正整数用户 ID"
          inputmode="numeric"
          clearable
          data-testid="admin-order-user-id"
          @keyup.enter="applyFilters"
        />
      </div>
      <div class="filter-actions">
        <el-button type="primary" data-testid="admin-order-search" @click="applyFilters">
          <Search :size="15" class="btn-icon" aria-hidden="true" />
          查询
        </el-button>
        <el-button plain data-testid="admin-order-reset" @click="resetFilters">
          <RotateCcw :size="15" class="btn-icon" aria-hidden="true" />
          重置
        </el-button>
      </div>
    </div>

    <div class="content-card table-card">
      <LoadingState v-if="loading" text="正在加载全局订单…" />
      <ErrorState
        v-else-if="errorMessage"
        title="订单列表加载失败"
        :message="errorMessage"
        @retry="loadOrders"
      />
      <EmptyState
        v-else-if="orders.length === 0"
        title="暂无符合条件的订单"
        description="可以调整订单状态或用户 ID 筛选条件后重试。"
        data-testid="admin-order-empty"
      >
        <el-button plain @click="resetFilters">重置筛选</el-button>
      </EmptyState>
      <template v-else>
        <el-table :data="orders" stripe style="width: 100%" data-testid="admin-order-table">
          <el-table-column label="订单编号" min-width="200">
            <template #default="{ row }">
              <span class="order-no">{{ row.order_no }}</span>
            </template>
          </el-table-column>
          <el-table-column label="用户 ID" width="90" align="center">
            <template #default="{ row }">
              <span class="user-id">#{{ row.user_id }}</span>
            </template>
          </el-table-column>
          <el-table-column label="订单状态" width="110" align="center">
            <template #default="{ row }">
              <OrderStatusTag :status="row.status" />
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
          <el-table-column label="创建时间" min-width="170">
            <template #default="{ row }">
              <span class="time-text">{{ formatDateTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120" align="center" fixed="right">
            <template #default="{ row }">
              <el-button
                text
                type="primary"
                size="small"
                :data-testid="`admin-order-detail-link-${row.id}`"
                @click="goDetail(row)"
              >
                查看详情
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="pagination-bar">
          <el-pagination
            :current-page="applied.page"
            :page-size="applied.pageSize"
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

.order-no {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-text);
}

.user-id {
  font-weight: 600;
  color: var(--color-text);
}

.time-text {
  font-size: 12.5px;
  color: var(--color-text-secondary);
}
</style>
