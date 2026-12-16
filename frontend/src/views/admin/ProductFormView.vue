<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowLeft } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import { getCategories } from '@/api/categories'
import { createProduct, getProduct, updateProduct } from '@/api/products'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { centsToYuanInput, yuanToCents } from '@/utils/format'
import { isValidProductName } from '@/utils/validators'
import type { Category, Product } from '@/types/product'

const route = useRoute()
const router = useRouter()

interface ProductFormValues {
  categoryId: number | null
  name: string
  description: string
  priceYuan: string
  stock: number
}

const isEdit = computed(() => route.name === 'admin-product-edit')
const productId = computed(() => Number(route.params.id))

const formRef = ref<FormInstance>()
const form = reactive<ProductFormValues>({
  categoryId: null,
  name: '',
  description: '',
  priceYuan: '',
  stock: 0,
})

const categories = ref<Category[]>([])
const product = ref<Product | null>(null)
const loading = ref(true)
const loadError = ref('')
const notFound = ref(false)
const submitting = ref(false)

const rules: FormRules<ProductFormValues> = {
  categoryId: [
    {
      validator: (_rule, value, callback) => {
        if (value === null || value === undefined || value === '') {
          callback(new Error('请选择商品分类'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
  name: [
    { required: true, message: '请输入商品名称', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        const text = String(value).trim()
        if (!isValidProductName(text)) {
          callback(new Error('商品名称需为 1–100 个字符'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  description: [
    {
      validator: (_rule, value, callback) => {
        if (String(value ?? '').length > 2000) {
          callback(new Error('商品描述不能超过 2000 个字符'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  priceYuan: [
    { required: true, message: '请输入商品价格', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        const cents = yuanToCents(String(value))
        if (cents === null) {
          callback(new Error('请输入合法金额（非负，最多两位小数）'))
          return
        }
        if (cents < 1) {
          callback(new Error('商品价格必须大于 0'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  stock: [
    {
      validator: (_rule, value, callback) => {
        if (typeof value !== 'number' || !Number.isInteger(value) || value < 0) {
          callback(new Error('库存必须为非负整数'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
}

async function loadData(): Promise<void> {
  loading.value = true
  loadError.value = ''
  notFound.value = false
  product.value = null

  if (isEdit.value && (!Number.isInteger(productId.value) || productId.value <= 0)) {
    loading.value = false
    notFound.value = true
    return
  }

  try {
    const [categoryList, detail] = await Promise.all([
      getCategories(),
      isEdit.value ? getProduct(productId.value) : Promise.resolve(null),
    ])
    categories.value = categoryList
    if (detail) {
      product.value = detail
      form.categoryId = detail.category_id
      form.name = detail.name
      form.description = detail.description ?? ''
      form.priceYuan = centsToYuanInput(detail.price_cents)
      form.stock = detail.stock
    }
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.code === 'PRODUCT_NOT_FOUND' || error.code === 'CATEGORY_NOT_FOUND')
    ) {
      notFound.value = true
    } else {
      loadError.value = getApiErrorMessage(error, '商品数据加载失败')
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadData()
})

async function handleSubmit(): Promise<void> {
  if (!formRef.value || submitting.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const priceCents = yuanToCents(form.priceYuan)
  if (priceCents === null || priceCents < 1) {
    ElMessage.error('商品价格必须为大于 0 的金额（最多两位小数）')
    return
  }
  if (form.categoryId === null) {
    ElMessage.error('请选择商品分类')
    return
  }
  if (!isEdit.value && (!Number.isInteger(form.stock) || form.stock < 0)) {
    ElMessage.error('库存必须为非负整数')
    return
  }

  const description = form.description.trim() ? form.description.trim() : null
  const name = form.name.trim()

  submitting.value = true
  try {
    if (isEdit.value) {
      // 编辑严格遵守 API-012 字段边界：只提交 category_id/name/description/price_cents，绝不提交 stock
      await updateProduct(productId.value, {
        category_id: form.categoryId,
        name,
        description,
        price_cents: priceCents,
      })
      ElMessage.success('商品信息已更新')
    } else {
      // 创建商品 API-011 支持初始库存，金额以整数分提交
      await createProduct({
        category_id: form.categoryId,
        name,
        description,
        price_cents: priceCents,
        stock: form.stock,
      })
      ElMessage.success('商品创建成功')
    }
    await router.push({ name: 'admin-products' })
  } catch (error) {
    showApiError(error, '保存商品失败')
  } finally {
    submitting.value = false
  }
}

function goBack(): void {
  void router.push({ name: 'admin-products' })
}
</script>

<template>
  <div class="product-form-page">
    <RouterLink :to="{ name: 'admin-products' }" class="back-link">
      <ArrowLeft :size="16" aria-hidden="true" />
      返回商品管理
    </RouterLink>

    <div class="page-header">
      <div>
        <h1 class="page-title">{{ isEdit ? '编辑商品' : '新增商品' }}</h1>
        <p class="page-subtitle">
          {{
            isEdit
              ? '编辑仅可修改分类、名称、描述与价格；库存需前往库存管理单独调整'
              : '填写商品基础信息与初始库存，价格按元输入并转换为整数分提交'
          }}
        </p>
      </div>
    </div>

    <div class="content-card form-card">
      <LoadingState v-if="loading" text="正在加载商品信息…" />

      <EmptyState
        v-else-if="notFound"
        title="商品不存在或已下架"
        description="无法编辑该商品，请返回商品管理查看最新列表。"
      >
        <el-button type="primary" @click="goBack">返回商品管理</el-button>
      </EmptyState>

      <ErrorState
        v-else-if="loadError"
        title="商品信息加载失败"
        :message="loadError"
        @retry="loadData"
      />

      <el-form
        v-else
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="product-form"
        @submit.prevent="handleSubmit"
      >
        <el-alert
          v-if="categories.length === 0"
          class="form-alert"
          type="warning"
          :closable="false"
          show-icon
          title="暂无可选商品分类"
          description="请先前往分类管理创建分类，再回来创建商品。"
        />

        <el-form-item label="商品分类" prop="categoryId">
          <el-select
            v-model="form.categoryId"
            placeholder="请选择商品分类"
            filterable
            style="width: 100%"
            data-testid="product-form-category"
          >
            <el-option
              v-for="category in categories"
              :key="category.id"
              :label="category.name"
              :value="category.id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="商品名称" prop="name">
          <el-input
            v-model="form.name"
            placeholder="请输入商品名称（1–100 个字符）"
            maxlength="100"
            show-word-limit
            data-testid="product-form-name"
          />
        </el-form-item>

        <el-form-item label="商品描述（可选）" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="4"
            placeholder="请输入商品描述（最多 2000 个字符）"
            maxlength="2000"
            show-word-limit
            data-testid="product-form-description"
          />
        </el-form-item>

        <el-form-item label="商品价格（元）" prop="priceYuan">
          <el-input
            v-model="form.priceYuan"
            placeholder="例如 199.00"
            inputmode="decimal"
            data-testid="product-form-price"
          >
            <template #prefix>¥</template>
          </el-input>
          <p class="field-hint">最多两位小数，提交后端时转换为整数分，例如 199.00 元提交为 19900 分。</p>
        </el-form-item>

        <template v-if="!isEdit">
          <el-form-item label="初始库存" prop="stock">
            <el-input-number
              v-model="form.stock"
              :min="0"
              :step="1"
              step-strictly
              data-testid="product-form-stock"
            />
            <p class="field-hint">库存必须为非负整数；创建后如需变更库存，请前往库存管理。</p>
          </el-form-item>
        </template>
        <template v-else>
          <el-form-item label="当前库存（只读）">
            <div class="stock-readonly" data-testid="product-form-stock-readonly">
              <span class="stock-value">{{ product?.stock ?? 0 }} 件</span>
              <el-tag
                :type="(product?.stock ?? 0) <= 0 ? 'danger' : (product?.stock ?? 0) <= 5 ? 'warning' : 'success'"
                effect="light"
                round
              >
                只读
              </el-tag>
            </div>
            <p class="field-hint">
              商品编辑接口不允许修改库存，请前往
              <RouterLink
                :to="{ name: 'admin-inventory', query: { keyword: product?.name ?? '' } }"
                class="link-primary"
              >
                库存管理
              </RouterLink>
              调整。
            </p>
          </el-form-item>
        </template>

        <div class="form-actions">
          <el-button
            type="primary"
            native-type="submit"
            :loading="submitting"
            data-testid="product-form-submit"
          >
            {{ submitting ? '保存中…' : isEdit ? '保存修改' : '创建商品' }}
          </el-button>
          <el-button plain :disabled="submitting" data-testid="product-form-cancel" @click="goBack">
            取消
          </el-button>
        </div>
      </el-form>
    </div>
  </div>
</template>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.back-link:hover {
  color: var(--color-primary);
}

.form-card {
  padding: 24px;
}

.product-form {
  max-width: 720px;
}

.form-alert {
  margin-bottom: 18px;
}

.field-hint {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-muted);
  line-height: 1.6;
}

.stock-readonly {
  display: flex;
  align-items: center;
  gap: 10px;
}

.stock-value {
  font-size: 15px;
  font-weight: 700;
  color: var(--color-text);
}

.form-actions {
  display: flex;
  gap: 10px;
  margin-top: 8px;
  padding-top: 18px;
  border-top: 1px solid var(--color-border);
}

@media (max-width: 560px) {
  .form-card {
    padding: 16px;
  }
}
</style>
