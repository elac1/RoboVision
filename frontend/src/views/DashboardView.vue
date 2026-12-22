<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { echarts } from '@/utils/echarts'

import BaseChart from '@/components/BaseChart.vue'
import StatusTag from '@/components/StatusTag.vue'
import { dashboardApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'
import {
  algorithmLabel,
  formatDateTime,
  formatNumber,
  STATUS_META,
} from '@/utils/format'

const router = useRouter()
const { state } = useAuth()

const loading = ref(false)
const errorMessage = ref('')
const overview = ref({
  total_users: 0,
  total_datasets: 0,
  total_experiments: 0,
  completed_experiments: 0,
  running_experiments: 0,
  total_detections: 0,
  total_tracks: 0,
  experiments_by_status: [],
  detections_by_class: [],
  recent_experiments: [],
})

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const today = new Date().toLocaleDateString('zh-CN', {
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long',
})

const statCards = computed(() => [
  {
    label: '数据集',
    value: overview.value.total_datasets,
    icon: 'FolderOpened',
    tone: 'sky',
    hint: '已上传的视频数据集',
  },
  {
    label: '视觉实验',
    value: overview.value.total_experiments,
    icon: 'VideoPlay',
    tone: 'indigo',
    hint: `${overview.value.completed_experiments} 次已完成`,
  },
  {
    label: '累计检测目标',
    value: overview.value.total_detections,
    icon: 'Aim',
    tone: 'emerald',
    hint: '所有实验检测框总数',
  },
  {
    label: '累计跟踪目标',
    value: overview.value.total_tracks,
    icon: 'Connection',
    tone: 'amber',
    hint: 'ByteTrack 跨帧 Track 数',
  },
])

const hasStatusData = computed(() =>
  overview.value.experiments_by_status.some((item) => item.count > 0),
)

const hasClassData = computed(
  () => overview.value.detections_by_class.length > 0,
)

const statusColors = {
  pending: '#94a3b8',
  running: '#0ea5e9',
  completed: '#10b981',
  failed: '#ef4444',
}

const statusOption = computed(() => ({
  tooltip: {
    trigger: 'item',
    formatter: '{b}<br/>{c} 次 ({d}%)',
  },
  legend: {
    bottom: 0,
    icon: 'circle',
    itemWidth: 8,
    itemHeight: 8,
    itemGap: 14,
    textStyle: { color: '#64748b', fontSize: 12 },
  },
  series: [
    {
      type: 'pie',
      radius: ['56%', '76%'],
      center: ['50%', '44%'],
      avoidLabelOverlap: true,
      itemStyle: {
        borderColor: '#fff',
        borderWidth: 3,
        borderRadius: 8,
      },
      label: { show: false },
      emphasis: { scale: true, scaleSize: 5 },
      data: overview.value.experiments_by_status.map((item) => ({
        name: STATUS_META[item.name]?.label || item.name,
        value: item.count,
        itemStyle: {
          color: statusColors[item.name] || '#cbd5e1',
        },
      })),
    },
  ],
  graphic: [
    {
      type: 'text',
      left: 'center',
      top: '36%',
      style: {
        text: String(overview.value.total_experiments),
        fill: '#0f172a',
        fontSize: 28,
        fontWeight: 700,
        textAlign: 'center',
      },
    },
    {
      type: 'text',
      left: 'center',
      top: '49%',
      style: {
        text: '实验总数',
        fill: '#94a3b8',
        fontSize: 11,
        textAlign: 'center',
      },
    },
  ],
}))

const classOption = computed(() => {
  const rows = [...overview.value.detections_by_class].sort(
    (a, b) => b.count - a.count,
  )
  return {
    grid: { left: 8, right: 30, top: 8, bottom: 8, containLabel: true },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
    },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#eef2f7' } },
      axisLabel: { color: '#94a3b8', fontSize: 10 },
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: rows.map((item) => item.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#475569', fontSize: 12 },
    },
    series: [
      {
        type: 'bar',
        barWidth: 14,
        data: rows.map((item) => item.count),
        itemStyle: {
          borderRadius: [0, 7, 7, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: '#0ea5e9' },
            { offset: 1, color: '#6366f1' },
          ]),
        },
        label: {
          show: true,
          position: 'right',
          color: '#64748b',
          fontSize: 11,
        },
      },
    ],
  }
})

