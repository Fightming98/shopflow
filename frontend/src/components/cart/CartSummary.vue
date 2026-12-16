<script setup lang="ts">
import { formatMoney } from '@/utils/format'

defineProps<{
  totalQuantity: number
  totalAmountCents: number
  /** 合计标题，结算页可覆盖 */
  title?: string
}>()
</script>

<template>
  <div class="summary-card content-card">
    <h2 class="summary-title">{{ title || '购物车汇总' }}</h2>
    <div class="summary-row">
      <span class="summary-label">可购商品数量</span>
      <span class="summary-value" data-testid="summary-quantity">{{ totalQuantity }} 件</span>
    </div>
    <div class="summary-row total">
      <span class="summary-label">合计参考金额</span>
      <span class="summary-amount money" data-testid="summary-amount">
        {{ formatMoney(totalAmountCents) }}
      </span>
    </div>
    <p class="summary-note">
      合计仅统计当前可购买商品，且为购物车参考金额；最终订单金额以提交订单时后端按商品价格快照计算的结果为准。
    </p>
    <div class="summary-actions">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.summary-card {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.summary-title {
  font-size: 17px;
  font-weight: 700;
}

.summary-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
}

.summary-label {
  color: var(--color-text-secondary);
}

.summary-value {
  font-weight: 600;
}

.summary-row.total {
  padding-top: 12px;
  border-top: 1px dashed var(--color-border);
}

.summary-amount {
  font-size: 24px;
  color: var(--color-primary-dark);
}

.summary-note {
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.6;
}

.summary-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 4px;
}

.summary-actions :deep(.el-button) {
  width: 100%;
}
</style>
