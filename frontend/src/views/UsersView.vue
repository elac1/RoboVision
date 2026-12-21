<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  EditPen,
  Search,
  UserFilled,
} from '@element-plus/icons-vue'

import { userApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const { state, fetchMe } = useAuth()

const loading = ref(false)
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const loadError = ref('')

const editVisible = ref(false)
const editFormRef = ref(null)
const editSubmitting = ref(false)
const editingUser = ref(null)
const editForm = reactive({
  display_name: '',
  role: 'user',
  is_active: true,
})
const editRules = {
  display_name: [
    { required: true, message: '请输入显示名称', trigger: 'blur' },
    { max: 100, message: '显示名称不能超过 100 个字符', trigger: 'blur' },
  ],
}

const editingSelf = computed(
  () => editingUser.value?.id === state.user?.id,
)

const adminCount = computed(
  () => items.value.filter((user) => user.role === 'admin').length,
)

async function fetchUsers(silent = false) {
  if (!silent) {
    loading.value = true
  }
  try {
    const { data } = await userApi.list({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value.trim() || undefined,
    })
    items.value = data.items
    total.value = data.total
    loadError.value = ''
  } catch (error) {
    if (!silent) {
      loadError.value = getErrorMessage(error, '加载用户列表失败')
    }
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

function handleSearch() {
  page.value = 1
  fetchUsers()
}

function handleReset() {
  keyword.value = ''
  page.value = 1
  fetchUsers()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  fetchUsers()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  fetchUsers()
}

function isSelf(user) {
  return user.id === state.user?.id
}

function avatarText(user) {
  const source = user.display_name || user.username || '?'
  return source.trim().charAt(0).toUpperCase()
}

function roleLabel(role) {
  return role === 'admin' ? '管理员' : '普通用户'
}

async function openEdit(user) {
  editingUser.value = user
  editForm.display_name = user.display_name
  editForm.role = user.role
  editForm.is_active = user.is_active
  editVisible.value = true
  await nextTick()
  editFormRef.value?.clearValidate()
}

async function submitEdit() {
  if (!editFormRef.value || !editingUser.value) {
    return
  }
  try {
    await editFormRef.value.validate()
  } catch {
    return
  }
  editSubmitting.value = true
  try {
    const target = editingUser.value
    const payload = {
      display_name: editForm.display_name.trim(),
      role: editingSelf.value ? target.role : editForm.role,
      is_active: editingSelf.value ? target.is_active : editForm.is_active,
    }
    const { data } = await userApi.update(target.id, payload)
    const index = items.value.findIndex((user) => user.id === data.id)
    if (index !== -1) {
      items.value[index] = data
    }
    if (data.id === state.user?.id) {
      await fetchMe()
    }
    editVisible.value = false
    ElMessage.success('用户信息已更新')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新用户信息失败'))
  } finally {
    editSubmitting.value = false
  }
}

onMounted(fetchUsers)
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <h2>用户管理</h2>
        <p class="page-subtitle">
          查看平台注册用户，调整显示名称、角色与账号状态。被禁用的账号将无法登录。
        </p>
      </div>
    </div>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="当前登录账号不能禁用或降级；如需修改自己的显示名称，可以在下方编辑。"
    />

    <section class="surface-card">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="search-input"
          placeholder="搜索用户名或显示名称"
          clearable
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" plain @click="handleSearch">
          搜索
        </el-button>
        <el-button text @click="handleReset">重置</el-button>
        <div class="toolbar-spacer" />
        <span class="summary-chip">
          <el-icon><UserFilled /></el-icon>
          共 {{ total }} 位用户 · 当前页 {{ adminCount }} 位管理员
        </span>
      </div>

      <div class="table-wrap">
        <el-table v-loading="loading" :data="items" row-key="id">
          <el-table-column label="用户" min-width="250">
            <template #default="{ row }">
              <div class="user-cell">
                <span
                  class="user-avatar"
                  :class="{ admin: row.role === 'admin' }"
                >
                  {{ avatarText(row) }}
                </span>
                <div class="user-copy">
                  <div class="user-name-line">
                    <strong>{{ row.display_name }}</strong>
                    <span v-if="isSelf(row)" class="self-badge">
                      当前账号
                    </span>
                  </div>
                  <small>@{{ row.username }}</small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="角色" width="130">
            <template #default="{ row }">
              <el-tag
                :type="row.role === 'admin' ? 'warning' : 'info'"
                effect="light"
                size="small"
                round
              >
                {{ roleLabel(row.role) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="账号状态" width="125">
            <template #default="{ row }">
              <span
                class="status-badge"
                :class="row.is_active ? 'active' : 'inactive'"
              >
                <i />
                {{ row.is_active ? '正常' : '已禁用' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="注册时间" width="175">
            <template #default="{ row }">
              <span class="muted">{{ formatDateTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="110" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEdit(row)">
                <el-icon><EditPen /></el-icon>
                编辑
              </el-button>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty-state">
              <strong>{{ loadError ? '加载失败' : '没有找到用户' }}</strong>
              <p>
                {{
                  loadError
                    ? loadError
                    : '尝试修改搜索关键字，或等待新用户注册。'
                }}
              </p>
              <el-button
                v-if="loadError"
                type="primary"
                plain
                @click="fetchUsers()"
              >
                重新加载
              </el-button>
            </div>
          </template>
        </el-table>
      </div>

      <div v-if="total > 0" class="pager">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </section>

    <el-dialog
      v-model="editVisible"
      title="编辑用户"
      width="520px"
      :close-on-click-modal="false"
    >
      <div v-if="editingUser" class="editing-user">
        <span
          class="user-avatar"
          :class="{ admin: editingUser.role === 'admin' }"
        >
          {{ avatarText(editingUser) }}
        </span>
        <div>
          <strong>{{ editingUser.display_name }}</strong>
          <small>@{{ editingUser.username }}</small>
        </div>
      </div>
      <el-form
        ref="editFormRef"
        :model="editForm"
        :rules="editRules"
        label-position="top"
      >
        <el-form-item label="显示名称" prop="display_name">
          <el-input
            v-model="editForm.display_name"
            maxlength="100"
            show-word-limit
            placeholder="用于界面展示的名称"
          />
        </el-form-item>
        <el-form-item label="角色">
          <el-radio-group
            v-model="editForm.role"
            :disabled="editingSelf"
          >
            <el-radio value="user">普通用户</el-radio>
            <el-radio value="admin">管理员</el-radio>
          </el-radio-group>
          <div class="form-hint">
            管理员可以管理用户，并操作全部数据集与实验。
          </div>
        </el-form-item>
        <el-form-item label="账号状态">
          <el-switch
            v-model="editForm.is_active"
            :disabled="editingSelf"
            active-text="正常"
            inactive-text="禁用"
          />
          <div class="form-hint">
            {{
              editingSelf
                ? '当前登录账号不能禁用或降级。'
                : '禁用后该用户将无法登录，但历史数据会保留。'
            }}
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="editSubmitting" @click="editVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="editSubmitting"
          @click="submitEdit"
        >
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.summary-chip {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 6px 10px;
  font-size: 11px;
  color: #475569;
  background: #f8fafc;
  border: 1px solid var(--border);
  border-radius: 999px;
}

.user-cell {
  display: flex;
  gap: 11px;
  align-items: center;
  min-width: 0;
}

.user-avatar {
  display: grid;
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  font-size: 14px;
  font-weight: 700;
  color: #0369a1;
  place-items: center;
  background: linear-gradient(145deg, #e0f2fe, #bae6fd);
  border-radius: 12px;
}

.user-avatar.admin {
  color: #92400e;
  background: linear-gradient(145deg, #fef3c7, #fde68a);
}

.user-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.user-copy small {
  font-size: 11px;
  color: var(--muted-light);
}

.user-name-line {
  display: flex;
  gap: 7px;
  align-items: center;
  min-width: 0;
}

.user-name-line strong {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.self-badge {
  flex: 0 0 auto;
  padding: 1px 6px;
  font-size: 10px;
  font-weight: 600;
  color: #0369a1;
  background: #e0f2fe;
  border-radius: 999px;
}

.status-badge {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 4px 9px;
  font-size: 11px;
  font-weight: 600;
  border-radius: 999px;
}

.status-badge i {
  width: 6px;
  height: 6px;
  background: currentColor;
  border-radius: 50%;
}

.status-badge.active {
  color: #047857;
  background: #d1fae5;
}

.status-badge.inactive {
  color: #b91c1c;
  background: #fee2e2;
}

.editing-user {
  display: flex;
  gap: 11px;
  align-items: center;
  padding: 0 0 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--border-soft);
}

.editing-user > div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.editing-user strong {
  font-size: 13px;
  color: var(--text);
}

.editing-user small {
  font-size: 11px;
  color: var(--muted);
}

.form-hint {
  width: 100%;
  margin-top: 4px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--muted-light);
}

@media (max-width: 720px) {
  .summary-chip {
    width: 100%;
    justify-content: center;
  }
}
</style>

