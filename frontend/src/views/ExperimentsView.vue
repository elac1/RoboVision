<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  CircleCheckFilled,
  Plus,
  Search,
  VideoPlay,
} from '@element-plus/icons-vue'

import StatusTag from '@/components/StatusTag.vue'
import { datasetApi, experimentApi, systemApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'
import {
  ALGORITHM_OPTIONS,
  algorithmLabel,
  formatDateTime,
  formatDuration,
  formatNumber,
} from '@/utils/format'

const route = useRoute()
const router = useRouter()
const { state } = useAuth()

const loading = ref(false)
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const statusFilter = ref('')
const algorithmFilter = ref('')
const datasetFilter = ref(null)
const onlyMine = ref(false)
const datasets = ref([])
const maxFramesLimit = ref(300)

const createVisible = ref(false)
const createFormRef = ref(null)
const creatingMode = ref('')
const createForm = reactive({
  name: '',
  dataset_id: null,
  algorithm: 'yolo_bytetrack',
  confidence: 0.25,
  iou: 0.45,
  max_frames: maxFramesLimit.value,
  note: '',
})

const createRules = {
  name: [
    { required: true, message: '请输入实验名称', trigger: 'blur' },
    { max: 150, message: '名称不能超过 150 个字符', trigger: 'blur' },
  ],
  dataset_id: [
    { required: true, message: '请选择数据集', trigger: 'change' },
  ],
  note: [
    { max: 500, message: '备注不能超过 500 个字符', trigger: 'blur' },
  ],
}

const runningId = ref(null)
let pollTimer = null
let fetchSequence = 0
let activeRequests = 0
let visibleRequests = 0

const statusOptions = [
  { value: 'pending', label: '待执行' },
  { value: 'running', label: '运行中' },
  { value: 'completed', label: '已完成' },
  { value: 'failed', label: '失败' },
]

const hasRunning = computed(() =>
  items.value.some((item) => item.status === 'running'),
)

const selectedDataset = computed(() =>
  datasets.value.find((dataset) => dataset.id === createForm.dataset_id),
)

const framePlanHint = computed(() => {
  const dataset = selectedDataset.value
  if (!dataset || !dataset.frame_count || !dataset.duration_ms) {
    return ''
  }
  const planned = Math.min(
    createForm.max_frames || dataset.frame_count,
    dataset.frame_count,
  )
  const totalSeconds = dataset.duration_ms / 1000
  const plannedMs = dataset.duration_ms * (planned / dataset.frame_count)
  if (planned >= dataset.frame_count) {
    return `将处理全部 ${dataset.frame_count} 帧，结果视频约 ${formatDuration(plannedMs)}。`
  }
  const percent = Math.round((planned / dataset.frame_count) * 100)
  return `将处理前 ${planned} 帧（占原视频 ${percent}%），结果视频约 ${formatDuration(plannedMs)}，原视频约 ${formatDuration(dataset.duration_ms)}。`
})

function canOperate(row) {
  return state.user?.role === 'admin' || row.created_by === state.user?.id
}

function canRun(row) {
  return (
    canOperate(row) &&
    (row.status === 'pending' || row.status === 'failed')
  )
}

function canDelete(row) {
  return canOperate(row) && row.status !== 'running'
}

async function fetchDatasets() {
  try {
    const { data } = await datasetApi.list({ page: 1, page_size: 100 })
    datasets.value = data.items
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载数据集列表失败'))
  }
}

async function fetchConfig() {
  try {
    const { data } = await systemApi.config()
    const value = Number(data.max_process_frames)
    if (Number.isInteger(value) && value > 0) {
      maxFramesLimit.value = value
      if (createForm.max_frames > value) {
        createForm.max_frames = value
      }
    }
  } catch {
    // 配置接口不可用时保留默认上限，避免阻断主流程
  }
}

function syncPolling() {
  if (hasRunning.value && !pollTimer) {
    pollTimer = window.setInterval(() => fetchData(true), 3000)
  }
  if (!hasRunning.value && pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

async function fetchData(silent = false) {
  if (silent && activeRequests > 0) {
    return
  }
  const sequence = ++fetchSequence
  activeRequests += 1
  if (!silent) {
    visibleRequests += 1
    loading.value = true
  }
  try {
    const { data } = await experimentApi.list({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value || undefined,
      algorithm: algorithmFilter.value || undefined,
      dataset_id: datasetFilter.value || undefined,
      mine: onlyMine.value || undefined,
    })
    if (sequence !== fetchSequence) {
      return
    }
    items.value = data.items
    total.value = data.total
    syncPolling()
  } catch (error) {
    if (sequence !== fetchSequence) {
      return
    }
    if (!silent) {
      ElMessage.error(getErrorMessage(error, '加载实验列表失败'))
    }
  } finally {
    activeRequests = Math.max(0, activeRequests - 1)
    if (!silent) {
      visibleRequests = Math.max(0, visibleRequests - 1)
      loading.value = visibleRequests > 0
    }
  }
}

function handleSearch() {
  page.value = 1
  fetchData()
}

function handleReset() {
  keyword.value = ''
  statusFilter.value = ''
  algorithmFilter.value = ''
  datasetFilter.value = null
  onlyMine.value = false
  page.value = 1
  fetchData()
}

function handlePageChange(nextPage) {
  page.value = nextPage
  fetchData()
}

function handleSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  fetchData()
}

function resetCreateForm() {
  createForm.name = ''
  createForm.dataset_id = null
  createForm.algorithm = 'yolo_bytetrack'
  createForm.confidence = 0.25
  createForm.iou = 0.45
  createForm.max_frames = maxFramesLimit.value
  createForm.note = ''
}

async function openCreate(datasetId = null) {
  resetCreateForm()
  if (datasetId) {
    createForm.dataset_id = datasetId
  } else if (datasetFilter.value) {
    createForm.dataset_id = datasetFilter.value
  }
  createVisible.value = true
  await nextTick()
  createFormRef.value?.clearValidate()
}

async function submitCreate(runAfter) {
  if (!createFormRef.value) {
    return
  }
  try {
    await createFormRef.value.validate()
  } catch {
    return
  }
  creatingMode.value = runAfter ? 'run' : 'create'
  let created = null
  try {
    const { data } = await experimentApi.create({
      name: createForm.name.trim(),
      note: createForm.note.trim() || null,
      dataset_id: createForm.dataset_id,
      algorithm: createForm.algorithm,
      confidence: createForm.confidence,
      iou: createForm.iou,
      max_frames: createForm.max_frames,
    })
    created = data
    if (runAfter) {
      try {
        await experimentApi.run(created.id)
        ElMessage.success('实验已创建并开始运行')
      } catch (runError) {
        ElMessage.warning(
          `实验已创建，但启动运行失败：${getErrorMessage(runError)}`,
        )
      }
    } else {
      ElMessage.success('实验已创建，等待运行')
    }
    createVisible.value = false
    page.value = 1
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '创建实验失败'))
  } finally {
    creatingMode.value = ''
  }
}

