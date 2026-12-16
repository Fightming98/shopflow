<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Lock, Mail, User } from 'lucide-vue-next'
import BrandLogo from '@/components/common/BrandLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { showApiError } from '@/utils/error'
import { isValidEmail, isValidNickname, isValidPassword } from '@/utils/validators'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

interface RegisterForm {
  email: string
  nickname: string
  password: string
  confirmPassword: string
}

const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive<RegisterForm>({
  email: '',
  nickname: '',
  password: '',
  confirmPassword: '',
})

const rules: FormRules<RegisterForm> = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidEmail(String(value).trim())) {
          callback(new Error('请输入合法邮箱地址（最多 255 个字符）'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  nickname: [
    { required: true, message: '请输入昵称', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidNickname(String(value))) {
          callback(new Error('昵称需为 1–50 个字符，且不能全为空格'))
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
        if (!isValidPassword(String(value))) {
          callback(new Error('密码需为 8–64 位，且至少包含一个字母和一个数字'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (String(value) !== form.password) {
          callback(new Error('两次输入的密码不一致'))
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

  submitting.value = true
  try {
    // 注册请求不包含 role 字段，账号角色完全由后端固定为 user
    const email = form.email.trim().toLowerCase()
    await authStore.register({
      email,
      password: form.password,
      nickname: form.nickname.trim(),
    })
    ElMessage.success('注册成功，请登录')
    await router.replace({
      name: 'login',
      query: {
        email,
        registered: '1',
        ...(typeof route.query.redirect === 'string' ? { redirect: route.query.redirect } : {}),
      },
    })
  } catch (error) {
    showApiError(error, '注册失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card content-card">
      <div class="auth-brand">
        <BrandLogo />
      </div>
      <h1 class="auth-title">创建账号</h1>
      <p class="auth-subtitle">注册普通用户账号，即可浏览商品、加入购物车并下单</p>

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
            maxlength="255"
            autocomplete="email"
            clearable
            data-testid="register-email-input"
          >
            <template #prefix>
              <Mail :size="16" aria-hidden="true" />
            </template>
          </el-input>
        </el-form-item>
        <el-form-item label="昵称" prop="nickname">
          <el-input
            v-model="form.nickname"
            placeholder="请输入昵称（1–50 个字符）"
            maxlength="50"
            autocomplete="nickname"
            clearable
            data-testid="register-nickname-input"
          >
            <template #prefix>
              <User :size="16" aria-hidden="true" />
            </template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="8–64 位，至少包含一个字母和一个数字"
            maxlength="64"
            autocomplete="new-password"
            show-password
            data-testid="register-password-input"
          >
            <template #prefix>
              <Lock :size="16" aria-hidden="true" />
            </template>
          </el-input>
        </el-form-item>
        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            placeholder="请再次输入密码"
            maxlength="64"
            autocomplete="new-password"
            show-password
            data-testid="register-confirm-password-input"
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
          :loading="submitting"
          data-testid="register-submit-button"
        >
          {{ submitting ? '注册中…' : '注册账号' }}
        </el-button>
      </el-form>

      <p class="auth-footer">
        已有账号？
        <RouterLink to="/login" class="link-primary" data-testid="register-login-link">
          直接登录
        </RouterLink>
      </p>
      <p class="auth-note">管理员账号由后端命令行脚本创建，注册入口仅创建普通用户。</p>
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

.submit-btn {
  width: 100%;
  margin-top: 6px;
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
