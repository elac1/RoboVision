<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  FolderOpened,
  Switch,
  Upload,
  VideoCamera,
  VideoPause,
  VideoPlay,
  WarningFilled,
} from '@element-plus/icons-vue'

import { datasetApi, visionApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { formatFileSize } from '@/utils/format'

const router = useRouter()

const videoEl = ref(null)
const overlayEl = ref(null)
const videoDevices = ref([])
const selectedDeviceId = ref('')
const cameraActive = ref(false)
const cameraStarting = ref(false)
const cameraError = ref('')
const stream = ref(null)
const videoAspect = ref('16 / 9')
const videoSize = ref('')
const mirrorEnabled = ref(true)

const confidence = ref(0.25)
const iou = ref(0.45)
const detectionRunning = ref(false)
const detecting = ref(false)
const detectionError = ref('')
const detections = ref([])
const lastInferenceMs = ref(null)

const recording = ref(false)
const recordingSeconds = ref(0)
const recordedBlob = ref(null)
const recordedDuration = ref(0)
const recordedExtension = ref('webm')
const uploadPercent = ref(0)
const uploading = ref(false)

let detectionTimer = null
let detectionPending = false
let recorder = null
let recordingChunks = []
let recordingStartedAt = 0
let recordingTimer = null
let pendingRecorderStop = null

const detectionCount = computed(() => detections.value.length)

const sortedDetections = computed(() =>
  [...detections.value].sort((left, right) => right.confidence - left.confidence),
)

const cameraStateLabel = computed(() => {
  if (cameraStarting.value) {
    return '正在连接'
  }
  return cameraActive.value ? '摄像头已连接' : '摄像头未开启'
})

const stageStyle = computed(() => ({ aspectRatio: videoAspect.value }))

const colorPalette = [
  '#0ea5e9',
  '#22c55e',
  '#f59e0b',
  '#ef4444',
  '#8b5cf6',
  '#14b8a6',
  '#fb923c',
  '#ec4899',
]

function classColor(className) {
  const hash = Array.from(String(className || '')).reduce(
    (total, char) => total + char.charCodeAt(0),
    0,
  )
  return colorPalette[hash % colorPalette.length]
}

function clearOverlay() {
  const canvas = overlayEl.value
  if (!canvas) {
    return
  }
  const context = canvas.getContext('2d')
  if (context) {
    context.clearRect(0, 0, canvas.width, canvas.height)
  }
}

function drawDetections(items) {
  const canvas = overlayEl.value
  if (!canvas) {
    return
  }
  const context = canvas.getContext('2d')
  if (!context) {
    return
  }
  context.clearRect(0, 0, canvas.width, canvas.height)
  if (!items.length) {
    return
  }

  const fontSize = Math.max(14, Math.round(canvas.width / 64))
  const labelHeight = fontSize + 8
  context.lineWidth = Math.max(2, Math.round(canvas.width / 500))
  context.font = `600 ${fontSize}px "Inter", "PingFang SC", sans-serif`
  context.textBaseline = 'middle'

  items.forEach((item) => {
    const [rawX1, y1, rawX2, y2] = item.bbox
    const x1 = mirrorEnabled.value ? canvas.width - rawX2 : rawX1
    const x2 = mirrorEnabled.value ? canvas.width - rawX1 : rawX2
    const color = classColor(item.class_name)
    context.strokeStyle = color
    context.strokeRect(x1, y1, Math.max(1, x2 - x1), Math.max(1, y2 - y1))

    const label = `${item.class_name} ${(item.confidence * 100).toFixed(0)}%`
    const labelWidth = context.measureText(label).width + 14
    let labelTop = y1 - labelHeight
    if (labelTop < 0) {
      labelTop = y1 + 2
    }
    labelTop = Math.min(labelTop, Math.max(0, canvas.height - labelHeight))

    context.fillStyle = color
    context.fillRect(x1, labelTop, labelWidth, labelHeight)
    context.fillStyle = '#06121f'
    context.fillText(label, x1 + 7, labelTop + labelHeight / 2 + 1)
  })
}

function toggleMirror() {
  mirrorEnabled.value = !mirrorEnabled.value
  drawDetections(detections.value)
}

function handleVideoMetadata() {
  const video = videoEl.value
  if (!video || !video.videoWidth || !video.videoHeight) {
    return
  }
  videoSize.value = `${video.videoWidth} × ${video.videoHeight}`
  videoAspect.value = `${video.videoWidth} / ${video.videoHeight}`

  const canvas = overlayEl.value
  if (canvas) {
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
  }
  drawDetections(detections.value)
}

async function refreshDevices() {
  if (!navigator.mediaDevices?.enumerateDevices) {
    return
  }
  try {
    const devices = await navigator.mediaDevices.enumerateDevices()
    const cameras = devices
      .filter((device) => device.kind === 'videoinput')
      .map((device, index) => ({
        deviceId: device.deviceId,
        label: device.label || `摄像头 ${index + 1}`,
      }))
    videoDevices.value = cameras
    if (!cameras.some((item) => item.deviceId === selectedDeviceId.value)) {
      selectedDeviceId.value = cameras[0]?.deviceId || ''
    }
  } catch {
    // Permission errors are reported by startCamera; an empty list is safe here.
  }
}

function cameraErrorMessage(error) {
  const name = error?.name || ''
  if (
    name === 'NotAllowedError' ||
    name === 'SecurityError' ||
    name === 'PermissionDeniedError'
  ) {
    return '未获得摄像头权限。请在浏览器地址栏的站点设置中允许使用摄像头，然后重试。'
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return '没有找到可用的摄像头设备。请连接摄像头后重试。'
  }
  if (
    name === 'NotReadableError' ||
    name === 'TrackStartError' ||
    name === 'AbortError'
  ) {
    return '摄像头无法启动，可能被其他程序占用。请关闭占用程序后重试。'
  }
  if (name === 'OverconstrainedError') {
    return '当前摄像头不支持所选参数，请换一个摄像头或刷新页面重试。'
  }
  return error?.message || '无法打开摄像头，请检查权限、设备和连接后重试。'
}

async function openCameraStream() {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error(
      '当前浏览器不支持摄像头访问，请使用最新版 Chrome、Edge、Firefox 或 Safari。',
    )
  }
  const baseConstraints = {
    width: { ideal: 1280 },
    height: { ideal: 720 },
    frameRate: { ideal: 30 },
  }
  const videoConstraints = selectedDeviceId.value
    ? {
        ...baseConstraints,
        deviceId: { exact: selectedDeviceId.value },
      }
    : baseConstraints
  try {
    return await navigator.mediaDevices.getUserMedia({
      video: videoConstraints,
      audio: false,
    })
  } catch (error) {
    if (selectedDeviceId.value && error?.name === 'OverconstrainedError') {
      selectedDeviceId.value = ''
      return navigator.mediaDevices.getUserMedia({
        video: baseConstraints,
        audio: false,
      })
    }
    throw error
  }
}