async function runExperiment(row) {
  runningId.value = row.id
  try {
    await experimentApi.run(row.id)
    ElMessage.success(`实验“${row.name}”已开始运行`)
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '启动实验失败'))
  } finally {
    runningId.value = null
  }
}

async function removeExperiment(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除实验“${row.name}”吗？检测记录与结果视频也会一并删除。`,
      '删除实验',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }
  try {
    await experimentApi.remove(row.id)
    ElMessage.success('实验已删除')
    if (items.value.length === 1 && page.value > 1) {
      page.value -= 1
    }
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '删除实验失败'))
  }
}

function openDetail(row) {
  router.push(`/experiments/${row.id}`)
}

onMounted(async () => {
  await fetchConfig()
  await fetchDatasets()
  if (route.query.dataset_id) {
    const parsed = Number(route.query.dataset_id)
    if (Number.isInteger(parsed) && parsed > 0) {
      datasetFilter.value = parsed
    }
  }
  await fetchData()
  if (route.query.create === '1') {
    await openCreate(datasetFilter.value)
    await router.replace({ path: route.path })
  }
})

onBeforeUnmount(() => {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
})
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <h2>视觉实验</h2>
        <p class="page-subtitle">
          为视频数据集创建检测或跟踪实验，调整置信度、IoU 与帧数限制，
          并追踪每一次运行的状态与结果。
        </p>
      </div>
      <div class="page-actions">
        <el-button
          type="primary"
          :disabled="!datasets.length"
          @click="openCreate()"
        >
          <el-icon><Plus /></el-icon>
          新建实验
        </el-button>
      </div>
    </div>

    <section class="surface-card">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="search-input"
          placeholder="搜索实验名称"
          clearable
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-select
          v-model="statusFilter"
          placeholder="全部状态"
          clearable
          @change="handleSearch"
        >
          <el-option
            v-for="option in statusOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-select
          v-model="algorithmFilter"
          placeholder="全部算法"
          clearable
          @change="handleSearch"
        >
          <el-option
            v-for="option in ALGORITHM_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-select
          v-model="datasetFilter"
          placeholder="全部数据集"
          clearable
          filterable
          class="dataset-select"
          @change="handleSearch"
        >
          <el-option
            v-for="dataset in datasets"
            :key="dataset.id"
            :label="dataset.name"
            :value="dataset.id"
          />
        </el-select>
        <el-checkbox v-model="onlyMine" @change="handleSearch">
          只看我的
        </el-checkbox>
        <el-button text @click="handleReset">重置</el-button>
        <div class="toolbar-spacer" />
        <span class="muted total-hint">共 {{ total }} 个实验</span>
      </div>

      <div class="table-wrap">
        <el-table v-loading="loading" :data="items" row-key="id">
          <el-table-column label="实验" min-width="230">
            <template #default="{ row }">
              <div class="experiment-cell">
                <button
                  type="button"
                  class="experiment-link"
                  @click="openDetail(row)"
                >
                  {{ row.name }}
                </button>
                <small :title="row.note || ''">
                  {{ row.note || '暂无备注' }}
                </small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="算法" min-width="145">
            <template #default="{ row }">
              <span class="algorithm-chip">
                {{ algorithmLabel(row.algorithm) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="数据集" min-width="160">
            <template #default="{ row }">
              <span class="muted">{{ row.dataset_name || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="125">
            <template #default="{ row }">
              <div class="status-cell">
                <StatusTag :status="row.status" />
                <small v-if="row.status === 'running'">
                  {{ row.processed_frames }}/{{ row.max_frames }} 帧
                </small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="检测数" width="95" align="right">
            <template #default="{ row }">
              {{ formatNumber(row.detection_count) }}
            </template>
          </el-table-column>
          <el-table-column label="轨迹数" width="95" align="right">
            <template #default="{ row }">
              {{ formatNumber(row.track_count) }}
            </template>
          </el-table-column>
          <el-table-column label="耗时" width="105">
            <template #default="{ row }">
              <span class="muted">{{ formatDuration(row.elapsed_ms) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="165">
            <template #default="{ row }">
              <span class="muted">{{ formatDateTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="205" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openDetail(row)">
                查看
              </el-button>
              <el-button
                v-if="canRun(row)"
                link
                type="primary"
                :loading="runningId === row.id"
                @click="runExperiment(row)"
              >
                {{ row.status === 'failed' ? '重试' : '运行' }}
              </el-button>
              <el-button
                v-if="row.status === 'running'"
                link
                type="primary"
                disabled
              >
                运行中
              </el-button>
              <el-button
                link
                type="danger"
                :disabled="!canDelete(row)"
                @click="removeExperiment(row)"
              >
                删除
              </el-button>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty-state">
              <strong>还没有实验</strong>
              <p>
                {{
                  datasets.length
                    ? '创建一个视觉实验，选择算法并运行。'
                    : '请先上传一个视频数据集，再创建实验。'
                }}
              </p>
              <el-button
                v-if="datasets.length"
                type="primary"
                plain
                @click="openCreate()"
              >
                新建实验
              </el-button>
              <el-button
                v-else
                type="primary"
                plain
                @click="router.push('/datasets?upload=1')"
              >
                上传数据集
              </el-button>
            </div>
          </template>
        </el-table>
      </div>

      <div class="pager">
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
      v-model="createVisible"
      title="新建视觉实验"
      width="660px"
      top="6vh"
      :close-on-click-modal="false"
      class="create-dialog"
    >
      <el-form
        ref="createFormRef"
        :model="createForm"
        :rules="createRules"
        label-position="top"
      >
        <el-form-item label="实验名称" prop="name">
          <el-input
            v-model="createForm.name"
            placeholder="例如：园区行人跟踪 · 置信度 0.25"
            maxlength="150"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="视频数据集" prop="dataset_id">
          <el-select
            v-model="createForm.dataset_id"
            placeholder="选择已上传的数据集"
            filterable
            style="width: 100%"
          >
            <el-option
              v-for="dataset in datasets"
              :key="dataset.id"
              :label="`${dataset.name} · ${dataset.frame_count} 帧`"
              :value="dataset.id"
            />
          </el-select>
          <div v-if="selectedDataset" class="under-field-hint">
            分辨率 {{ selectedDataset.width }} × {{ selectedDataset.height }}，
            时长 {{ Math.round(selectedDataset.duration_ms / 1000) }} 秒。
          </div>
        </el-form-item>

        <el-form-item label="视觉算法">
          <div class="algorithm-options">
            <button
              v-for="option in ALGORITHM_OPTIONS"
              :key="option.value"
              type="button"
              class="algorithm-option"
              :class="{ active: createForm.algorithm === option.value }"
              @click="createForm.algorithm = option.value"
            >
              <span class="option-icon">
                <el-icon>
                  <component
                    :is="option.value === 'yolo' ? 'Aim' : 'VideoCamera'"
                  />
                </el-icon>
              </span>
              <span class="option-copy">
                <strong>{{ option.label }}</strong>
                <small>{{ option.description }}</small>
              </span>
              <el-icon
                v-if="createForm.algorithm === option.value"
                class="option-check"
              >
                <CircleCheckFilled />
              </el-icon>
            </button>
          </div>
        </el-form-item>

        <div class="slider-field">
          <div class="slider-label">
            <span>置信度阈值</span>
            <strong>{{ createForm.confidence.toFixed(2) }}</strong>
          </div>
          <el-slider
            v-model="createForm.confidence"
            :min="0.01"
            :max="0.99"
            :step="0.01"
            :show-tooltip="false"
          />
          <small>只保留置信度高于该阈值的检测框。</small>
        </div>

        <div class="slider-field">
          <div class="slider-label">
            <span>IoU 阈值</span>
            <strong>{{ createForm.iou.toFixed(2) }}</strong>
          </div>
          <el-slider
            v-model="createForm.iou"
            :min="0.05"
            :max="0.95"
            :step="0.01"
            :show-tooltip="false"
          />
          <small>重叠度高于该阈值的检测框会在 NMS 中被合并。</small>
        </div>

        <el-form-item label="最大处理帧数">
          <div class="max-frames-row">
            <el-input-number
              v-model="createForm.max_frames"
              :min="1"
              :max="maxFramesLimit"
              :step="10"
              controls-position="right"
            />
            <span class="muted">
              最多处理 {{ maxFramesLimit }} 帧；演示时可设小一些以缩短运行时间。
            </span>
          </div>
          <div v-if="framePlanHint" class="under-field-hint">
            {{ framePlanHint }}
          </div>
        </el-form-item>

        <el-form-item label="备注" prop="note">
          <el-input
            v-model="createForm.note"
            type="textarea"
            :rows="2"
            placeholder="记录本次实验的目的或参数调整原因（可选）"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button
          :disabled="Boolean(creatingMode)"
          @click="createVisible = false"
        >
          取消
        </el-button>
        <el-button
          type="primary"
          plain
          :loading="creatingMode === 'create'"
          :disabled="Boolean(creatingMode) && creatingMode !== 'create'"
          @click="submitCreate(false)"
        >
          仅创建
        </el-button>
        <el-button
          type="primary"
          :loading="creatingMode === 'run'"
          :disabled="Boolean(creatingMode) && creatingMode !== 'run'"
          @click="submitCreate(true)"
        >
          <el-icon><VideoPlay /></el-icon>
          创建并运行
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.total-hint {
  font-size: 12px;
}

.dataset-select {
  width: 190px;
}

.experiment-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.experiment-link {
  align-self: flex-start;
  max-width: 100%;
  padding: 0;
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  background: none;
  border: none;
  transition: color 0.2s ease;
}

.experiment-link:hover {
  color: var(--primary-dark);
}

.experiment-cell small {
  overflow: hidden;
  font-size: 11px;
  color: var(--muted-light);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.algorithm-chip {
  display: inline-flex;
  padding: 3px 8px;
  font-size: 11px;
  font-weight: 600;
  color: #4338ca;
  background: #eef2ff;
  border-radius: 999px;
}

.status-cell {
  display: flex;
  flex-direction: column;
  gap: 3px;
  align-items: flex-start;
}

.status-cell small {
  font-size: 10px;
  color: var(--muted);
}

.algorithm-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.algorithm-option {
  display: flex;
  gap: 11px;
  align-items: center;
  width: 100%;
  padding: 11px 12px;
  text-align: left;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  transition:
    border-color 0.2s ease,
    background 0.2s ease,
    box-shadow 0.2s ease;
}

.algorithm-option:hover {
  border-color: #7dd3fc;
}

.algorithm-option.active {
  background: #f0f9ff;
  border-color: #7dd3fc;
  box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.07);
}

.option-icon {
  display: grid;
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  color: #0284c7;
  place-items: center;
  background: #e0f2fe;
  border-radius: 10px;
}

.option-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.option-copy strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.option-copy small {
  font-size: 11px;
  color: var(--muted);
}

.option-check {
  flex: 0 0 auto;
  font-size: 18px;
  color: var(--primary);
}

.slider-field {
  padding: 2px 0 14px;
}

.slider-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 2px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.slider-label strong {
  padding: 1px 8px;
  font-family: 'JetBrains Mono', Consolas, monospace;
  font-size: 12px;
  color: var(--primary-dark);
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 999px;
}

.slider-field small {
  display: block;
  margin-top: -4px;
  font-size: 11px;
  color: var(--muted-light);
}

.max-frames-row {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.max-frames-row .muted {
  font-size: 11px;
}

.under-field-hint {
  margin-top: 6px;
  font-size: 11px;
  color: var(--muted);
}

.create-dialog :deep(.el-dialog__body) {
  max-height: 68vh;
  overflow-y: auto;
}

@media (max-width: 720px) {
  .dataset-select {
    width: 100%;
  }
}
</style>
