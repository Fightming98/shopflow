<script setup lang="ts">
import { computed } from 'vue'
import ProductVisual from '@/components/common/ProductVisual.vue'
import { formatMoney } from '@/utils/format'
import type { Product } from '@/types/product'

const props = defineProps<{
  product: Product
  categoryName?: string
}>()

const stockState = computed(() => {
  if (props.product.stock <= 0) return { label: '暂时缺货', className: 'out' }
  if (props.product.stock <= 5) return { label: `仅剩 ${props.product.stock} 件`, className: 'low' }
  return { label: `库存 ${props.product.stock} 件`, className: 'ok' }
})

const description = computed(() => props.product.description?.trim() || '暂无商品描述')
</script>

<template>
  <RouterLink
    :to="{ name: 'product-detail', params: { id: product.id } }"
    class="product-card"
    data-testid="product-card"
  >
    <ProductVisual :name="product.name" :product-id="product.id" />
    <div class="card-body">
      <div class="card-meta">
        <span class="category-chip">{{ categoryName || `分类 #${product.category_id}` }}</span>
        <span class="stock-badge" :class="stockState.className">{{ stockState.label }}</span>
      </div>
      <h3 class="product-name" :title="product.name">{{ product.name }}</h3>
      <p class="product-desc" :title="description">{{ description }}</p>
      <div class="card-footer">
        <span class="price money" data-testid="product-price">{{ formatMoney(product.price_cents) }}</span>
        <span class="detail-hint">查看详情</span>
      </div>
    </div>
  </RouterLink>
</template>

<style scoped>
.product-card {
  display: flex;
  flex-direction: column;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 12px;
  box-shadow: var(--shadow-sm);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease;
  height: 100%;
}

.product-card:hover {
  transform: translateY(-3px);
  border-color: #bfdbfe;
  box-shadow: var(--shadow-md);
}

.card-body {
  display: flex;
  flex-direction: column;
  flex: 1;
  padding: 12px 4px 2px;
  gap: 6px;
}

.card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.category-chip {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-primary);
  background: var(--color-primary-soft);
  padding: 2px 8px;
  border-radius: 999px;
  white-space: nowrap;
}

.stock-badge {
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.stock-badge.ok {
  color: var(--color-success);
}

.stock-badge.low {
  color: var(--color-warning);
}

.stock-badge.out {
  color: var(--color-danger);
}

.product-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--color-text);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 42px;
}

.product-desc {
  font-size: 12.5px;
  color: var(--color-text-secondary);
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 39px;
}

.card-footer {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  margin-top: auto;
  border-top: 1px solid var(--color-border);
}

.price {
  font-size: 19px;
  color: var(--color-text);
}

.detail-hint {
  font-size: 12px;
  color: var(--color-primary);
  font-weight: 600;
}
</style>
