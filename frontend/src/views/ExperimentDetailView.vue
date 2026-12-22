<script setup>
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Aim,
  ArrowLeft,
  Clock,
  Delete,
  Download,
  EditPen,
  Film,
  Refresh,
  User,
  VideoPlay,
  WarningFilled,
} from '@element-plus/icons-vue'

import BaseChart from '@/components/BaseChart.vue'
import StatusTag from '@/components/StatusTag.vue'
import { experimentApi, systemApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'
import {
  algorithmLabel,
  formatDateTime,
  formatDuration,
  formatNumber,
  mediaUrl,
  percent,
} from '@/utils/format'

const route = useRoute()
const router = useRouter()
const { state } = useAuth()

const experimentId = computed(() => Number(route.params.id))

const loading = ref(true)
const loadError = ref('')
const maxFramesLimit = ref(300)
const experiment = ref(null)
const stats = ref(null)
const lastStatus = ref('')
const starting = ref(false)
const videoError = ref(false)
const videoReloadKey = ref(0)

const detections = ref([])
const detectionTotal = ref(0)
const detectionPage = ref(1)
const detectionPageSize = ref(20)
const classFilter = ref('')
const trackedFilter = ref('')
const loadingDetections = ref(false)
let pollTimer = null
let loadSequence = 0
let activeLoads = 0
let visibleLoads = 0

const editVisible = ref(false)
const editFormRef = ref(null)
const editSubmitting = ref(false)
const editForm = reactive({
  name: '',
  note: '',
})
const editRules = {
  name: [
    { required: true, message: '请输入实验名称', trigger: 'blur' },
    { max: 150, message: '名称不能超过 150 个字符', trigger: 'blur' },
  ],
  note: [
    { max: 500, message: '备注不能超过 500 个字符', trigger: 'blur' },
  ],
}

const canOperate = computed(
  () =>
    experiment.value &&
    (state.user?.role === 'admin' ||
      experiment.value.created_by === state.user?.id),
)

const canRun = computed(
  () =>
    canOperate.value &&
    (experiment.value?.status === 'pending' ||
      experiment.value?.status === 'failed'),
)

const progressPercent = computed(() => {
  if (!experiment.value) {
    return 0
  }
  if (experiment.value.status === 'completed') {
    return 100
  }
  return percent(
    experiment.value.processed_frames,
    experiment.value.max_frames,
  )
})

const resultVideoSrc = computed(() =>
  experiment.value?.result_video_url
    ? mediaUrl(experiment.value.result_video_url)
    : '',
)

const truncatedHint = computed(() => {
  const current = experiment.value
  if (
    !current ||
    !current.source_frames ||
    current.processed_frames >= current.source_frames
  ) {
    return ''
  }
  if (current.source_frames > maxFramesLimit.value) {
    return `结果视频只包含已处理的 ${current.processed_frames} 帧（原视频共 ${current.source_frames} 帧）。受系统上限 ${maxFramesLimit.value} 帧限制，单次实验最多处理 ${maxFramesLimit.value} 帧。`
  }
  return `结果视频只包含已处理的 ${current.processed_frames} 帧（原视频共 ${current.source_frames} 帧）。如需处理完整视频，请新建实验并把“最大处理帧数”设为 ${current.source_frames}。`
})

function handleVideoError() {
  videoError.value = true
}

function reloadVideo() {
  videoError.value = false
  videoReloadKey.value += 1
}

const thumbnailSrc = computed(() =>
  experiment.value?.thumbnail_url
    ? mediaUrl(experiment.value.thumbnail_url)
    : '',
)

const averageFps = computed(() => {
  const elapsed = experiment.value?.elapsed_ms
  const frames = experiment.value?.processed_frames
  if (!elapsed || !frames) {
    return null
  }
  return (frames / (elapsed / 1000)).toFixed(1)
})

const placeholderTitle = computed(() => {
  switch (experiment.value?.status) {
    case 'running':
      return '视频正在处理中'
    case 'failed':
      return '本次运行未生成结果'
    case 'completed':
      return '结果视频不可用'
    default:
      return '等待运行实验'
  }
})

const placeholderText = computed(() => {
  switch (experiment.value?.status) {
    case 'running':
      return '完成后会在这里展示带检测框和 Track ID 的结果视频。'
    case 'failed':
      return '请查看上方的失败原因，修正后重新运行。'
    case 'completed':
      return '结果文件可能已被清理。'
    default:
      return '点击“运行实验”开始目标检测；运行完成后可查看视频与统计结果。'
  }
})

const classOptions = computed(() => stats.value?.classes || [])

const topClassData = computed(() => {
  const classes = stats.value?.classes || []
  const top = classes.slice(0, 8).map((item) => ({
    name: item.name,
    value: item.count,
  }))
  const rest = classes
    .slice(8)
    .reduce((sum, item) => sum + item.count, 0)
  if (rest > 0) {
    top.push({ name: '其他', value: rest })
  }
  return top
})

const classChartOption = computed(() => ({
  color: [
    '#0ea5e9',
    '#6366f1',
    '#10b981',
    '#f59e0b',
    '#ef4444',
    '#8b5cf6',
    '#14b8a6',
    '#f97316',
    '#94a3b8',
  ],
  tooltip: {
    trigger: 'item',
    formatter: '{b}: {c} ({d}%)',
  },
  legend: {
    type: 'scroll',
    orient: 'vertical',
    right: 2,
    top: 'middle',
    itemWidth: 9,
    itemHeight: 9,
    itemGap: 10,
    textStyle: { fontSize: 11, color: '#64748b' },
  },
  series: [
    {
      type: 'pie',
      radius: ['46%', '70%'],
      center: ['36%', '50%'],
      avoidLabelOverlap: true,
      itemStyle: {
        borderColor: '#fff',
        borderWidth: 3,
        borderRadius: 6,
      },
      label: { show: false },
      emphasis: {
        label: { show: false },
        scaleSize: 5,
      },
      data: topClassData.value,
    },
  ],
}))

const frameChartOption = computed(() => {
  const frames = stats.value?.frames || []
  const interval = Math.max(0, Math.ceil(frames.length / 12) - 1)
  return {
    color: ['#0ea5e9'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      valueFormatter: (value) => `${value} 个目标`,
    },
    grid: { left: 42, right: 16, top: 18, bottom: 30 },
    xAxis: {
      type: 'category',
      data: frames.map((item) => String(item.frame_index)),
      axisLabel: {
        color: '#94a3b8',
        fontSize: 10,
        interval,
      },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
      axisTick: { show: false },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel: { color: '#94a3b8', fontSize: 10 },
      splitLine: { lineStyle: { color: '#eef2f7' } },
    },
    series: [
      {
        type: 'bar',
        name: '检测数量',
        data: frames.map((item) => item.count),
        barMaxWidth: 12,
        itemStyle: {
          color: '#0ea5e9',
          borderRadius: [3, 3, 0, 0],
        },
      },
    ],
  }
})

function detectionEmptyText() {
  if (experiment.value?.status === 'running') {
    return '实验正在运行，完成后可查看逐帧检测记录。'
  }
  if (experiment.value?.status === 'pending') {
    return '实验尚未运行，暂无检测记录。'
  }
  if (experiment.value?.status === 'failed') {
    return '实验运行失败，暂无检测记录。'
  }
  return '当前筛选条件下没有检测记录。'
}

function formatBox(row) {
  return `${Math.round(row.bbox_x1)}, ${Math.round(row.bbox_y1)} → ${
    Math.round(row.bbox_x2)
  }, ${Math.round(row.bbox_y2)}`
}

function stopPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling() {
  if (pollTimer) {
    return
  }
  pollTimer = window.setInterval(() => {
    if (!document.hidden) {
      loadExperiment({ silent: true })
    }
  }, 2000)
}

async function fetchDetections(silent = false) {
  if (!silent) {
    loadingDetections.value = true
  }
  try {
    const tracked =
      trackedFilter.value === ''
        ? undefined
        : trackedFilter.value === 'true'
    const { data } = await experimentApi.detections(experimentId.value, {
      page: detectionPage.value,
      page_size: detectionPageSize.value,
      class_name: classFilter.value || undefined,
      tracked,
    })
    detections.value = data.items
    detectionTotal.value = data.total
  } catch (error) {
    if (!silent) {
      ElMessage.error(getErrorMessage(error, '加载检测记录失败'))
    }
  } finally {
    if (!silent) {
      loadingDetections.value = false
    }
  }
}

async function fetchConfig() {
  try {
    const { data } = await systemApi.config()
    const value = Number(data.max_process_frames)
    if (Number.isInteger(value) && value > 0) {
      maxFramesLimit.value = value
    }
  } catch {
    // 配置接口不可用时保留默认上限，避免阻断主流程
  }
}

async function refreshResults() {
  try {
    const { data } = await experimentApi.stats(experimentId.value)
    stats.value = data
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载实验统计失败'))
  }
  await fetchDetections(true)
}

async function loadExperiment({ silent = false, initial = false } = {}) {
  const id = experimentId.value
  if (!Number.isInteger(id) || id <= 0) {
    loadError.value = '无效的实验编号'
    loading.value = false
    return
  }
  if (silent && activeLoads > 0) {
    return
  }
  const sequence = ++loadSequence
  activeLoads += 1
  if (!silent) {
    visibleLoads += 1
    loading.value = true
  }
  try {
    const { data } = await experimentApi.get(id)
    if (sequence !== loadSequence) {
      return
    }
    experiment.value = data
    loadError.value = ''
    if (data.status === 'running') {
      startPolling()
    } else {
      stopPolling()
    }
    if (initial || lastStatus.value !== data.status) {
      lastStatus.value = data.status
      if (data.status === 'running') {
        if (initial) {
          stats.value = null
          detections.value = []
          detectionTotal.value = 0
          detectionPage.value = 1
        }
      } else {
        await refreshResults()
      }
    }
  } catch (error) {
    if (sequence !== loadSequence) {
      return
    }
    if (silent) {
      if (error.response?.status === 404) {
        stopPolling()
        experiment.value = null
        loadError.value = getErrorMessage(error, '实验不存在或已被删除')
      }
    } else {
      experiment.value = null
      loadError.value = getErrorMessage(error, '加载实验详情失败')
    }
  } finally {
    activeLoads = Math.max(0, activeLoads - 1)
    if (!silent) {
      visibleLoads = Math.max(0, visibleLoads - 1)
      loading.value = visibleLoads > 0
    }
  }
}

function resetState() {
  stopPolling()
  experiment.value = null
  stats.value = null
  videoError.value = false
  videoReloadKey.value = 0
  detections.value = []
  detectionTotal.value = 0
  detectionPage.value = 1
  detectionPageSize.value = 20
  classFilter.value = ''
  trackedFilter.value = ''
  lastStatus.value = ''
  loadError.value = ''
}

async function loadPage() {
  resetState()
  await loadExperiment({ initial: true })
}

function handleDetectionFilter() {
  detectionPage.value = 1
  fetchDetections()
}

function handleDetectionPage(nextPage) {
  detectionPage.value = nextPage
  fetchDetections()
}

function handleDetectionSize(nextSize) {
  detectionPageSize.value = nextSize
  detectionPage.value = 1
  fetchDetections()
}

async function runExperiment() {
  starting.value = true
  try {
    const { data } = await experimentApi.run(experimentId.value)
    experiment.value = data
    lastStatus.value = 'running'
    stats.value = null
    videoError.value = false
    detections.value = []
    detectionTotal.value = 0
    detectionPage.value = 1
    classFilter.value = ''
    trackedFilter.value = ''
    startPolling()
    ElMessage.success('实验已开始运行')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '启动实验失败'))
  } finally {
    starting.value = false
  }
}

