<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Search,
  ShoppingCart,
  User as UserIcon,
  X,
} from 'lucide-vue-next'
import BrandLogo from '@/components/common/BrandLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

const drawerOpen = ref(false)
const searchKeyword = ref('')

// 与商品列表页 URL 中的 keyword 保持同步，便于直接刷新或复制搜索链接
watch(
  () => route.query.keyword,
  (keyword) => {
    if (route.name === 'products') {
      searchKeyword.value = typeof keyword === 'string' ? keyword : ''
    }
  },
  { immediate: true },
)

watch(
  () => route.fullPath,
  () => {
    drawerOpen.value = false
  },
)

onMounted(() => {
  // 已登录用户进入商城时拉取购物车，用于导航栏数量角标
  if (authStore.isAuthenticated) {
    void cartStore.fetchCart().catch(() => undefined)
  }
})

const avatarText = computed(() => {
  const name = authStore.displayName
  return name ? name.slice(0, 1).toUpperCase() : 'U'
})

const cartBadgeVisible = computed(
  () => authStore.isAuthenticated && cartStore.totalQuantity > 0,
)

function submitSearch(): void {
  const keyword = searchKeyword.value.trim().slice(0, 50)
  drawerOpen.value = false
  void router.push({
    name: 'products',
    query: keyword ? { keyword } : {},
  })
}

function handleLogout(): void {
  authStore.logout()
  cartStore.reset()
  ElMessage.success('已退出登录')
  drawerOpen.value = false
  if (route.meta.requiresAuth || route.meta.requiresAdmin) {
    void router.push({ name: 'home' })
  }
}

function handleUserCommand(command: string): void {
  if (command === 'orders') void router.push({ name: 'orders' })
  else if (command === 'cart') void router.push({ name: 'cart' })
  else if (command === 'admin') void router.push({ name: 'admin-dashboard' })
  else if (command === 'logout') handleLogout()
}
</script>

