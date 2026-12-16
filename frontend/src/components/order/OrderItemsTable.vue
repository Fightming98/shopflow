<script setup lang="ts">
import { formatMoney } from '@/utils/format'
import type { OrderItem } from '@/types/order'

defineProps<{
  items: OrderItem[]
}>()
</script>

<template>
  <div class="items-table-wrap">
    <el-table :data="items" stripe style="width: 100%" data-testid="order-items-table">
      <el-table-column prop="product_name" label="商品名称（下单快照）" min-width="220">
        <template #default="{ row }">
          <span class="item-name">{{ row.product_name }}</span>
          <span class="item-pid">商品 ID：{{ row.product_id }}</span>
        </template>
      </el-table-column>
      <el-table-column label="下单单价" min-width="120" align="right">
        <template #default="{ row }">
          <span class="money">{{ formatMoney(row.unit_price_cents) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="quantity" label="数量" width="90" align="center" />
      <el-table-column label="小计" min-width="120" align="right">
        <template #default="{ row }">
          <span class="money" data-testid="order-item-subtotal">
            {{ formatMoney(row.subtotal_cents) }}
          </span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.items-table-wrap {
  width: 100%;
  overflow-x: auto;
}

.item-name {
  font-weight: 600;
  color: var(--color-text);
  display: block;
}

.item-pid {
  font-size: 12px;
  color: var(--color-text-muted);
}
</style>
