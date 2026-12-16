<script setup lang="ts">
import { computed } from 'vue'
import { ArrowRight, Boxes, ClipboardList, Package, ShieldCheck, Tags } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const authStore = useAuthStore()

const entries = [
  {
    to: '/admin/products',
    title: '商品管理',
    description: '查询、创建、编辑商品，或对商品执行软删除下架。',
    icon: Package,
    accent: 'blue',
    testId: 'dashboard-entry-products',
  },
  {
    to: '/admin/categories',
    title: '分类管理',
    description: '维护商品分类的名称、描述与排序，分类含商品时不可删除。',
    icon: Tags,
    accent: 'green',
    testId: 'dashboard-entry-categories',
  },
  {
    to: '/admin/inventory',
    title: '库存管理',
    description: '通过库存调整接口增减商品库存并记录调整原因。',
    icon: Boxes,
    accent: 'orange',
    testId: 'dashboard-entry-inventory',
  },
  {
    to: '/admin/orders',
    title: '订单管理',
    description: '查看全局订单、按状态与用户筛选，并推进订单状态。',
    icon: ClipboardList,
    accent: 'purple',
    testId: 'dashboard-entry-orders',
  },
]

const adminCreatedAt = computed(() => formatDateTime(authStore.user?.created_at))
</script>

<template>
  <div class="dashboard-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">后台首页</h1>
        <p class="page-subtitle">欢迎回来，{{ authStore.displayName }}。请选择需要管理的业务模块。</p>
      </div>
    </div>

    <section class="account-card content-card">
      <div class="account-main">
        <span class="account-avatar" aria-hidden="true">
          {{ authStore.displayName.slice(0, 1).toUpperCase() || 'A' }}
        </span>
        <div>
          <h2 class="account-name">{{ authStore.user?.nickname || '管理员' }}</h2>
          <p class="account-email">{{ authStore.user?.email }}</p>
        </div>
        <el-tag type="warning" effect="light" round>管理员</el-tag>
      </div>
      <dl class="account-meta">
        <div>
          <dt>用户 ID</dt>
          <dd>{{ authStore.user?.id ?? '—' }}</dd>
        </div>
        <div>
          <dt>角色</dt>
          <dd>{{ authStore.user?.role === 'admin' ? '管理员（admin）' : authStore.user?.role }}</dd>
        </div>
        <div>
          <dt>账号创建时间</dt>
          <dd>{{ adminCreatedAt }}</dd>
        </div>
      </dl>
    </section>

    <div class="section-heading entries-heading">
      <h2 class="section-title">功能入口</h2>
      <span class="muted entries-tip">
        <ShieldCheck :size="14" class="tip-icon" aria-hidden="true" />
        后端接口负责最终权限校验
      </span>
    </div>

    <div class="entry-grid">
      <RouterLink
        v-for="entry in entries"
        :key="entry.to"
        :to="entry.to"
        class="entry-card content-card"
        :class="`accent-${entry.accent}`"
        :data-testid="entry.testId"
      >
        <span class="entry-icon" aria-hidden="true">
          <component :is="entry.icon" :size="22" />
        </span>
        <div class="entry-body">
          <h3 class="entry-title">{{ entry.title }}</h3>
          <p class="entry-desc">{{ entry.description }}</p>
        </div>
        <ArrowRight :size="18" class="entry-arrow" aria-hidden="true" />
      </RouterLink>
    </div>

    <div class="notice-card content-card">
      <h2 class="notice-title">数据说明</h2>
      <p class="notice-text">
        当前后端暂未提供经营统计接口，因此后台首页不展示销售额、订单量或库存总量等虚构数据。
        各管理模块中的列表与操作结果均实时来自后端接口。
      </p>
    </div>
  </div>
</template>

<style scoped>
.account-card {
  padding: 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.account-main {
  display: flex;
  align-items: center;
  gap: 12px;
}

.account-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: var(--color-primary);
  color: #fff;
  font-size: 19px;
  font-weight: 800;
}

.account-name {
  font-size: 17px;
  font-weight: 700;
}

.account-email {
  font-size: 13px;
  color: var(--color-text-secondary);
}

.account-meta {
  display: flex;
  gap: 32px;
  margin: 0;
  flex-wrap: wrap;
}

.account-meta div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.account-meta dt {
  font-size: 11.5px;
  color: var(--color-text-muted);
}

.account-meta dd {
  margin: 0;
  font-size: 13.5px;
  font-weight: 600;
}

.entries-heading {
  margin-top: 26px;
}

.entries-tip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
}

.tip-icon {
  color: var(--color-success);
}

.entry-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.entry-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 20px;
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease,
    border-color 0.16s ease;
  --entry-bg: var(--color-primary-soft);
  --entry-fg: var(--color-primary);
}

.entry-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: #bfdbfe;
}

.entry-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border-radius: 13px;
  background: var(--entry-bg);
  color: var(--entry-fg);
  flex-shrink: 0;
}

.entry-body {
  flex: 1;
  min-width: 0;
}

.entry-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 4px;
}

.entry-desc {
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.6;
}

.entry-arrow {
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.accent-green {
  --entry-bg: #effaf5;
  --entry-fg: #0f766e;
}

.accent-orange {
  --entry-bg: #fff7ed;
  --entry-fg: #c2410c;
}

.accent-purple {
  --entry-bg: #f5f3ff;
  --entry-fg: #6d28d9;
}

.notice-card {
  margin-top: 20px;
  padding: 18px 20px;
}

.notice-title {
  font-size: 14px;
  font-weight: 700;
  margin-bottom: 6px;
}

.notice-text {
  font-size: 13px;
  line-height: 1.7;
  color: var(--color-text-secondary);
}

@media (max-width: 760px) {
  .entry-grid {
    grid-template-columns: 1fr;
  }
}
</style>
