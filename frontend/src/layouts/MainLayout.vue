<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'

import { useAuth } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const { state, isAdmin, clearSession, fetchMe } = useAuth()

const mobileOpen = ref(false)

const navItems = [
  { path: '/dashboard', label: '工作台总览', icon: 'DataAnalysis' },
  { path: '/datasets', label: '数据集管理', icon: 'FolderOpened' },
  { path: '/experiments', label: '视觉实验', icon: 'VideoPlay' },
  { path: '/camera', label: '实时相机', icon: 'VideoCamera' },
  { path: '/users', label: '用户管理', icon: 'UserFilled', admin: true },
]

const visibleNav = computed(() =>
  navItems.filter((item) => !item.admin || isAdmin.value),
)

const pageTitle = computed(() => route.meta.title || 'RoboVision')

const userInitial = computed(() =>
  (state.user?.display_name || state.user?.username || 'R')
    .slice(0, 1)
    .toUpperCase(),
)

function isActive(path) {
  if (path === '/experiments') {
    return route.path === path || route.path.startsWith('/experiments/')
  }
  return route.path === path
}

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定退出当前账号吗？', '退出登录', {
      confirmButtonText: '退出登录',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  clearSession()
  router.push('/login')
}

function handleUserCommand(command) {
  if (command === 'logout') {
    handleLogout()
  }
}

onMounted(() => {
  fetchMe()
})

watch(
  () => route.fullPath,
  () => {
    mobileOpen.value = false
  },
)
</script>

<template>
  <div class="app-shell">
    <div
      v-if="mobileOpen"
      class="sidebar-overlay"
      @click="mobileOpen = false"
    />
    <aside class="sidebar" :class="{ open: mobileOpen }">
      <router-link to="/dashboard" class="brand">
        <span class="brand-mark">
          <svg viewBox="0 0 48 48" aria-hidden="true">
            <circle
              cx="24"
              cy="24"
              r="19"
              fill="none"
              stroke="rgba(255,255,255,.25)"
              stroke-width="1.5"
            />
            <path
              d="M7 24c5.2-8 11.2-12 17-12s11.8 4 17 12c-5.2 8-11.2 12-17 12S12.2 32 7 24Z"
              fill="none"
              stroke="#fff"
              stroke-width="2.2"
              stroke-linejoin="round"
            />
            <circle cx="24" cy="24" r="6.2" fill="#22d3ee" />
            <circle cx="26" cy="22" r="1.8" fill="#0b1220" opacity=".65" />
          </svg>
        </span>
        <span class="brand-copy">
          <strong>RoboVision</strong>
          <small>视觉感知实验平台</small>
        </span>
      </router-link>

      <div class="sidebar-label">工作空间</div>
      <nav class="nav-list" aria-label="主导航">
        <router-link
          v-for="item in visibleNav"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isActive(item.path) }"
        >
          <el-icon :size="19"><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <div class="version-pill">
          <span class="version-dot" />
          V1.2 · 视觉实验平台
        </div>
        <p>从检测到跟踪，让机器人看懂世界。</p>
      </div>
    </aside>

    <div class="app-main">
      <header class="topbar">
        <div class="topbar-left">
          <button
            class="mobile-menu-button"
            type="button"
            aria-label="打开导航"
            @click="mobileOpen = !mobileOpen"
          >
            <el-icon :size="21"><Menu /></el-icon>
          </button>
          <div>
            <div class="eyebrow">ROBOVISION WORKSPACE</div>
            <h1>{{ pageTitle }}</h1>
          </div>
        </div>

        <div class="topbar-right">
          <div class="user-chip">
            <div class="user-avatar">{{ userInitial }}</div>
            <div class="user-copy">
              <span>{{ state.user?.display_name || state.user?.username || '用户' }}</span>
              <small>{{ state.user?.role === 'admin' ? '管理员' : '普通用户' }}</small>
            </div>
          </div>
          <el-dropdown trigger="click" @command="handleUserCommand">
            <button class="icon-button" type="button" aria-label="账号菜单">
              <el-icon :size="18"><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>
                  {{ state.user?.username }}
                </el-dropdown-item>
                <el-dropdown-item divided command="logout">
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="content">
        <router-view v-slot="{ Component }">
          <transition name="page-fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>