async function startCamera() {
  if (cameraStarting.value) {
    return
  }
  cameraStarting.value = true
  cameraError.value = ''
  detectionError.value = ''
  try {
    releaseStream()
    const mediaStream = await openCameraStream()
    stream.value = mediaStream
    await refreshDevices()

    const track = mediaStream.getVideoTracks()[0]
    const settings = track?.getSettings?.() || {}
    if (settings.deviceId) {
      selectedDeviceId.value = settings.deviceId
    }

    const video = videoEl.value
    if (!video) {
      throw new Error('摄像头预览区域尚未准备好，请稍后重试。')
    }
    video.srcObject = mediaStream
    cameraActive.value = true
    await nextTick()
    await video.play()
    cameraActive.value = true
    handleVideoMetadata()
    startDetection()
  } catch (error) {
    releaseStream()
    cameraActive.value = false
    cameraError.value = cameraErrorMessage(error)
  } finally {
    cameraStarting.value = false
  }
}

function releaseStream() {
  stopDetection()
  if (stream.value) {
    stream.value.getTracks().forEach((track) => track.stop())
    stream.value = null
  }
  if (videoEl.value) {
    videoEl.value.srcObject = null
  }
  detections.value = []
  lastInferenceMs.value = null
  videoSize.value = ''
  videoAspect.value = '16 / 9'
  clearOverlay()
}

