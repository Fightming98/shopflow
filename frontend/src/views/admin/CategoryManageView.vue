<script setup lang="ts">
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Pencil, Plus, Trash2 } from 'lucide-vue-next'
import EmptyState from '@/components/common/EmptyState.vue'
import ErrorState from '@/components/common/ErrorState.vue'
import LoadingState from '@/components/common/LoadingState.vue'
import { createCategory, deleteCategory, getCategories, updateCategory } from '@/api/categories'
import { ApiError, getApiErrorMessage, showApiError } from '@/utils/error'
import { isValidCategoryName } from '@/utils/validators'
import type { Category } from '@/types/product'

interface CategoryFormValues {
  name: string
  description: string
  sortOrder: number
}

const categories = ref<Category[]>([])
const loading = ref(true)
const errorMessage = ref('')
const deletingId = ref<number | null>(null)

const dialogVisible = ref(false)
const dialogMode = ref<'create' | 'edit'>('create')
const editingId = ref<number | null>(null)
const submitting = ref(false)
const formRef = ref<FormInstance>()
const form = reactive<CategoryFormValues>({
  name: '',
  description: '',
  sortOrder: 0,
})

const rules: FormRules<CategoryFormValues> = {
  name: [
    { required: true, message: '请输入分类名称', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidCategoryName(String(value).trim())) {
          callback(new Error('分类名称需为 1–50 个字符，且不能全为空格'))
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
        if (String(value ?? '').length > 255) {
          callback(new Error('分类描述不能超过 255 个字符'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  sortOrder: [
    {
      validator: (_rule, value, callback) => {
        if (typeof value !== 'number' || !Number.isInteger(value)) {
          callback(new Error('排序值必须为整数'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
}

async function loadCategories(): Promise<void> {
  loading.value = true
  errorMessage.value = ''
  try {
    categories.value = await getCategories()
  } catch (error) {
    errorMessage.value = getApiErrorMessage(error, '分类列表加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadCategories()
})

function openCreate(): void {
  dialogMode.value = 'create'
  editingId.value = null
  Object.assign(form, { name: '', description: '', sortOrder: 0 })
  dialogVisible.value = true
  void nextTick(() => formRef.value?.clearValidate())
}

function openEdit(category: Category): void {
  dialogMode.value = 'edit'
  editingId.value = category.id
  Object.assign(form, {
    name: category.name,
    description: category.description ?? '',
    sortOrder: category.sort_order,
  })
  dialogVisible.value = true
  void nextTick(() => formRef.value?.clearValidate())
}

async function handleSubmit(): Promise<void> {
  if (!formRef.value || submitting.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  const name = form.name.trim()
  if (!isValidCategoryName(name)) {
    ElMessage.error('分类名称需为 1–50 个字符')
    return
  }
  if (!Number.isInteger(form.sortOrder)) {
    ElMessage.error('排序值必须为整数')
    return
  }
  const description = form.description.trim() ? form.description.trim() : null
  // PUT 整体更新：description 与 sort_order 每次都会随请求完整提交
  const payload = { name, description, sort_order: form.sortOrder }

  submitting.value = true
  try {
    if (dialogMode.value === 'edit' && editingId.value !== null) {
      await updateCategory(editingId.value, payload)
      ElMessage.success('分类已更新')
    } else {
      await createCategory(payload)
      ElMessage.success('分类创建成功')
    }
    dialogVisible.value = false
    await loadCategories()
  } catch (error) {
    // 名称重复（409 CATEGORY_NAME_EXISTS）等错误由统一错误提示展示，弹窗保持打开便于修改
    showApiError(error, '保存分类失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(category: Category): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `确定删除分类「${category.name}」吗？若分类下仍有商品（包括已下架商品），后端会拒绝删除。`,
      '删除分类',
      {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  deletingId.value = category.id
  try {
    await deleteCategory(category.id)
    ElMessage.success(`分类「${category.name}」已删除`)
    await loadCategories()
  } catch (error) {
    showApiError(error, '删除分类失败')
    if (error instanceof ApiError && error.code === 'CATEGORY_NOT_FOUND') {
      await loadCategories()
    }
  } finally {
    deletingId.value = null
  }
}
</script>

<template>
  <div class="category-manage-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">分类管理</h1>
        <p class="page-subtitle">维护商品分类信息；分类下存在商品时不可删除</p>
      </div>
      <el-button type="primary" data-testid="category-create-button" @click="openCreate">
        <Plus :size="16" class="btn-icon" aria-hidden="true" />
        新增分类
      </el-button>
    </div>

    <div class="content-card table-card">
      <LoadingState v-if="loading" text="正在加载分类…" />
      <ErrorState
        v-else-if="errorMessage"
        title="分类列表加载失败"
        :message="errorMessage"
        @retry="loadCategories"
      />
      <EmptyState
        v-else-if="categories.length === 0"
        title="暂无商品分类"
        description="点击「新增分类」创建第一个商品分类。"
        data-testid="category-empty"
      >
        <el-button type="primary" @click="openCreate">新增分类</el-button>
      </EmptyState>
      <template v-else>
        <el-table :data="categories" stripe style="width: 100%" data-testid="category-table">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="name" label="分类名称" min-width="160">
            <template #default="{ row }">
              <span class="category-name">{{ row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="描述" min-width="240">
            <template #default="{ row }">
              <span class="category-desc">{{ row.description || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="sort_order" label="排序值" width="100" align="center" />
          <el-table-column label="操作" width="160" align="center" fixed="right">
            <template #default="{ row }">
              <el-button
                text
                type="primary"
                size="small"
                :data-testid="`category-edit-${row.id}`"
                @click="openEdit(row)"
              >
                <Pencil :size="14" class="btn-icon" aria-hidden="true" />
                编辑
              </el-button>
              <el-button
                text
                type="danger"
                size="small"
                :loading="deletingId === row.id"
                :data-testid="`category-delete-${row.id}`"
                @click="handleDelete(row)"
              >
                <Trash2 v-if="deletingId !== row.id" :size="14" class="btn-icon" aria-hidden="true" />
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新增分类' : '编辑分类'"
      width="480px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="分类名称" prop="name">
          <el-input
            v-model="form.name"
            placeholder="请输入分类名称（1–50 个字符）"
            maxlength="50"
            show-word-limit
            data-testid="category-form-name"
          />
        </el-form-item>
        <el-form-item label="分类描述（可选）" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="3"
            placeholder="请输入分类描述（最多 255 个字符）"
            maxlength="255"
            show-word-limit
            data-testid="category-form-description"
          />
        </el-form-item>
        <el-form-item label="排序值" prop="sortOrder">
          <el-input-number
            v-model="form.sortOrder"
            :step="1"
            step-strictly
            data-testid="category-form-sort"
          />
          <p class="field-hint">数值越小排序越靠前，相同排序值按分类 ID 升序展示。</p>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="submitting" data-testid="category-form-cancel" @click="dialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          data-testid="category-form-submit"
          @click="handleSubmit"
        >
          {{ submitting ? '保存中…' : dialogMode === 'create' ? '创建分类' : '保存修改' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.btn-icon {
  margin-right: 5px;
}

.category-name {
  font-weight: 600;
  color: var(--color-text);
}

.category-desc {
  color: var(--color-text-secondary);
  font-size: 13px;
}

.field-hint {
  width: 100%;
  margin-top: 4px;
  font-size: 12px;
  color: var(--color-text-muted);
}
</style>
