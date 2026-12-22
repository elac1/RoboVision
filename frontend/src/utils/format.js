export const STATUS_META = {
  pending: { label: '待执行', color: '#64748b', bg: '#e2e8f0' },
  running: { label: '运行中', color: '#0369a1', bg: '#e0f2fe' },
  completed: { label: '已完成', color: '#047857', bg: '#d1fae5' },
  failed: { label: '失败', color: '#b91c1c', bg: '#fee2e2' },
}

export const ALGORITHM_OPTIONS = [
  {
    value: 'yolo',
    label: 'YOLO 目标检测',
    shortLabel: 'YOLO',
    description: '逐帧检测目标类别、置信度和检测框',
  },
  {
    value: 'yolo_bytetrack',
    label: 'YOLO + ByteTrack 多目标跟踪',
    shortLabel: 'YOLO + ByteTrack',
    description: '在检测基础上关联跨帧目标，分配 Track ID',
  },
]

export function algorithmLabel(value) {
  return (
    ALGORITHM_OPTIONS.find((item) => item.value === value)?.shortLabel || value
  )
}

export function formatDateTime(value) {
  if (!value) {
    return '—'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return String(value)
  }
  const pad = (part) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate(),
  )} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(
    date.getSeconds(),
  )}`
}

export function formatDuration(milliseconds) {
  if (
    milliseconds === null ||
    milliseconds === undefined ||
    !Number.isFinite(Number(milliseconds)) ||
    Number(milliseconds) < 0
  ) {
    return '—'
  }
  const value = Number(milliseconds)
  if (value < 1000) {
    return `${value} ms`
  }
  const roundedSeconds = Math.round(value / 1000)
  if (roundedSeconds < 60) {
    return `${(value / 1000).toFixed(1)} s`
  }
  const minutes = Math.floor(roundedSeconds / 60)
  const seconds = roundedSeconds % 60
  return `${minutes} 分 ${seconds} 秒`
}

export function formatVideoDuration(milliseconds) {
  const totalSeconds = Math.max(0, Math.round((milliseconds || 0) / 1000))
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

export function formatFileSize(bytes) {
  if (!bytes) {
    return '0 B'
  }
  const units = ['B', 'KB', 'MB', 'GB']
  let size = bytes
  let index = 0
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024
    index += 1
  }
  return `${size >= 100 ? size.toFixed(0) : size.toFixed(1)} ${units[index]}`
}

export function formatNumber(value) {
  return Number(value || 0).toLocaleString('zh-CN')
}

export function percent(part, total) {
  if (!total) {
    return 0
  }
  return Math.min(100, Math.round((part / total) * 100))
}

export function mediaUrl(path) {
  if (!path) {
    return ''
  }
  const token = localStorage.getItem('rv_token') || ''
  const separator = path.includes('?') ? '&' : '?'
  return `${path}${separator}token=${encodeURIComponent(token)}`
}

export function formatBytesLimit(bytes) {
  return `${Math.round(bytes / 1024 / 1024)} MB`
}