<template>
  <div class="site-shell">
    <header class="site-header">
      <div class="header-inner">
        <BrandLogo />

        <nav class="desktop-nav" aria-label="主导航">
          <RouterLink to="/" class="nav-link" exact-active-class="active">首页</RouterLink>
          <RouterLink to="/products" class="nav-link" active-class="active">全部商品</RouterLink>
          <RouterLink to="/orders" class="nav-link" active-class="active">我的订单</RouterLink>
          <RouterLink
            v-if="authStore.isAdmin"
            to="/admin"
            class="nav-link admin-link"
            data-testid="admin-entry-link"
          >
            <LayoutDashboard :size="15" aria-hidden="true" />
            管理后台
          </RouterLink>
        </nav>

        <form class="header-search" role="search" @submit.prevent="submitSearch">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索商品名称…"
            maxlength="50"
            clearable
            aria-label="搜索商品"
            data-testid="header-search-input"
          >
            <template #prefix>
              <Search :size="15" aria-hidden="true" />
            </template>
          </el-input>
          <el-button type="primary" native-type="submit" aria-label="搜索" data-testid="header-search-button">
            <Search :size="15" aria-hidden="true" />
          </el-button>
        </form>

        <div class="header-actions">
          <RouterLink
            to="/cart"
            class="icon-action"
            aria-label="购物车"
            data-testid="header-cart-link"
          >
            <el-badge
              :value="cartStore.totalQuantity"
              :max="99"
              :hidden="!cartBadgeVisible"
              data-testid="cart-badge"
            >
              <ShoppingCart :size="20" aria-hidden="true" />
            </el-badge>
            <span class="action-label">购物车</span>
          </RouterLink>

          <template v-if="authStore.isAuthenticated">
            <el-dropdown trigger="click" @command="handleUserCommand">
              <button type="button" class="user-trigger" data-testid="user-menu-trigger">
                <span class="avatar" aria-hidden="true">{{ avatarText }}</span>
                <span class="user-name">{{ authStore.displayName }}</span>
                <el-tag v-if="authStore.isAdmin" size="small" type="warning" effect="light">
                  管理员
                </el-tag>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item disabled>
                    <span class="dropdown-email">{{ authStore.user?.email }}</span>
                  </el-dropdown-item>
                  <el-dropdown-item command="orders" data-testid="menu-orders">
                    <Package :size="15" class="dropdown-icon" aria-hidden="true" />
                    我的订单
                  </el-dropdown-item>
                  <el-dropdown-item command="cart">
                    <ShoppingCart :size="15" class="dropdown-icon" aria-hidden="true" />
                    购物车
                  </el-dropdown-item>
                  <el-dropdown-item
                    v-if="authStore.isAdmin"
                    command="admin"
                    data-testid="menu-admin"
                  >
                    <LayoutDashboard :size="15" class="dropdown-icon" aria-hidden="true" />
                    管理后台
                  </el-dropdown-item>
                  <el-dropdown-item divided command="logout" data-testid="menu-logout">
                    <LogOut :size="15" class="dropdown-icon" aria-hidden="true" />
                    退出登录
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </template>
          <template v-else>
            <RouterLink to="/login" class="auth-link" data-testid="header-login-link">
              <UserIcon :size="17" aria-hidden="true" />
              登录
            </RouterLink>
            <RouterLink to="/register" class="register-btn" data-testid="header-register-link">
              免费注册
            </RouterLink>
          </template>
        </div>

        <div class="mobile-actions">
          <RouterLink to="/cart" class="mobile-icon-btn" aria-label="购物车">
            <el-badge :value="cartStore.totalQuantity" :max="99" :hidden="!cartBadgeVisible">
              <ShoppingCart :size="21" aria-hidden="true" />
            </el-badge>
          </RouterLink>
          <button
            type="button"
            class="mobile-icon-btn"
            aria-label="打开导航菜单"
            data-testid="mobile-menu-button"
            @click="drawerOpen = true"
          >
            <Menu :size="22" aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>

    <main class="site-main">
      <router-view />
    </main>

    <footer class="site-footer">
      <div class="footer-inner">
        <div class="footer-brand">
          <BrandLogo />
          <p class="footer-desc">轻量级电商商城，商品浏览、购物车下单与订单管理一站式完成。</p>
        </div>
        <div class="footer-links">
          <div class="footer-col">
            <h4>商城导航</h4>
            <RouterLink to="/">首页</RouterLink>
            <RouterLink to="/products">全部商品</RouterLink>
            <RouterLink to="/cart">购物车</RouterLink>
          </div>
          <div class="footer-col">
            <h4>账户服务</h4>
            <RouterLink to="/orders">我的订单</RouterLink>
            <RouterLink v-if="!authStore.isAuthenticated" to="/login">用户登录</RouterLink>
            <RouterLink v-if="!authStore.isAuthenticated" to="/register">用户注册</RouterLink>
            <RouterLink v-if="authStore.isAdmin" to="/admin">管理后台</RouterLink>
          </div>
        </div>
      </div>
      <div class="footer-bottom">ShopFlow · Vue 3 + FastAPI 全栈电商示例项目</div>
    </footer>

    <!-- 移动端导航抽屉 -->
    <el-drawer v-model="drawerOpen" direction="ltr" size="290px" :with-header="false">
      <div class="drawer-inner">
        <div class="drawer-top">
          <BrandLogo />
          <button type="button" class="drawer-close" aria-label="关闭菜单" @click="drawerOpen = false">
            <X :size="20" aria-hidden="true" />
          </button>
        </div>
        <form class="drawer-search" role="search" @submit.prevent="submitSearch">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索商品名称…"
            maxlength="50"
            clearable
            aria-label="搜索商品"
          />
          <el-button type="primary" native-type="submit">搜索</el-button>
        </form>
        <nav class="drawer-nav" aria-label="移动端导航">
          <RouterLink to="/" class="drawer-link">首页</RouterLink>
          <RouterLink to="/products" class="drawer-link">全部商品</RouterLink>
          <RouterLink to="/cart" class="drawer-link">购物车</RouterLink>
          <RouterLink to="/orders" class="drawer-link">我的订单</RouterLink>
          <RouterLink v-if="authStore.isAdmin" to="/admin" class="drawer-link">管理后台</RouterLink>
        </nav>
        <div class="drawer-account">
          <template v-if="authStore.isAuthenticated">
            <div class="drawer-user">
              <span class="avatar" aria-hidden="true">{{ avatarText }}</span>
              <div>
                <div class="drawer-user-name">{{ authStore.displayName }}</div>
                <div class="drawer-user-email">{{ authStore.user?.email }}</div>
              </div>
            </div>
            <el-button plain @click="handleLogout">退出登录</el-button>
          </template>
          <template v-else>
            <RouterLink to="/login" class="drawer-auth-btn primary">登录</RouterLink>
            <RouterLink to="/register" class="drawer-auth-btn">注册新账号</RouterLink>
          </template>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.site-shell {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.site-header {
  position: sticky;
  top: 0;
  z-index: 100;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--color-border);
}

.header-inner {
  display: flex;
  align-items: center;
  gap: 20px;
  max-width: var(--container-width);
  height: 64px;
  margin: 0 auto;
  padding: 0 24px;
}

