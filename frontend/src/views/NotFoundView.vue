<script setup lang="ts">
import { Compass, Home } from 'lucide-vue-next'
</script>

<template>
  <div class="not-found-page">
    <div class="not-found-card content-card">
      <div class="not-found-icon" aria-hidden="true">
        <Compass :size="34" />
      </div>
      <p class="not-found-code">404</p>
      <h1 class="not-found-title">页面不存在</h1>
      <p class="not-found-desc">你访问的页面可能已被移除，或链接地址有误。</p>
      <RouterLink to="/">
        <el-button type="primary" size="large">
          <Home :size="16" class="btn-icon" aria-hidden="true" />
          返回首页
        </el-button>
      </RouterLink>
    </div>
  </div>
</template>

<style scoped>
.not-found-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  background: var(--color-bg);
}

.not-found-card {
  max-width: 440px;
  width: 100%;
  text-align: center;
  padding: 44px 32px;
}

.not-found-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 68px;
  height: 68px;
  border-radius: 20px;
  background: var(--color-primary-soft);
  color: var(--color-primary);
  margin-bottom: 14px;
}

.not-found-code {
  font-size: 14px;
  font-weight: 800;
  letter-spacing: 0.18em;
  color: var(--color-primary);
}

.not-found-title {
  margin-top: 6px;
  font-size: 24px;
  font-weight: 800;
}

.not-found-desc {
  margin: 10px 0 24px;
  font-size: 14px;
  color: var(--color-text-secondary);
}

.btn-icon {
  margin-right: 6px;
}
</style>
