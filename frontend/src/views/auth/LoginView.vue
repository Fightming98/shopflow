<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowRight, Lock, Mail } from 'lucide-vue-next'
import BrandLogo from '@/components/common/BrandLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { showApiError } from '@/utils/error'
import { isValidEmail, sanitizeRedirectPath } from '@/utils/validators'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartStore = useCartStore()

interface LoginForm {
  email: string
  password: string
}

const prefillEmail = typeof route.query.email === 'string' ? route.query.email : ''
const justRegistered = route.query.registered === '1'

const formRef = ref<FormInstance>()
const form = reactive<LoginForm>({ email: prefillEmail, password: '' })

const rules: FormRules<LoginForm> = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidEmail(String(value).trim())) {
          callback(new Error('请输入合法的邮箱地址'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        const text = String(value)
        if (text.length < 1 || text.length > 64) {
          callback(new Error('密码长度需为 1–64 位'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

async function handleSubmit(): Promise<void> {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  try {
    await authStore.login({
      email: form.email.trim().toLowerCase(),
      password: form.password,
    })
    // 登录成功后同步购物车，用于导航栏角标与后续结算
    void cartStore.fetchCart().catch(() => undefined)
    ElMessage.success(`欢迎回来，${authStore.displayName}`)
    const rawRedirect = sanitizeRedirectPath(route.query.redirect, '/')
    // 登录/注册页不作为登录后的回跳目标，避免死循环
    const target =
      rawRedirect.startsWith('/login') || rawRedirect.startsWith('/register') ? '/' : rawRedirect
    await router.replace(target)
  } catch (error) {
    showApiError(error, '登录失败，请检查邮箱和密码')
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card content-card">
      <div class="auth-brand">
        <BrandLogo />
      </div>
      <h1 class="auth-title">欢迎回来</h1>
      <p class="auth-subtitle">登录你的 ShopFlow 账号，继续购物与管理订单</p>

      <el-alert
        v-if="justRegistered"
        class="auth-alert"
        type="success"
        :closable="false"
        title="注册成功，请使用新账号登录"
        show-icon
      />

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        size="large"
        @submit.prevent="handleSubmit"
      >
        <el-form-item label="邮箱" prop="email">
          <el-input
            v-model="form.email"
            placeholder="请输入邮箱，如 user@example.com"
            autocomplete="email"
            clearable
            data-testid="login-email-input"
          >
            <template #prefix>
              <Mail :size="16" aria-hidden="true" />
            </template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
            show-password
            data-testid="login-password-input"
            @keyup.enter="handleSubmit"
          >
            <template #prefix>
              <Lock :size="16" aria-hidden="true" />
            </template>
          </el-input>
        </el-form-item>
        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          native-type="submit"
          :loading="authStore.loading"
          data-testid="login-submit-button"
        >
          {{ authStore.loading ? '登录中…' : '登录' }}
          <ArrowRight v-if="!authStore.loading" :size="16" class="btn-icon" aria-hidden="true" />
        </el-button>
      </el-form>

      <p class="auth-footer">
        还没有账号？
        <RouterLink
          :to="{ name: 'register', query: route.query.redirect ? { redirect: route.query.redirect } : {} }"
          class="link-primary"
          data-testid="login-register-link"
        >
          立即注册
        </RouterLink>
      </p>
      <p class="auth-note">登录后 access token 仅在当前浏览器会话中保存，过期后需重新登录。</p>
    </div>
  </div>
</template>

<style scoped>
.auth-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: calc(100vh - 64px - 240px);
  padding: 40px 16px 56px;
}

.auth-card {
  width: 100%;
  max-width: 440px;
  padding: 34px 32px 28px;
}

.auth-brand {
  margin-bottom: 22px;
}

.auth-title {
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.auth-subtitle {
  margin-top: 6px;
  margin-bottom: 22px;
  font-size: 13.5px;
  color: var(--color-text-secondary);
}

.auth-alert {
  margin-bottom: 18px;
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
}

.btn-icon {
  margin-left: 6px;
}

.auth-footer {
  margin-top: 20px;
  text-align: center;
  font-size: 13.5px;
  color: var(--color-text-secondary);
}

.auth-note {
  margin-top: 14px;
  text-align: center;
  font-size: 11.5px;
  color: var(--color-text-muted);
  line-height: 1.6;
}

@media (max-width: 480px) {
  .auth-card {
    padding: 26px 20px 22px;
  }
}
</style>
