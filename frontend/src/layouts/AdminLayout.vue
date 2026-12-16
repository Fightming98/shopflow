<script setup lang="ts">
import { computed, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Boxes,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Store,
  Tags,
  X,
} from 'lucide-vue-next'
import BrandLogo from '@/components/common/BrandLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'

interface AdminNavItem {
  to: string
  label: string
  icon: Component
  exact?: boolean
}

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

const sidebarOpen = ref(false)

const navItems: AdminNavItem[] = [
  { to: '/admin', label: '后台首页', icon: LayoutDashboard, exact: true },
  { to: '/admin/products', label: '商品管理', icon: Package },
  { to: '/admin/categories', label: '分类管理', icon: Tags },
  { to: '/admin/inventory', label: '库存管理', icon: Boxes },
  { to: '/admin/orders', label: '订单管理', icon: ClipboardList },
]

const currentTitle = computed(() => route.meta.title ?? '管理后台')

const adminInitial = computed(() => {
  const name = authStore.displayName
  return name ? name.slice(0, 1).toUpperCase() : 'A'
})

watch(
  () => route.fullPath,
  () => {
    sidebarOpen.value = false
  },
)

function isActive(item: AdminNavItem): boolean {
  if (item.exact) return route.path === item.to
  return route.path === item.to || route.path.startsWith(`${item.to}/`)
}

function handleLogout(): void {
  authStore.logout()
  cartStore.reset()
  ElMessage.success('已退出登录')
  void router.push({ name: 'home' })
}
</script>

<template>
  <div class="admin-shell">
    <aside class="admin-sidebar" :class="{ open: sidebarOpen }" aria-label="管理后台导航">
      <div class="sidebar-brand">
        <BrandLogo />
        <button
          type="button"
          class="sidebar-close"
          aria-label="关闭导航"
          @click="sidebarOpen = false"
        >
          <X :size="19" aria-hidden="true" />
        </button>
      </div>
      <span class="sidebar-caption">运营后台</span>
      <nav class="admin-nav">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="admin-nav-link"
          :class="{ active: isActive(item) }"
          :data-testid="`admin-nav-${item.to.replace(/\//g, '-').replace(/^-/, '')}`"
        >
          <component :is="item.icon" :size="18" aria-hidden="true" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <div class="sidebar-footer">
        <RouterLink to="/" class="store-link">
          <Store :size="17" aria-hidden="true" />
          返回用户商城
        </RouterLink>
      </div>
    </aside>

    <div v-if="sidebarOpen" class="sidebar-overlay" @click="sidebarOpen = false"></div>

    <div class="admin-main">
      <header class="admin-header">
        <div class="header-left">
          <button
            type="button"
            class="menu-toggle"
            aria-label="打开导航"
            data-testid="admin-menu-toggle"
            @click="sidebarOpen = true"
          >
            <Menu :size="21" aria-hidden="true" />
          </button>
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ name: 'admin-dashboard' }">管理后台</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <div class="admin-user" data-testid="admin-user-info">
            <span class="avatar" aria-hidden="true">{{ adminInitial }}</span>
            <div class="admin-user-text">
              <span class="admin-name">{{ authStore.user?.nickname || '管理员' }}</span>
              <span class="admin-email">{{ authStore.user?.email }}</span>
            </div>
            <el-tag size="small" type="warning" effect="light">管理员</el-tag>
          </div>
          <el-button text type="danger" data-testid="admin-logout" @click="handleLogout">
            <LogOut :size="16" class="logout-icon" aria-hidden="true" />
            退出登录
          </el-button>
        </div>
      </header>

      <main class="admin-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<style scoped>
.admin-shell {
  display: flex;
  min-height: 100vh;
  background: var(--color-bg);
}

.admin-sidebar {
  width: 236px;
  flex-shrink: 0;
  background: var(--color-surface);
  border-right: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
  padding: 18px 14px;
  position: sticky;
  top: 0;
  height: 100vh;
  z-index: 120;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 6px;
}

.sidebar-close {
  display: none;
  border: none;
  background: transparent;
  color: var(--color-text-secondary);
  cursor: pointer;
  padding: 4px;
}

.sidebar-caption {
  margin: 16px 10px 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--color-text-muted);
  text-transform: uppercase;
}

.admin-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-top: 4px;
}

.admin-nav-link {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 9px;
  color: var(--color-text-secondary);
  font-size: 14px;
  font-weight: 500;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.admin-nav-link:hover {
  background: var(--color-bg);
  color: var(--color-text);
}

.admin-nav-link.active {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
  font-weight: 600;
}

.sidebar-footer {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--color-border);
}

.store-link {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 12px;
  border-radius: 9px;
  font-size: 13.5px;
  color: var(--color-text-secondary);
}

.store-link:hover {
  background: var(--color-bg);
  color: var(--color-primary);
}

.admin-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.admin-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 64px;
  padding: 0 28px;
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  position: sticky;
  top: 0;
  z-index: 90;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.menu-toggle {
  display: none;
  border: none;
  background: transparent;
  color: var(--color-text);
  cursor: pointer;
  padding: 6px;
  border-radius: 8px;
}

.menu-toggle:hover {
  background: var(--color-bg);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.admin-user {
  display: flex;
  align-items: center;
  gap: 9px;
}

.avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--color-primary);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
}

.admin-user-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.admin-name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--color-text);
}

.admin-email {
  font-size: 11.5px;
  color: var(--color-text-secondary);
}

.logout-icon {
  margin-right: 5px;
}

.admin-content {
  padding: 26px 28px 48px;
  width: 100%;
  max-width: 1320px;
  margin: 0 auto;
}

.sidebar-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  z-index: 110;
}

@media (max-width: 960px) {
  .admin-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    transform: translateX(-100%);
    transition: transform 0.2s ease;
    box-shadow: var(--shadow-md);
  }

  .admin-sidebar.open {
    transform: translateX(0);
  }

  .sidebar-close,
  .menu-toggle {
    display: inline-flex;
  }

  .admin-header {
    padding: 0 16px;
  }

  .admin-content {
    padding: 18px 16px 40px;
  }
}

@media (max-width: 680px) {
  .admin-user-text {
    display: none;
  }

  .header-right .el-button {
    padding: 6px;
  }

  .admin-user .el-tag {
    display: none;
  }
}
</style>