async function removeExperiment() {
  try {
    await ElMessageBox.confirm(
      `确定删除实验“${experiment.value.name}”吗？检测记录与结果视频也会一并删除。`,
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
    await experimentApi.remove(experimentId.value)
    ElMessage.success('实验已删除')
    router.push('/experiments')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '删除实验失败'))
  }
}

function downloadResult() {
  if (!resultVideoSrc.value) {
    return
  }
  const link = document.createElement('a')
  link.href = resultVideoSrc.value
  link.download = `robovision_experiment_${experimentId.value}.mp4`
  document.body.appendChild(link)
  link.click()
  link.remove()
}

async function openEdit() {
  editForm.name = experiment.value.name || ''
  editForm.note = experiment.value.note || ''
  editVisible.value = true
  await nextTick()
  editFormRef.value?.clearValidate()
}

async function submitEdit() {
  if (!editFormRef.value) {
    return
  }
  try {
    await editFormRef.value.validate()
  } catch {
    return
  }
  editSubmitting.value = true
  try {
    const { data } = await experimentApi.update(experimentId.value, {
      name: editForm.name.trim(),
      note: editForm.note.trim() || null,
    })
    experiment.value = data
    editVisible.value = false
    ElMessage.success('实验信息已更新')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新实验信息失败'))
  } finally {
    editSubmitting.value = false
  }
}

