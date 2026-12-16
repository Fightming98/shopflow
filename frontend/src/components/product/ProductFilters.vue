<script setup lang="ts">
import { reactive, watch } from 'vue'
import { RotateCcw, Search } from 'lucide-vue-next'
import { filtersToForm, PRODUCT_SORT_OPTIONS, type ProductFilterForm, type ProductFilters } from '@/utils/productQuery'
import type { Category } from '@/types/product'

/**
 * 商品筛选侧栏：只负责收集筛选表单输入并通知父级，
 * 真正的请求参数映射、校验与路由同步由父页面统一处理。
 */
const props = defineProps<{
  categories: Category[]
  filters: ProductFilters
  loading?: boolean
}>()

const emit = defineEmits<{
  (e: 'search', form: ProductFilterForm): void
  (e: 'reset'): void
}>()

const form = reactive<ProductFilterForm>(filtersToForm(props.filters))

// 路由 query 变化（如浏览器前进后退）时，同步回填表单
watch(
  () => props.filters,
  (next) => {
    Object.assign(form, filtersToForm(next))
  },
  { deep: true },
)

function submit(): void {
  emit('search', { ...form })
}

function selectCategory(categoryId: number | null): void {
  form.categoryId = categoryId
  // 点击分类立即筛选，页码由父页面重置为第 1 页
  emit('search', { ...form })
}

function reset(): void {
  emit('reset')
}
</script>

<template>
  <form class="filters-card content-card" @submit.prevent="submit">
    <div class="filter-section">
      <label class="filter-label" for="product-keyword">关键词搜索</label>
      <el-input
        id="product-keyword"
        v-model="form.keyword"
        placeholder="搜索商品名称"
        maxlength="50"
        clearable
        data-testid="product-keyword-input"
      >
        <template #prefix>
          <Search :size="15" aria-hidden="true" />
        </template>
      </el-input>
    </div>

    <div class="filter-section">
      <span class="filter-label">商品分类</span>
      <div class="category-list" role="listbox" aria-label="商品分类">
        <button
          type="button"
          class="category-option"
          :class="{ active: form.categoryId === null }"
          data-testid="category-option-all"
          @click="selectCategory(null)"
        >
          全部分类
        </button>
        <button
          v-for="category in categories"
          :key="category.id"
          type="button"
          class="category-option"
          :class="{ active: form.categoryId === category.id }"
          :data-testid="`category-option-${category.id}`"
          @click="selectCategory(category.id)"
        >
          {{ category.name }}
        </button>
      </div>
    </div>

    <div class="filter-section">
      <span class="filter-label">价格区间（元）</span>
      <div class="price-range">
        <el-input
          v-model="form.minPriceYuan"
          placeholder="最低价"
          inputmode="decimal"
          clearable
          data-testid="min-price-input"
        />
        <span class="range-separator">—</span>
        <el-input
          v-model="form.maxPriceYuan"
          placeholder="最高价"
          inputmode="decimal"
          clearable
          data-testid="max-price-input"
        />
      </div>
    </div>

    <div class="filter-section">
      <label class="filter-label" for="product-sort">排序方式</label>
      <el-select id="product-sort" v-model="form.sort" class="full-width" data-testid="sort-select">
        <el-option
          v-for="option in PRODUCT_SORT_OPTIONS"
          :key="option.value"
          :label="option.label"
          :value="option.value"
        />
      </el-select>
    </div>

    <div class="filter-actions">
      <el-button type="primary" native-type="submit" :loading="loading" data-testid="search-submit">
        <Search v-if="!loading" :size="15" class="btn-icon" aria-hidden="true" />
        搜索
      </el-button>
      <el-button plain type="default" :disabled="loading" data-testid="filter-reset" @click="reset">
        <RotateCcw :size="15" class="btn-icon" aria-hidden="true" />
        重置
      </el-button>
    </div>
  </form>
</template>

<style scoped>
.filters-card {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  position: sticky;
  top: 84px;
}

.filter-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.filter-label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--color-text-secondary);
  letter-spacing: 0.02em;
}

.category-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.category-option {
  display: flex;
  align-items: center;
  width: 100%;
  text-align: left;
  padding: 8px 10px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--color-text);
  font-size: 13.5px;
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.category-option:hover {
  background: var(--color-bg);
}

.category-option.active {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
  font-weight: 600;
  border-color: #dbeafe;
}

.price-range {
  display: flex;
  align-items: center;
  gap: 6px;
}

.range-separator {
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.full-width {
  width: 100%;
}

.filter-actions {
  display: flex;
  gap: 10px;
}

.filter-actions :deep(.el-button) {
  flex: 1;
}

.btn-icon {
  margin-right: 5px;
}

@media (max-width: 960px) {
  .filters-card {
    position: static;
  }

  .category-list {
    flex-direction: row;
    flex-wrap: wrap;
  }

  .category-option {
    width: auto;
    border: 1px solid var(--color-border);
    padding: 6px 12px;
  }
}
</style>