async function stopCamera() {
  stopDetection()
  if (recording.value) {
    await stopRecording()
  }
  releaseStream()
  cameraActive.value = false
  cameraError.value = ''
  detectionError.value = ''
}

async function handleDeviceChange() {
  if (!cameraActive.value || cameraStarting.value) {
    return
  }
  await stopCamera()
  await startCamera()
}

function startDetection() {
  if (!cameraActive.value) {
    return
  }
  detectionError.value = ''
  detectionRunning.value = true
  scheduleDetection(0)
}

function stopDetection() {
  detectionRunning.value = false
  window.clearTimeout(detectionTimer)
  detectionTimer = null
  detecting.value = false
  detectionPending = false
  detections.value = []
  clearOverlay()
}

function toggleDetection() {
  if (detectionRunning.value) {
    stopDetection()
    detectionError.value = ''
    return
  }
  startDetection()
}

function scheduleDetection(delay) {
  window.clearTimeout(detectionTimer)
  if (!detectionRunning.value) {
    return
  }
  detectionTimer = window.setTimeout(captureAndDetect, delay)
}

async function captureAndDetect() {
  if (
    !detectionRunning.value ||
    detectionPending ||
    !cameraActive.value
  ) {
    return
  }
  const video = videoEl.value
  if (!video || video.readyState < 2 || !video.videoWidth) {
    scheduleDetection(200)
    return
  }

  detectionPending = true
  detecting.value = true
  try {
    const capture = document.createElement('canvas')
    capture.width = video.videoWidth
    capture.height = video.videoHeight
    const context = capture.getContext('2d')
    if (!context) {
      throw new Error('浏览器无法创建画面捕获画布。')
    }
    context.drawImage(video, 0, 0, capture.width, capture.height)
    const blob = await new Promise((resolve) =>
      capture.toBlob(resolve, 'image/jpeg', 0.72),
    )
    if (!blob) {
      throw new Error('无法抓取摄像头画面。')
    }

    const formData = new FormData()
    formData.append('image', blob, 'camera-frame.jpg')
    formData.append('confidence', String(confidence.value))
    formData.append('iou', String(iou.value))
    const { data } = await visionApi.detectFrame(formData)
    if (!detectionRunning.value || !cameraActive.value) {
      return
    }

    detections.value = Array.isArray(data.detections) ? data.detections : []
    lastInferenceMs.value = data.elapsed_ms ?? null
    const canvas = overlayEl.value
    if (
      canvas &&
      data.width &&
      data.height &&
      (canvas.width !== data.width || canvas.height !== data.height)
    ) {
      canvas.width = data.width
      canvas.height = data.height
    }
    drawDetections(detections.value)
  } catch (error) {
    if (detectionRunning.value && cameraActive.value) {
      detectionRunning.value = false
      detectionError.value = getErrorMessage(
        error,
        '实时检测失败，请检查模型文件、后端日志或网络连接。',
      )
      ElMessage.error(detectionError.value)
      clearOverlay()
    }
  } finally {
    detectionPending = false
    detecting.value = false
    if (detectionRunning.value) {
      scheduleDetection(450)
    }
  }
}

