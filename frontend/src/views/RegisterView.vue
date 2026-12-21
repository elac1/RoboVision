<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'

import AuthShell from '@/components/AuthShell.vue'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'

const router = useRouter()
const { register } = useAuth()

const formRef = ref(null)
const loading = ref(false)
const form = reactive({
  username: '',
  display_name: '',
  password: '',
  confirm_password: '',
})

function validatePasswordBytes(_rule, value, callback) {
  if (new TextEncoder().encode(value || '').length > 72) {
    callback(new Error('密码不能超过 72 字节'))
  } else {
    callback()
  }
}

function validateConfirm(_rule, value, callback) {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    {
      pattern: /^[A-Za-z0-9_]{3,50}$/,
      message: '用户名需为 3-50 位字母、数字或下划线',
      trigger: 'blur',
    },
  ],
  display_name: [
    { required: true, message: '请输入显示名称', trigger: 'blur' },
    { max: 100, message: '显示名称不能超过 100 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 72, message: '密码需为 8-72 位字符', trigger: 'blur' },
    { validator: validatePasswordBytes, trigger: 'blur' },
  ],
  confirm_password: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' },
  ],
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
    await register({
      username: form.username.trim().toLowerCase(),
      display_name: form.display_name.trim(),
      password: form.password,
    })
    ElMessage.success('注册成功，已自动登录')
    await router.replace('/dashboard')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '注册失败，请稍后重试'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthShell>
    <div class="auth-card">
      <div class="auth-heading">
        <span class="auth-eyebrow">JOIN ROBOVISION</span>
        <h2>创建账号</h2>
        <p>注册后即可上传数据集、运行视觉实验并保存实验记录。</p>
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
            placeholder="字母、数字或下划线，3-50 位"
            autocomplete="username"
            :prefix-icon="User"
          />
        </el-form-item>
        <el-form-item label="显示名称" prop="display_name">
          <el-input
            v-model.trim="form.display_name"
            placeholder="例如：张三"
            autocomplete="name"
            :prefix-icon="User"
          />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="至少 8 位字符"
            autocomplete="new-password"
            show-password
            :prefix-icon="Lock"
          />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirm_password">
          <el-input
            v-model="form.confirm_password"
            type="password"
            placeholder="请再次输入密码"
            autocomplete="new-password"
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
          注册并进入工作台
        </el-button>
      </el-form>

      <div class="auth-divider"><span>已经有账号？</span></div>
      <div class="auth-switch">
        <el-button text type="primary" @click="router.push('/login')">
          返回登录
        </el-button>
      </div>
    </div>
  </AuthShell>
</template>