function goBack() {
  router.push('/experiments')
}

onMounted(() => {
  loadPage()
  fetchConfig()
})

watch(experimentId, (nextId, previousId) => {
  if (nextId !== previousId) {
    loadPage()
  }
})

watch(resultVideoSrc, () => {
  videoError.value = false
})

onBeforeUnmount(stopPolling)
</script>

<template>
  <div v-if="loading" class="page">
    <div class="surface-card loading-card">
      <el-skeleton :rows="8" animated />
    </div>
  </div>

  <div v-else-if="loadError" class="page">
    <div class="surface-card">
      <div class="empty-state">
        <strong>无法显示实验详情</strong>
        <p>{{ loadError }}</p>
        <el-button type="primary" plain @click="goBack">
          返回实验列表
        </el-button>
      </div>
    </div>
  </div>

  <div v-else-if="experiment" class="page">
    <div class="page-heading detail-heading">
      <div>
        <button type="button" class="back-link" @click="goBack">
          <el-icon><ArrowLeft /></el-icon>
          返回实验列表
        </button>
        <div class="title-row">
          <h2>{{ experiment.name }}</h2>
          <StatusTag :status="experiment.status" />
        </div>
        <p class="page-subtitle">
          {{ experiment.note || '这次实验没有填写备注。' }}
        </p>
        <div class="meta-line">
          <span>
            <el-icon><Aim /></el-icon>
            {{ algorithmLabel(experiment.algorithm) }}
          </span>
          <span>
            <el-icon><Film /></el-icon>
            {{ experiment.dataset_name || '未关联数据集' }}
          </span>
          <span>
            <el-icon><User /></el-icon>
            {{ experiment.creator_name || '未知用户' }}
          </span>
          <span>
            <el-icon><Clock /></el-icon>
            {{ formatDateTime(experiment.created_at) }}
          </span>
        </div>
      </div>
      <div class="page-actions">
        <el-button v-if="canOperate" plain @click="openEdit">
          <el-icon><EditPen /></el-icon>
          编辑
        </el-button>
        <el-button
          v-if="canRun"
          type="primary"
          :loading="starting"
          @click="runExperiment"
        >
          <el-icon><VideoPlay /></el-icon>
          {{ experiment.status === 'failed' ? '重试实验' : '运行实验' }}
        </el-button>
        <el-button v-if="resultVideoSrc" plain @click="downloadResult">
          <el-icon><Download /></el-icon>
          下载结果视频
        </el-button>
        <el-button
          v-if="canOperate"
          type="danger"
          plain
          :disabled="experiment.status === 'running'"
          @click="removeExperiment"
        >
          <el-icon><Delete /></el-icon>
          删除
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="experiment.status === 'failed'"
      type="error"
      :closable="false"
      show-icon
      :title="experiment.error_message || '实验执行失败，请重试。'"
    />

    <section
      v-if="experiment.status === 'running'"
      class="surface-card running-card"
    >
      <div class="running-card-head">
        <div>
          <strong>正在处理视频</strong>
          <p class="card-subtitle">
            YOLO 正在逐帧推理，结果视频与检测记录将在完成后写入。
          </p>
        </div>
        <span class="mono running-count">
          {{ experiment.processed_frames }} / {{ experiment.max_frames }} 帧
        </span>
      </div>
      <el-progress
        :percentage="progressPercent"
        :show-text="false"
        :stroke-width="10"
        striped
        striped-flow
      />
      <div class="running-details">
        <span>已检测 {{ formatNumber(experiment.detection_count) }} 个目标</span>
        <span>已建立 {{ formatNumber(experiment.track_count) }} 条轨迹</span>
        <span>已用时 {{ formatDuration(experiment.elapsed_ms) }}</span>
      </div>
    </section>

    <div class="detail-grid">
      <section class="surface-card result-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">处理结果视频</h3>
            <p class="card-subtitle">
              检测框与 Track ID 已绘制到原始视频中。
            </p>
          </div>
          <el-tag
            v-if="experiment.status === 'completed'"
            type="success"
            effect="light"
            round
          >
            已完成
          </el-tag>
        </div>
        <div class="card-body">
          <el-alert
            v-if="truncatedHint && resultVideoSrc"
            class="truncate-hint"
            type="warning"
            :closable="false"
            show-icon
            :title="truncatedHint"
          />
          <div v-if="resultVideoSrc" class="video-frame">
            <video
              v-if="!videoError"
              :key="videoReloadKey"
              :src="resultVideoSrc"
              :poster="thumbnailSrc || undefined"
              controls
              playsinline
              preload="metadata"
              @error="handleVideoError"
            />
            <div v-else class="video-placeholder video-error" role="alert">
              <el-icon :size="36"><WarningFilled /></el-icon>
              <strong>结果视频加载失败</strong>
              <p>
                结果视频可能已被删除、损坏，或当前浏览器无法解码。请重新运行实验以生成新的结果视频。
              </p>
              <el-button
                v-if="canRun"
                type="primary"
                plain
                :loading="starting"
                @click="runExperiment"
              >
                <el-icon><VideoPlay /></el-icon>
                重新运行实验
              </el-button>
              <el-button v-else type="primary" plain @click="reloadVideo">
                <el-icon><Refresh /></el-icon>
                重新加载
              </el-button>
            </div>
          </div>
          <div v-else class="video-placeholder">
            <el-icon :size="36"><Film /></el-icon>
            <strong>{{ placeholderTitle }}</strong>
            <p>{{ placeholderText }}</p>
            <el-button
              v-if="canRun"
              type="primary"
              plain
              :loading="starting"
              @click="runExperiment"
            >
              <el-icon><VideoPlay /></el-icon>
              运行实验
            </el-button>
          </div>
        </div>
      </section>

      <aside class="surface-card info-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">实验信息</h3>
            <p class="card-subtitle">算法参数与运行元数据</p>
          </div>
        </div>
        <div class="card-body">
          <dl class="info-list">
            <div>
              <dt>算法</dt>
              <dd>{{ algorithmLabel(experiment.algorithm) }}</dd>
            </div>
            <div>
              <dt>数据集</dt>
              <dd>{{ experiment.dataset_name || '—' }}</dd>
            </div>
            <div>
              <dt>模型</dt>
              <dd class="mono">{{ experiment.model_name }}</dd>
            </div>
            <div>
              <dt>检测参数</dt>
              <dd>
                置信度 {{ experiment.confidence.toFixed(2) }} · IoU
                {{ experiment.iou.toFixed(2) }} · 最多
                {{ experiment.max_frames }} 帧
              </dd>
            </div>
            <div>
              <dt>开始时间</dt>
              <dd>{{ formatDateTime(experiment.started_at) }}</dd>
            </div>
            <div>
              <dt>完成时间</dt>
              <dd>{{ formatDateTime(experiment.completed_at) }}</dd>
            </div>
            <div>
              <dt>处理耗时</dt>
              <dd>{{ formatDuration(experiment.elapsed_ms) }}</dd>
            </div>
            <div>
              <dt>平均处理速度</dt>
              <dd>{{ averageFps ? `${averageFps} FPS` : '—' }}</dd>
            </div>
            <div>
              <dt>创建者</dt>
              <dd>{{ experiment.creator_name || '—' }}</dd>
            </div>
          </dl>
        </div>
      </aside>
    </div>

    <div class="metric-grid">
      <div class="metric-card">
        <span>检测目标</span>
        <strong>{{ formatNumber(experiment.detection_count) }}</strong>
        <small>所有已处理帧的检测总量</small>
      </div>
      <div class="metric-card">
        <span>唯一轨迹</span>
        <strong>{{ formatNumber(experiment.track_count) }}</strong>
        <small>ByteTrack 分配的不同 Track ID</small>
      </div>
      <div class="metric-card">
        <span>目标类别</span>
        <strong>{{ stats ? formatNumber(stats.class_count) : '—' }}</strong>
        <small>本视频中出现的类别数量</small>
      </div>
      <div class="metric-card">
        <span>处理帧数</span>
        <strong>{{ formatNumber(experiment.processed_frames) }}</strong>
        <small>原视频共 {{ formatNumber(experiment.source_frames ?? experiment.total_frames) }} 帧</small>
      </div>
    </div>

    <div
      v-if="stats && stats.total_detections > 0"
      class="chart-grid"
    >
      <section class="surface-card chart-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">目标类别分布</h3>
            <p class="card-subtitle">
              共 {{ stats.class_count }} 个类别，{{ stats.total_detections }} 次检测
            </p>
          </div>
        </div>
        <div class="card-body">
          <BaseChart :option="classChartOption" height="260px" />
        </div>
      </section>
      <section class="surface-card chart-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">逐帧检测数量</h3>
            <p class="card-subtitle">
              展示每一帧中检测到的目标数量变化
            </p>
          </div>
        </div>
        <div class="card-body">
          <BaseChart :option="frameChartOption" height="260px" />
        </div>
      </section>
    </div>

    <section class="surface-card">
      <div class="card-header detections-header">
        <div>
          <h3 class="card-title">逐帧检测记录</h3>
          <p class="card-subtitle">
            共 {{ formatNumber(detectionTotal) }} 条记录，包含类别、置信度、Track ID
            与检测框坐标。
          </p>
        </div>
        <div class="detection-filters">
          <el-select
            v-model="classFilter"
            placeholder="全部类别"
            clearable
            filterable
            :disabled="!classOptions.length"
            @change="handleDetectionFilter"
          >
            <el-option
              v-for="item in classOptions"
              :key="item.name"
              :label="`${item.name} (${item.count})`"
              :value="item.name"
            />
          </el-select>
          <el-select
            v-model="trackedFilter"
            placeholder="跟踪状态"
            clearable
            @change="handleDetectionFilter"
          >
            <el-option label="已分配 Track ID" value="true" />
            <el-option label="未分配 Track ID" value="false" />
          </el-select>
          <el-button
            :icon="Refresh"
            :loading="loadingDetections"
            @click="fetchDetections()"
          >
            刷新
          </el-button>
        </div>
      </div>
      <div class="table-wrap">
        <el-table
          v-loading="loadingDetections"
          :data="detections"
          row-key="id"
          max-height="560"
        >
          <el-table-column label="帧" prop="frame_index" width="80" />
          <el-table-column label="类别" width="135">
            <template #default="{ row }">
              <el-tag type="info" effect="light" size="small" round>
                {{ row.class_name }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="Track ID" width="105">
            <template #default="{ row }">
              <span v-if="row.track_id !== null" class="track-id">
                #{{ row.track_id }}
              </span>
              <span v-else class="muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="置信度" width="110">
            <template #default="{ row }">
              <span class="mono">
                {{ (row.confidence * 100).toFixed(1) }}%
              </span>
            </template>
          </el-table-column>
          <el-table-column label="检测框 (x1, y1 → x2, y2)" min-width="260">
            <template #default="{ row }">
              <span class="mono bbox">{{ formatBox(row) }}</span>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty-state">
              <strong>暂无检测记录</strong>
              <p>{{ detectionEmptyText() }}</p>
            </div>
          </template>
        </el-table>
      </div>
      <div v-if="detectionTotal > 0" class="pager">
        <el-pagination
          :current-page="detectionPage"
          :page-size="detectionPageSize"
          :page-sizes="[20, 50, 100]"
          :total="detectionTotal"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="handleDetectionPage"
          @size-change="handleDetectionSize"
        />
      </div>
    </section>

    <el-dialog
      v-model="editVisible"
      title="编辑实验信息"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="editFormRef"
        :model="editForm"
        :rules="editRules"
        label-position="top"
      >
        <el-form-item label="实验名称" prop="name">
          <el-input
            v-model="editForm.name"
            maxlength="150"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="备注" prop="note">
          <el-input
            v-model="editForm.note"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
            placeholder="记录实验目的、参数调整或观察结果"
          />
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
.loading-card {
  padding: 28px;
}

.detail-heading {
  align-items: flex-start;
}

.back-link {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 0;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--muted);
  background: none;
  border: none;
  transition: color 0.2s ease;
}