function pickRecorderMime() {
  if (typeof MediaRecorder === 'undefined') {
    return ''
  }
  const candidates = [
    'video/webm;codecs=vp9',
    'video/webm;codecs=vp8',
    'video/webm',
    'video/mp4',
  ]
  return candidates.find((mime) => MediaRecorder.isTypeSupported(mime)) || ''
}

function startRecording() {
  if (!stream.value || !cameraActive.value || recording.value) {
    return
  }
  const mimeType = pickRecorderMime()
  if (!mimeType) {
    ElMessage.warning(
      '当前浏览器不支持视频录制，请使用最新版 Chrome、Edge、Firefox 或 Safari。',
    )
    return
  }

  try {
    recordingChunks = []
    recordedBlob.value = null
    recordedDuration.value = 0
    uploadPercent.value = 0
    recorder = new MediaRecorder(stream.value, {
      mimeType,
      videoBitsPerSecond: 2_500_000,
    })
    recorder.ondataavailable = (event) => {
      if (event.data?.size) {
        recordingChunks.push(event.data)
      }
    }
    recorder.onstop = () => finishRecording(mimeType)
    recorder.onerror = (event) => {
      ElMessage.error(event?.error?.message || '录制过程发生错误。')
      recording.value = false
      window.clearInterval(recordingTimer)
      recordingTimer = null
      const resolve = pendingRecorderStop
      pendingRecorderStop = null
      resolve?.()
    }
    recorder.start(1000)
    recordingStartedAt = Date.now()
    recordingSeconds.value = 0
    recording.value = true
    recordingTimer = window.setInterval(() => {
      recordingSeconds.value = (Date.now() - recordingStartedAt) / 1000
    }, 250)
  } catch (error) {
    recorder = null
    recording.value = false
    ElMessage.error(getErrorMessage(error, '无法开始录制摄像头画面。'))
  }
}

function finishRecording(mimeType) {
  const duration = Math.max(0, (Date.now() - recordingStartedAt) / 1000)
  recordingStartedAt = 0
  recording.value = false
  recordingSeconds.value = duration
  window.clearInterval(recordingTimer)
  recordingTimer = null

  const blob = new Blob(recordingChunks, {
    type: mimeType.split(';')[0] || 'video/webm',
  })
  recordingChunks = []
  recorder = null
  if (!blob.size) {
    ElMessage.warning('录制内容为空，请重新录制。')
  } else {
    recordedBlob.value = blob
    recordedDuration.value = duration
    recordedExtension.value = mimeType.includes('mp4') ? 'mp4' : 'webm'
  }

  const resolve = pendingRecorderStop
  pendingRecorderStop = null
  resolve?.()
}

function stopRecording() {
  if (!recording.value || !recorder) {
    return Promise.resolve()
  }
  return new Promise((resolve) => {
    pendingRecorderStop = resolve
    try {
      recorder.stop()
    } catch {
      pendingRecorderStop = null
      recording.value = false
      resolve()
    }
  })
}

