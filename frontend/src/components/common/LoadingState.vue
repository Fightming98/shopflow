<script setup lang="ts">
import { LoaderCircle } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    text?: string
  }>(),
  { text: '正在加载，请稍候…' },
)
</script>

<template>
  <div class="state-block" role="status" aria-live="polite">
    <LoaderCircle class="spinner" :size="26" aria-hidden="true" />
    <p class="state-text">{{ text }}</p>
  </div>
</template>

<style scoped>
.state-block {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 56px 24px;
  color: var(--color-text-secondary);
}

.spinner {
  color: var(--color-primary);
  animation: spin 0.9s linear infinite;
}

.state-text {
  font-size: 14px;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spinner {
    animation: none;
  }
}
</style>