.back-link:hover {
  color: var(--primary-dark);
}

.title-row {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.meta-line {
  display: flex;
  gap: 16px;
  align-items: center;
  flex-wrap: wrap;
  margin-top: 12px;
  font-size: 12px;
  color: var(--muted);
}

.meta-line span {
  display: inline-flex;
  gap: 5px;
  align-items: center;
}

.meta-line .el-icon {
  color: var(--muted-light);
}

.running-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 22px;
  background: linear-gradient(135deg, #f0f9ff, #ffffff 70%);
  border-color: #bae6fd;
}

.running-card-head {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  justify-content: space-between;
}

.running-card-head strong {
  font-size: 14px;
  color: #075985;
}

.running-card-head .card-subtitle {
  margin: 2px 0 0;
}

.running-count {
  flex: 0 0 auto;
  color: #0369a1;
  font-size: 12px;
  font-weight: 600;
}

.running-details {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #475569;
}

.detail-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(310px, 0.85fr);
  gap: 18px;
  align-items: start;
}

.result-card .card-body {
  padding-top: 12px;
}

.truncate-hint {
  margin-bottom: 12px;
}

.video-frame {
  overflow: hidden;
  background: #020617;
  border-radius: 14px;
}

.video-frame video {
  display: block;
  width: 100%;
  max-height: 560px;
  background: #020617;
}