function defaultRecordingName() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `相机录制-${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(
    now.getDate(),
  )}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
}

async function saveRecording() {
  if (!recordedBlob.value || uploading.value) {
    return
  }

  let name = ''
  try {
    const { value } = await ElMessageBox.prompt(
      '这段录制会作为一个共享数据集保存，其他成员可以基于它创建视觉实验。',
      '保存为数据集',
      {
        confirmButtonText: '保存',
        cancelButtonText: '取消',
        inputValue: defaultRecordingName(),
        inputPlaceholder: '请输入数据集名称',
        inputValidator: (input) => {
          const clean = String(input || '').trim()
          if (!clean) {
            return '请输入数据集名称'
          }
          if (clean.length > 120) {
            return '名称不能超过 120 个字符'
          }
          return true
        },
      },
    )
    name = value.trim()
  } catch {
    return
  }

  uploading.value = true
  uploadPercent.value = 0
  try {
    const now = new Date()
    const filename = `camera-${now.getTime()}.${recordedExtension.value}`
    const file = new File([recordedBlob.value], filename, {
      type: recordedBlob.value.type || 'video/webm',
    })
    const formData = new FormData()
    formData.append('file', file)
    formData.append('name', name)
    formData.append('description', '由实时相机页面录制')
    await datasetApi.upload(formData, (event) => {
      if (event.total) {
        uploadPercent.value = Math.min(
          99,
          Math.round((event.loaded / event.total) * 100),
        )
      }
    })
    uploadPercent.value = 100
    ElMessage.success('已保存为数据集，可在数据集管理中查看')
    recordedBlob.value = null
    recordedDuration.value = 0
    uploadPercent.value = 0
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存录制视频失败，请重试。'))
  } finally {
    uploading.value = false
  }
}

function goToDatasets() {
  router.push('/datasets')
}

onMounted(() => {
  refreshDevices()
})

onBeforeUnmount(() => {
  stopDetection()
  if (recording.value && recorder) {
    try {
      recorder.stop()
    } catch {
      // Ignore teardown errors; the camera tracks are stopped below.
    }
  }
  window.clearInterval(recordingTimer)
  recordingTimer = null
  if (stream.value) {
    stream.value.getTracks().forEach((track) => track.stop())
    stream.value = null
  }
  if (videoEl.value) {
    videoEl.value.srcObject = null
  }
})
</script>

<template>
  <div class="page camera-page">
    <div class="page-heading">
      <div>
        <div class="eyebrow">LIVE CAMERA INPUT</div>
        <h2>实时相机</h2>
        <p class="page-subtitle">
          使用浏览器摄像头查看实时画面，并将每一帧发送到 YOLO 检测接口。
          实时检测结果不会写入实验记录；录制视频保存后，其他成员可以在数据集管理中查看并运行实验。
        </p>
      </div>
      <div class="page-actions">
        <span class="camera-state" :class="{ live: cameraActive }">
          <span class="camera-state-dot" />
          {{ cameraStateLabel }}
        </span>
        <el-button plain @click="goToDatasets">
          <el-icon><FolderOpened /></el-icon>
          数据集管理
        </el-button>
      </div>
    </div>

    <div class="camera-layout">
      <section class="surface-card camera-card">
        <div class="camera-toolbar">
          <div class="device-field">
            <label>摄像头设备</label>
            <el-select
              v-model="selectedDeviceId"
              :disabled="cameraStarting || !videoDevices.length"
              placeholder="默认摄像头"
              @change="handleDeviceChange"
            >
              <el-option
                v-for="device in videoDevices"
                :key="device.deviceId"
                :label="device.label"
                :value="device.deviceId"
              />
            </el-select>
          </div>
          <div class="camera-actions">
            <el-button
              plain
              :type="mirrorEnabled ? 'primary' : ''"
              :aria-pressed="mirrorEnabled"
              title="水平镜像预览（不影响录制文件）"
              @click="toggleMirror"
            >
              <el-icon><Switch /></el-icon>
              {{ mirrorEnabled ? '镜像：开' : '镜像：关' }}
            </el-button>
            <el-button
              v-if="!cameraActive"
              type="primary"
              :loading="cameraStarting"
              @click="startCamera"
            >
              <el-icon><VideoCamera /></el-icon>
              开启相机
            </el-button>
            <template v-else>
              <el-button
                type="primary"
                plain
                :loading="detecting"
                @click="toggleDetection"
              >
                <el-icon>
                  <VideoPause v-if="detectionRunning" />
                  <VideoPlay v-else />
                </el-icon>
                {{ detectionRunning ? '暂停检测' : '开始检测' }}
              </el-button>
              <el-button type="danger" plain @click="stopCamera">
                关闭相机
              </el-button>
            </template>
          </div>
        </div>

        <div class="camera-stage" :style="stageStyle">
          <video
            ref="videoEl"
            v-show="cameraActive"
            :class="{ 'is-mirrored': mirrorEnabled }"
            muted
            playsinline
            autoplay
            @loadedmetadata="handleVideoMetadata"
          />
          <canvas ref="overlayEl" v-show="cameraActive" />
          <div v-if="!cameraActive" class="camera-placeholder">
            <div class="placeholder-icon">
              <el-icon :size="32"><VideoCamera /></el-icon>
            </div>
            <strong>{{
              cameraStarting ? '正在连接摄像头…' : '摄像头尚未开启'
            }}</strong>
            <p>
              点击“开启相机”并允许浏览器访问摄像头。实时画面只在本机显示，
              检测帧会发送到平台后端。
            </p>
          </div>
          <div v-if="cameraActive" class="stage-badge live-badge">
            <span class="live-dot" />
            LIVE
          </div>
          <div v-if="cameraActive && videoSize" class="stage-size">
            {{ videoSize }}
          </div>
          <div v-if="cameraActive && detecting" class="stage-badge detect-badge">
            推理中…
          </div>
        </div>

        <div class="camera-meta">
          <span>
            <span
              class="meta-dot"
              :class="{ on: detectionRunning }"
            />
            {{ detectionRunning ? '实时检测运行中' : '实时检测已暂停' }}
          </span>
          <span>检测频率约 2 次/秒</span>
          <span>单帧推理 {{ lastInferenceMs ?? '—' }} ms</span>
        </div>

        <el-alert
          v-if="cameraError"
          title="摄像头错误"
          :description="cameraError"
          type="error"
          show-icon
          :closable="false"
        />
        <el-alert
          v-if="detectionError"
          title="检测错误"
          :description="detectionError"
          type="warning"
          show-icon
          :closable="false"
        />
      </section>

      <aside class="camera-side">
        <section class="surface-card camera-panel">
          <div class="panel-head">
            <h3>实时检测</h3>
            <el-tag type="info" round>{{ detectionCount }} 个目标</el-tag>
          </div>

          <div class="metric-grid">
            <div class="metric">
              <strong>{{ detectionCount }}</strong>
              <span>当前目标</span>
            </div>
            <div class="metric">
              <strong>{{ lastInferenceMs ?? '—' }}</strong>
              <span>推理耗时 / ms</span>
            </div>
            <div class="metric">
              <strong>{{ detectionRunning ? 'ON' : 'OFF' }}</strong>
              <span>检测状态</span>
            </div>
          </div>

          <div class="panel-label">检测结果</div>
          <div v-if="sortedDetections.length" class="detection-list">
            <div
              v-for="(item, index) in sortedDetections"
              :key="index"
              class="detection-row"
            >
              <span
                class="class-dot"
                :style="{ backgroundColor: classColor(item.class_name) }"
              />
              <span class="class-name">{{ item.class_name }}</span>
              <span class="class-score">
                {{ (item.confidence * 100).toFixed(0) }}%
              </span>
            </div>
          </div>
          <div v-else class="detection-empty">
            {{ cameraActive ? '暂无检测结果' : '开启相机后开始检测' }}
          </div>

          <div class="panel-label">检测参数</div>
          <div class="slider-row">
            <span>置信度阈值</span>
            <strong>{{ confidence.toFixed(2) }}</strong>
          </div>
          <el-slider
            v-model="confidence"
            :min="0.01"
            :max="0.99"
            :step="0.01"
            :disabled="!cameraActive"
          />
          <div class="slider-row">
            <span>IoU 阈值</span>
            <strong>{{ iou.toFixed(2) }}</strong>
          </div>
          <el-slider
            v-model="iou"
            :min="0.05"
            :max="0.95"
            :step="0.01"
            :disabled="!cameraActive"
          />
        </section>

        <section class="surface-card camera-panel">
          <div class="panel-head">
            <h3>录制与共享</h3>
            <el-tag :type="recording ? 'danger' : 'info'" round>
              {{ recording ? '录制中' : '待机' }}
            </el-tag>
          </div>
          <p class="panel-description">
            录制保存的是摄像头原始画面（不受镜像预览影响），不包含检测框。
            上传后成为共享数据集，其他成员可以基于它创建实验。
          </p>
          <div v-if="recording" class="record-status">
            <span class="record-dot" />
            REC
            <strong>{{ recordingSeconds.toFixed(1) }}s</strong>
          </div>
          <div v-else-if="recordedBlob" class="recorded-info">
            已录制 {{ recordedDuration.toFixed(1) }} 秒 ·
            {{ formatFileSize(recordedBlob.size) }}
          </div>
          <div class="record-actions">
            <el-button
              v-if="!recording"
              type="primary"
              plain
              :disabled="!cameraActive || uploading"
              @click="startRecording"
            >
              <el-icon><VideoCamera /></el-icon>
              开始录制
            </el-button>
            <el-button v-else type="danger" @click="stopRecording()">
              停止录制
            </el-button>
            <el-button
              v-if="recordedBlob && !recording"
              type="success"
              :loading="uploading"
              @click="saveRecording"
            >
              <el-icon><Upload /></el-icon>
              {{ uploading ? `上传中 ${uploadPercent}%` : '保存为数据集' }}
            </el-button>
          </div>
          <p v-if="cameraActive && !detectionRunning" class="panel-hint">
            检测暂停时仍可录制。若检测失败，请检查模型文件和后端日志。
          </p>
        </section>
      </aside>
    </div>

    <div class="camera-footnote">
      <el-icon><WarningFilled /></el-icon>
      <span>
        浏览器摄像头需要在 localhost 或 HTTPS 页面中使用。如果没有摄像头，
        可以继续使用“数据集管理”上传视频文件。
      </span>
    </div>
  </div>
</template>

<style scoped>
.camera-page {
  gap: 18px;
}

.camera-state {
  display: inline-flex;
  gap: 8px;
  align-items: center;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 999px;
}

.camera-state-dot {
  width: 8px;
  height: 8px;
  background: var(--muted-light);
  border-radius: 50%;
}

.camera-state.live {
  color: #047857;
  background: #ecfdf5;
  border-color: #a7f3d0;
}

.camera-state.live .camera-state-dot {
  background: #10b981;
  box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.14);
}

.camera-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 20px;
  align-items: start;
}

.camera-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px 20px 20px;
}

.camera-toolbar {
  display: flex;
  gap: 16px;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
}

.device-field {
  display: flex;
  flex: 1 1 260px;
  flex-direction: column;
  gap: 6px;
  min-width: 220px;
}

.device-field label,
.panel-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--muted);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.device-field :deep(.el-select) {
  width: 100%;
  max-width: 380px;
}

.camera-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.camera-stage {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 320px;
  overflow: hidden;
  background: #020617;
  border-radius: 18px;
}

.camera-stage video {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  background: #020617;
}

.camera-stage video.is-mirrored {
  transform: scaleX(-1);
}

.camera-stage canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.camera-placeholder {
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
  max-width: 430px;
  padding: 24px;
  text-align: center;
  color: #cbd5e1;
}

.placeholder-icon {
  display: grid;
  width: 70px;
  height: 70px;
  margin-bottom: 4px;
  color: #7dd3fc;
  background: rgba(14, 165, 233, 0.12);
  border: 1px solid rgba(125, 211, 252, 0.25);
  border-radius: 22px;
  place-items: center;
}

.camera-placeholder strong {
  font-size: 16px;
  color: #f8fafc;
}

.camera-placeholder p {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: #94a3b8;
}

.stage-badge {
  position: absolute;
  z-index: 2;
  display: inline-flex;
  gap: 6px;
  align-items: center;
  padding: 5px 9px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.12em;
  color: #f8fafc;
  background: rgba(2, 6, 23, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 999px;
  backdrop-filter: blur(8px);
}

.live-badge {
  top: 14px;
  left: 14px;
}

.detect-badge {
  top: 14px;
  right: 14px;
  color: #bae6fd;
  border-color: rgba(56, 189, 248, 0.35);
}

.live-dot {
  width: 7px;
  height: 7px;
  background: #fb7185;
  border-radius: 50%;
  box-shadow: 0 0 0 3px rgba(251, 113, 133, 0.2);
}

.stage-size {
  position: absolute;
  bottom: 12px;
  left: 14px;
  z-index: 2;
  padding: 4px 8px;
  font-size: 10px;
  color: #cbd5e1;
  background: rgba(2, 6, 23, 0.62);
  border-radius: 6px;
  backdrop-filter: blur(6px);
}

.camera-meta {
  display: flex;
  gap: 18px;
  align-items: center;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--muted);
}

.camera-meta > span {
  display: inline-flex;
  gap: 6px;
  align-items: center;
}

.meta-dot {
  width: 7px;
  height: 7px;
  background: var(--muted-light);
  border-radius: 50%;
}

.meta-dot.on {
  background: var(--success);
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.13);
}

.camera-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.camera-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px 20px;
}

.panel-head {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
}

.panel-head h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.metric {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 8px;
  text-align: center;
  background: var(--surface-soft);
  border: 1px solid var(--border-soft);
  border-radius: 12px;
}

.metric strong {
  font-size: 18px;
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.02em;
}

.metric span {
  font-size: 10px;
  color: var(--muted);
}

.panel-label {
  margin-top: 2px;
}

.detection-list {
  max-height: 196px;
  overflow-y: auto;
  border-top: 1px solid var(--border-soft);
}

.detection-row {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 8px 0;
  font-size: 12px;
  border-bottom: 1px solid var(--border-soft);
}

.class-dot {
  flex: 0 0 9px;
  width: 9px;
  height: 9px;
  border-radius: 3px;
}

.class-name {
  flex: 1;
  overflow: hidden;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.class-score {
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}

.detection-empty {
  padding: 18px 12px;
  font-size: 12px;
  color: var(--muted-light);
  text-align: center;
  background: var(--surface-soft);
  border: 1px dashed var(--border);
  border-radius: 12px;
}

.slider-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--muted);
}

.slider-row strong {
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.camera-panel :deep(.el-slider) {
  margin: -4px 0 2px;
}

.panel-description {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
}

.record-status {
  display: inline-flex;
  gap: 8px;
  align-items: center;
  padding: 8px 10px;
  font-size: 11px;
  font-weight: 800;
  color: #b91c1c;
  letter-spacing: 0.1em;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 10px;
}

.record-status strong {
  margin-left: auto;
  font-size: 14px;
  letter-spacing: 0;
}

.record-dot {
  width: 8px;
  height: 8px;
  background: #ef4444;
  border-radius: 50%;
  animation: record-pulse 1.2s ease-in-out infinite;
}

.recorded-info {
  padding: 8px 10px;
  font-size: 12px;
  color: #047857;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  border-radius: 10px;
}

.record-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.panel-hint {
  margin: 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--muted-light);
}

.camera-footnote {
  display: flex;
  gap: 9px;
  align-items: flex-start;
  padding: 12px 16px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--muted);
  background: rgba(255, 255, 255, 0.6);
  border: 1px solid var(--border-soft);
  border-radius: 14px;
}

.camera-footnote .el-icon {
  flex: 0 0 auto;
  margin-top: 2px;
  color: var(--warning);
}

@keyframes record-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}

@media (max-width: 1120px) {
  .camera-layout {
    grid-template-columns: 1fr;
  }

  .camera-side {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 760px) {
  .camera-side {
    grid-template-columns: 1fr;
  }

  .camera-card,
  .camera-panel {
    padding: 14px;
  }

  .camera-stage {
    min-height: 230px;
  }

  .camera-meta {
    gap: 10px;
  }
}
</style>
