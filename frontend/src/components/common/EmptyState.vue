<script setup lang="ts">
import { PackageOpen } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    title?: string
    description?: string
  }>(),
  {
    title: '暂无内容',
    description: '',
  },
)
</script>

<template>
  <div class="empty-state">
    <div class="empty-icon" aria-hidden="true">
      <PackageOpen :size="28" />
    </div>
    <h3 class="empty-title">{{ title }}</h3>
    <p v-if="description" class="empty-description">{{ description }}</p>
    <div v-if="$slots.default" class="empty-action">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 56px 24px;
  gap: 10px;
}

.empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 60px;
  height: 60px;
  border-radius: 18px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  margin-bottom: 4px;
}

.empty-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--color-text);
}

.empty-description {
  max-width: 420px;
  color: var(--color-text-secondary);
  font-size: 14px;
}

.empty-action {
  margin-top: 10px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
}
</style>