.video-placeholder {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  justify-content: center;
  min-height: 300px;
  padding: 30px 20px;
  color: var(--muted);
  text-align: center;
  background: linear-gradient(145deg, #f8fafc, #f0f9ff);
  border: 1px dashed #cbd5e1;
  border-radius: 14px;
}

.video-placeholder .el-icon {
  color: #7dd3fc;
}

.video-placeholder strong {
  font-size: 14px;
  color: #334155;
}

.video-placeholder p {
  max-width: 340px;
  margin: 0 0 6px;
  font-size: 12px;
  line-height: 1.6;
}

.video-error {
  min-height: 320px;
  color: #cbd5e1;
  background: linear-gradient(145deg, #0f172a, #1e293b);
  border: none;
  border-radius: 0;
}

.video-error .el-icon {
  color: #fbbf24;
}

.video-error strong {
  color: #f8fafc;
}

.video-error p {
  max-width: 420px;
}

.info-list {
  display: flex;
  flex-direction: column;
  margin: 0;
}

.info-list > div {
  display: flex;
  gap: 14px;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px solid var(--border-soft);
}

.info-list > div:first-child {
  padding-top: 0;
}

.info-list > div:last-child {
  padding-bottom: 0;
  border-bottom: none;
}

.info-list dt {
  flex: 0 0 auto;
  font-size: 12px;
  color: var(--muted);
}

.info-list dd {
  margin: 0;
  font-size: 12px;
  color: #334155;
  text-align: right;
  word-break: break-word;
}

.info-list dd.mono {
  font-size: 11px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.metric-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 16px 18px;
  background: var(--surface);
  border: 1px solid rgba(226, 232, 240, 0.85);
  border-radius: 16px;
  box-shadow: var(--shadow-card);
}

.metric-card span {
  font-size: 12px;
  color: var(--muted);
}

.metric-card strong {
  font-size: 25px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.04em;
  color: var(--text);
}

.metric-card small {
  font-size: 10px;
  color: var(--muted-light);
}

.chart-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.chart-grid .card-body {
  padding-top: 10px;
}

.detections-header {
  flex-wrap: wrap;
  padding-bottom: 6px;
}

.detection-filters {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.detection-filters :deep(.el-select) {
  width: 132px;
}

.track-id {
  display: inline-flex;
  padding: 2px 7px;
  font-size: 11px;
  font-weight: 600;
  color: #4338ca;
  background: #eef2ff;
  border-radius: 999px;
}

.bbox {
  font-size: 11px;
  color: #475569;
}

@media (max-width: 1080px) {
  .detail-grid,
  .chart-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .meta-line {
    gap: 10px;
  }

  .detection-filters {
    width: 100%;
  }

  .detection-filters :deep(.el-select) {
    flex: 1;
    width: auto;
  }
}
</style>