function recentStatusMeta(status) {
  return STATUS_META[status] || STATUS_META.pending
}

function openExperiment(experiment) {
  router.push(`/experiments/${experiment.id}`)
}

async function fetchOverview() {
  loading.value = true
  errorMessage.value = ''
  try {
    const { data } = await dashboardApi.overview()
    overview.value = data
  } catch (error) {
    errorMessage.value = getErrorMessage(error, '加载工作台数据失败')
  } finally {
    loading.value = false
  }
}

onMounted(fetchOverview)
</script>

<template>
  <div class="page dashboard-page" v-loading="loading">
    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="error"
      show-icon
      :closable="false"
    >
      <template #default>
        <el-button size="small" @click="fetchOverview">重新加载</el-button>
      </template>
    </el-alert>

    <section class="dashboard-hero">
      <div class="hero-copy">
        <span class="hero-eyebrow">{{ today }}</span>
        <h2>{{ greeting }}，{{ state.user?.display_name || state.user?.username }}</h2>
        <p>
          把今天的视觉实验变成可追溯的结果。上传视频、运行检测与跟踪，
          然后在实验记录中查看每一次推理。
        </p>
        <div class="hero-actions">
          <el-button type="primary" size="large" @click="router.push('/experiments?create=1')">
            <el-icon><Plus /></el-icon>
            新建视觉实验
          </el-button>
          <el-button size="large" @click="router.push('/datasets?upload=1')">
            <el-icon><Upload /></el-icon>
            上传数据集
          </el-button>
        </div>
      </div>
      <div class="hero-visual" aria-hidden="true">
        <span class="hero-ring ring-a" />
        <span class="hero-ring ring-b" />
        <span class="hero-ring ring-c" />
        <span class="hero-core" />
        <span class="hero-frame frame-a" />
        <span class="hero-frame frame-b" />
        <span class="hero-frame frame-c" />
        <span class="hero-label">DETECT · TRACK · ANALYZE</span>
      </div>
    </section>

    <section class="stat-grid">
      <article
        v-for="card in statCards"
        :key="card.label"
        class="surface-card stat-card"
      >
        <div class="stat-icon" :class="card.tone">
          <el-icon :size="22"><component :is="card.icon" /></el-icon>
        </div>
        <div class="stat-copy">
          <span>{{ card.label }}</span>
          <strong>{{ formatNumber(card.value) }}</strong>
          <small>{{ card.hint }}</small>
        </div>
      </article>
    </section>

    <section class="dashboard-charts">
      <article class="surface-card chart-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">实验状态分布</h3>
            <p class="card-subtitle">
              当前共有 {{ overview.total_experiments }} 个实验
            </p>
          </div>
          <span class="running-chip">
            <span />
            {{ overview.running_experiments }} 个运行中
          </span>
        </div>
        <div class="card-body">
          <BaseChart
            v-if="hasStatusData"
            :option="statusOption"
            height="290px"
          />
          <div v-else class="empty-state chart-empty">
            <strong>还没有实验记录</strong>
            <p>创建第一个视觉实验后，这里会显示实验状态分布。</p>
          </div>
        </div>
      </article>

      <article class="surface-card chart-card">
        <div class="card-header">
          <div>
            <h3 class="card-title">目标类别分布</h3>
            <p class="card-subtitle">
              来自已完成实验的检测结果 · Top 10
            </p>
          </div>
        </div>
        <div class="card-body">
          <BaseChart
            v-if="hasClassData"
            :option="classOption"
            height="290px"
          />
          <div v-else class="empty-state chart-empty">
            <strong>暂无检测结果</strong>
            <p>完成一个检测实验后，这里会汇总识别到的目标类别。</p>
          </div>
        </div>
      </article>
    </section>

    <section class="surface-card recent-card">
      <div class="card-header recent-header">
        <div>
          <h3 class="card-title">最近实验</h3>
          <p class="card-subtitle">按创建时间展示最近的 5 条实验记录</p>
        </div>
        <el-button text type="primary" @click="router.push('/experiments')">
          查看全部实验
          <el-icon><ArrowRight /></el-icon>
        </el-button>
      </div>
      <div class="recent-table">
        <el-table
          v-if="overview.recent_experiments.length"
          :data="overview.recent_experiments"
          row-key="id"
          @row-click="openExperiment"
        >
          <el-table-column label="实验" min-width="220">
            <template #default="{ row }">
              <div class="experiment-name-cell">
                <span class="experiment-dot" :class="row.status" />
                <div>
                  <strong>{{ row.name }}</strong>
                  <small>{{ row.creator_name || '—' }}</small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="算法" min-width="150">
            <template #default="{ row }">
              <span class="algorithm-chip">{{ algorithmLabel(row.algorithm) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="数据集" min-width="160">
            <template #default="{ row }">
              <span class="muted">{{ row.dataset_name || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="检测数" width="100" align="right">
            <template #default="{ row }">
              <strong>{{ formatNumber(row.detection_count) }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <StatusTag :status="row.status" />
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="170">
            <template #default="{ row }">
              <span class="muted">{{ formatDateTime(row.created_at) }}</span>
            </template>
          </el-table-column>
        </el-table>
        <div v-else class="empty-state">
          <strong>还没有实验记录</strong>
          <p>从左侧进入“视觉实验”，建立第一个检测与跟踪实验。</p>
          <el-button
            type="primary"
            plain
            @click="router.push('/experiments?create=1')"
          >
            创建实验
          </el-button>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dashboard-page {
  gap: 20px;
}

.dashboard-hero {
  position: relative;
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  min-height: 210px;
  padding: 32px 36px;
  overflow: hidden;
  color: #fff;
  background:
    radial-gradient(circle at 78% 10%, rgba(34, 211, 238, 0.25), transparent 34%),
    radial-gradient(circle at 100% 100%, rgba(99, 102, 241, 0.2), transparent 38%),
    linear-gradient(135deg, #07101f 0%, #0d213d 58%, #0d2c4d 100%);
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 24px;
  box-shadow: 0 18px 40px rgba(8, 22, 45, 0.16);
}

.dashboard-hero::before {
  position: absolute;
  inset: 0;
  pointer-events: none;
  content: '';
  background-image: radial-gradient(
    rgba(255, 255, 255, 0.08) 1px,
    transparent 1px
  );
  background-size: 26px 26px;
  mask-image: linear-gradient(90deg, transparent 25%, #000);
}

.hero-copy {
  position: relative;
  z-index: 2;
  max-width: 680px;
}

.hero-eyebrow {
  display: inline-block;
  margin-bottom: 10px;
  font-size: 11px;
  font-weight: 600;
  color: #7dd3fc;
  letter-spacing: 0.08em;
}

.hero-copy h2 {
  margin: 0 0 10px;
  font-size: clamp(26px, 3.2vw, 38px);
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.035em;
}

.hero-copy p {
  max-width: 560px;
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: #a8b9d0;
}

.hero-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 22px;
}

.hero-actions .el-button + .el-button {
  margin-left: 0;
  color: #dbeafe;
  background: rgba(255, 255, 255, 0.07);
  border-color: rgba(255, 255, 255, 0.18);
}

.hero-actions .el-button + .el-button:hover {
  background: rgba(255, 255, 255, 0.13);
  border-color: rgba(255, 255, 255, 0.32);
}

.hero-visual {
  position: relative;
  flex: 0 0 230px;
  width: 230px;
  height: 150px;
  pointer-events: none;
}

.hero-ring {
  position: absolute;
  top: 50%;
  left: 50%;
  border: 1px solid rgba(125, 211, 252, 0.3);
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.ring-a {
  width: 190px;
  height: 190px;
}

.ring-b {
  width: 130px;
  height: 130px;
  border-style: dashed;
  border-color: rgba(165, 180, 252, 0.35);
}

.ring-c {
  width: 70px;
  height: 70px;
}

.hero-core {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 9px;
  height: 9px;
  background: #22d3ee;
  border-radius: 50%;
  box-shadow: 0 0 0 9px rgba(34, 211, 238, 0.12);
  transform: translate(-50%, -50%);
}

.hero-frame {
  position: absolute;
  border: 1.5px solid rgba(125, 211, 252, 0.7);
  border-radius: 3px;
}

.frame-a {
  top: 22%;
  left: 16%;
  width: 38px;
  height: 38px;
  background: rgba(34, 211, 238, 0.08);
}

.frame-b {
  top: 56%;
  left: 64%;
  width: 28px;
  height: 28px;
  border-color: rgba(165, 180, 252, 0.7);
  background: rgba(99, 102, 241, 0.1);
}

.frame-c {
  top: 12%;
  left: 72%;
  width: 18px;
  height: 18px;
  border-color: rgba(52, 211, 153, 0.6);
}

.hero-label {
  position: absolute;
  right: 0;
  bottom: 0;
  font-size: 8px;
  color: #7c8da6;
  letter-spacing: 0.18em;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.stat-card {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 20px;
  transition:
    transform 0.2s ease,
    box-shadow 0.2s ease;
}

.stat-card:hover {
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
  transform: translateY(-2px);
}

.stat-icon {
  display: grid;
  flex: 0 0 44px;
  width: 44px;
  height: 44px;
  place-items: center;
  border-radius: 13px;
}

.stat-icon.sky {
  color: #0284c7;
  background: #e0f2fe;
}

.stat-icon.indigo {
  color: #4f46e5;
  background: #eef2ff;
}

.stat-icon.emerald {
  color: #047857;
  background: #d1fae5;
}

.stat-icon.amber {
  color: #b45309;
  background: #fef3c7;
}

.stat-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.stat-copy span {
  font-size: 12px;
  color: var(--muted);
}

.stat-copy strong {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.03em;
}

.stat-copy small {
  margin-top: 3px;
  overflow: hidden;
  font-size: 11px;
  color: var(--muted-light);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dashboard-charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.chart-card {
  min-width: 0;
}

.chart-empty {
  height: 290px;
  padding: 24px;
}

.running-chip {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 4px 9px;
  font-size: 11px;
  color: #0369a1;
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 999px;
}

.running-chip span {
  width: 6px;
  height: 6px;
  background: #0ea5e9;
  border-radius: 50%;
}

.recent-card {
  overflow: hidden;
}

.recent-header {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-soft);
}

.recent-table {
  padding: 0 10px 10px;
}

.recent-table :deep(.el-table__row) {
  cursor: pointer;
}

.experiment-name-cell {
  display: flex;
  gap: 10px;
  align-items: center;
}

.experiment-dot {
  width: 7px;
  height: 7px;
  background: #94a3b8;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgba(148, 163, 184, 0.12);
}

.experiment-dot.completed {
  background: #10b981;
  box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.12);
}

.experiment-dot.running {
  background: #0ea5e9;
  box-shadow: 0 0 0 4px rgba(14, 165, 233, 0.12);
}

.experiment-dot.failed {
  background: #ef4444;
  box-shadow: 0 0 0 4px rgba(239, 68, 68, 0.12);
}

.experiment-name-cell div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.experiment-name-cell strong {
  font-size: 13px;
  font-weight: 600;
}

.experiment-name-cell small {
  font-size: 11px;
  color: var(--muted-light);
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

@media (max-width: 1100px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero-visual {
    display: none;
  }
}

@media (max-width: 820px) {
  .dashboard-charts {
    grid-template-columns: 1fr;
  }

  .dashboard-hero {
    padding: 26px 24px;
  }
}

@media (max-width: 560px) {
  .stat-grid {
    grid-template-columns: 1fr;
  }

  .stat-card {
    padding: 16px;
  }
}
</style>
