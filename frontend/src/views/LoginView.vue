<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'

import AuthShell from '@/components/AuthShell.vue'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const { login } = useAuth()

const formRef = ref(null)
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function fillDemo(kind) {
  if (kind === 'admin') {
    form.username = 'admin'
    form.password = 'Admin@12345'
  } else {
    form.username = 'demo'
    form.password = 'Demo@12345'
  }
}

async function handleSubmit() {
  if (!formRef.value) {
    return
  }
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  loading.value = true
  try {
    await login({
      username: form.username.trim(),
      password: form.password,
    })
    ElMessage.success('登录成功，欢迎回到 RoboVision')
    const redirect = route.query.redirect
    const target =
      typeof redirect === 'string' &&
      redirect.startsWith('/') &&
      !redirect.startsWith('//')
        ? redirect
        : '/dashboard'
    await router.replace(target)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '登录失败，请检查用户名和密码'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthShell>
    <div class="auth-card">
      <div class="auth-heading">
        <span class="auth-eyebrow">WELCOME BACK</span>
        <h2>登录 RoboVision</h2>
        <p>使用你的账号进入视觉实验工作台。</p>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        size="large"
        @submit.prevent="handleSubmit"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model.trim="form.username"
            placeholder="请输入用户名"
            autocomplete="username"
            :prefix-icon="User"
          />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
            show-password
            :prefix-icon="Lock"
            @keyup.enter="handleSubmit"
          />
        </el-form-item>
        <el-button
          class="auth-submit"
          type="primary"
          size="large"
          :loading="loading"
          @click="handleSubmit"
        >
          登录
        </el-button>
      </el-form>

      <div class="auth-divider"><span>还没有账号？</span></div>
      <div class="auth-switch">
        <el-button text type="primary" @click="router.push('/register')">
          创建新的 RoboVision 账号
        </el-button>
      </div>

      <div class="demo-box">
        <div class="demo-box-title">演示账号 · 点击即可填入</div>
        <div class="demo-accounts">
          <button type="button" class="demo-account" @click="fillDemo('admin')">
            <strong>管理员</strong>
            <span>admin / Admin@12345</span>
          </button>
          <button type="button" class="demo-account" @click="fillDemo('demo')">
            <strong>普通用户</strong>
            <span>demo / Demo@12345</span>
          </button>
        </div>
      </div>
    </div>
  </AuthShell>
</template>

