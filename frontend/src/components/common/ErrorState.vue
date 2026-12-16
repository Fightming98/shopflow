<script setup lang="ts">
import { CircleAlert, RefreshCw } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    title?: string
    message?: string
    /** 是否显示重试按钮 */
    retryable?: boolean
  }>(),
  {
    title: '加载失败',
    message: '请稍后重试',
    retryable: true,
  },
)

const emit = defineEmits<{
  (e: 'retry'): void
}>()
</script>

<template>
  <div class="error-state" role="alert">
    <div class="error-icon" aria-hidden="true">
      <CircleAlert :size="26" />
    </div>
    <h3 class="error-title">{{ title }}</h3>
    <p class="error-message">{{ message }}</p>
    <div class="error-actions">
      <el-button v-if="retryable" type="primary" plain @click="emit('retry')">
        <RefreshCw :size="15" class="btn-icon" aria-hidden="true" />
        重新加载
      </el-button>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 52px 24px;
  gap: 10px;
}

.error-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: var(--color-danger-soft);
  color: var(--color-danger);
  margin-bottom: 4px;
}

.error-title {
  font-size: 17px;
  font-weight: 700;
}

.error-message {
  max-width: 460px;
  color: var(--color-text-secondary);
  font-size: 14px;
}

.error-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 8px;
}

.btn-icon {
  margin-right: 6px;
}
</style>