.desktop-nav {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.nav-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 11px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-secondary);
  transition:
    color 0.15s ease,
    background 0.15s ease;
  white-space: nowrap;
}

.nav-link:hover {
  color: var(--color-text);
  background: var(--color-bg);
}

.nav-link.active {
  color: var(--color-primary-dark);
  background: var(--color-primary-soft);
  font-weight: 600;
}

.admin-link {
  color: var(--color-warning);
}

.header-search {
  display: flex;
  align-items: center;
  flex: 1;
  max-width: 340px;
  margin-left: auto;
  gap: 6px;
}

.header-search :deep(.el-input) {
  flex: 1;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.icon-action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 10px;
  border-radius: 8px;
  color: var(--color-text);
  font-size: 14px;
  font-weight: 500;
  transition: background 0.15s ease;
}

.icon-action:hover {
  background: var(--color-bg);
}

.user-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px 4px 4px;
  border: 1px solid var(--color-border);
  border-radius: 999px;
  background: var(--color-surface);
  cursor: pointer;
  color: var(--color-text);
  font-size: 13.5px;
  font-weight: 600;
  max-width: 220px;
}

.user-trigger:hover {
  border-color: var(--color-border-strong);
}

.avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--color-primary);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}

.user-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dropdown-email {
  font-size: 12px;
  color: var(--color-text-muted);
  cursor: default;
}

.dropdown-icon {
  margin-right: 8px;
}

.auth-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 10px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text);
}

.auth-link:hover {
  color: var(--color-primary);
}

.register-btn {
  padding: 7px 14px;
  border-radius: 8px;
  background: var(--color-primary);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  transition: background 0.15s ease;
  white-space: nowrap;
}

.register-btn:hover {
  background: var(--color-primary-dark);
}

.mobile-actions {
  display: none;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}

.mobile-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--color-text);
  cursor: pointer;
}

.mobile-icon-btn:hover {
  background: var(--color-bg);
}

.site-main {
  flex: 1;
}

.site-footer {
  border-top: 1px solid var(--color-border);
  background: var(--color-surface);
  margin-top: 16px;
}

.footer-inner {
  display: flex;
  justify-content: space-between;
  gap: 32px;
  max-width: var(--container-width);
  margin: 0 auto;
  padding: 32px 24px 24px;
  flex-wrap: wrap;
}

.footer-brand {
  max-width: 340px;
}

.footer-desc {
  margin-top: 12px;
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.footer-links {
  display: flex;
  gap: 64px;
}

.footer-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
  color: var(--color-text-secondary);
}

.footer-col h4 {
  font-size: 13px;
  font-weight: 700;
  color: var(--color-text);
  margin-bottom: 4px;
}

.footer-col a:hover {
  color: var(--color-primary);
}

.footer-bottom {
  text-align: center;
  padding: 14px 24px;
  border-top: 1px solid var(--color-border);
  font-size: 12px;
  color: var(--color-text-muted);
}

.drawer-inner {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 4px 4px 16px;
}

.drawer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.drawer-close {
  border: none;
  background: transparent;
  padding: 6px;
  cursor: pointer;
  color: var(--color-text-secondary);
  border-radius: 8px;
}

.drawer-search {
  display: flex;
  gap: 8px;
}

.drawer-search :deep(.el-input) {
  flex: 1;
}

.drawer-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.drawer-link {
  padding: 11px 12px;
  border-radius: 9px;
  font-size: 15px;
  font-weight: 500;
  color: var(--color-text);
}

.drawer-link.router-link-active {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
  font-weight: 600;
}

.drawer-account {
  margin-top: auto;
  padding-top: 16px;
  border-top: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.drawer-user {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 4px;
}

.drawer-user-name {
  font-weight: 700;
  font-size: 14px;
}

.drawer-user-email {
  font-size: 12px;
  color: var(--color-text-secondary);
  word-break: break-all;
}

.drawer-auth-btn {
  display: block;
  text-align: center;
  padding: 10px 12px;
  border-radius: 9px;
  border: 1px solid var(--color-border);
  font-weight: 600;
  font-size: 14px;
}

.drawer-auth-btn.primary {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}

@media (max-width: 1060px) {
  .header-search {
    max-width: 240px;
  }

  .action-label {
    display: none;
  }
}

@media (max-width: 900px) {
  .desktop-nav,
  .header-search,
  .header-actions {
    display: none;
  }

  .mobile-actions {
    display: flex;
  }

  .header-inner {
    padding: 0 16px;
  }
}

@media (max-width: 560px) {
  .footer-links {
    gap: 40px;
  }
}
</style>
