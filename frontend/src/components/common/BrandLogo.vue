<script setup lang="ts">
withDefaults(
  defineProps<{
    /** 紧凑模式只显示图标，用于移动端或侧栏折叠 */
    compact?: boolean
  }>(),
  { compact: false },
)
</script>

<template>
  <RouterLink to="/" class="brand" aria-label="ShopFlow 首页">
    <span class="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 32 32" width="24" height="24" fill="none">
        <path
          d="M7 10h18l-2 9.2a2 2 0 0 1-2 1.6H11a2 2 0 0 1-2-1.6L7 10Z"
          stroke="currentColor"
          stroke-width="2"
          stroke-linejoin="round"
        />
        <path
          d="M12 10a4 4 0 0 1 8 0"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        />
        <circle cx="12.5" cy="24.5" r="1.4" fill="currentColor" />
        <circle cx="19.5" cy="24.5" r="1.4" fill="currentColor" />
      </svg>
    </span>
    <span v-if="!compact" class="brand-text">
      <span class="brand-name">ShopFlow</span>
      <span class="brand-tagline">轻量电商商城</span>
    </span>
  </RouterLink>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--color-primary);
  color: #fff;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}

.brand-name {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: var(--color-text);
}

.brand-tagline {
  font-size: 11px;
  color: var(--color-text-secondary);
  letter-spacing: 0.04em;
}
</style>
