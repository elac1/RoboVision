<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search, Upload, UploadFilled } from '@element-plus/icons-vue'

import { datasetApi } from '@/api'
import { getErrorMessage } from '@/api/http'
import { useAuth } from '@/stores/auth'
import {
  formatDateTime,
  formatFileSize,
  formatNumber,
  formatVideoDuration,
  mediaUrl,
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

const uploadVisible = ref(false)
const uploadRef = ref(null)
const uploadFiles = ref([])
const selectedFile = ref(null)
const uploading = ref(false)
const uploadPercent = ref(0)
const uploadFormRef = ref(null)
const uploadForm = reactive({
  name: '',
  description: '',
})
const uploadRules = {
  name: [
    { required: true, message: '请输入数据集名称', trigger: 'blur' },
    { max: 120, message: '名称不能超过 120 个字符', trigger: 'blur' },
  ],
  description: [
    { max: 500, message: '描述不能超过 500 个字符', trigger: 'blur' },
  ],
}

const previewVisible = ref(false)
const previewDataset = ref(null)

const editVisible = ref(false)
const editingId = ref(null)
const savingEdit = ref(false)
const editFormRef = ref(null)
const editForm = reactive({
  name: '',
  description: '',
})
const editRules = {
  name: [
    { required: true, message: '请输入数据集名称', trigger: 'blur' },
    { max: 120, message: '名称不能超过 120 个字符', trigger: 'blur' },
  ],
  description: [
    { max: 500, message: '描述不能超过 500 个字符', trigger: 'blur' },
  ],
}

const allowedExtensions = ['.mp4', '.avi', '.mov', '.mkv', '.webm']
const maxUploadBytes = 200 * 1024 * 1024

function canManage(row) {
  return state.user?.role === 'admin' || row.uploaded_by === state.user?.id
}

async function fetchData() {
  loading.value = true
  try {
    const { data } = await datasetApi.list({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value.trim() || undefined,
    })
    items.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加载数据集失败'))
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchData()
}

function handleReset() {
  keyword.value = ''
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

function openUpload() {
  uploadVisible.value = true
}

function handleFileChange(uploadFile, uploadFiles) {
  selectedFile.value = uploadFile.raw || null
  uploadFiles.value = uploadFiles
  if (!uploadForm.name && uploadFile.name) {
    uploadForm.name = uploadFile.name.replace(/\.[^.]+$/, '').slice(0, 120)
  }
}

function handleExceed() {
  ElMessage.warning('一次只能上传一个视频文件，请先移除已选择的文件')
}

function handleRemove() {
  selectedFile.value = null
}

function resetUpload() {
  uploadRef.value?.clearFiles()
  uploadFiles.value = []
  selectedFile.value = null
  uploadPercent.value = 0
  uploading.value = false
  uploadForm.name = ''
  uploadForm.description = ''
  uploadFormRef.value?.clearValidate()
}

function validateSelectedFile(file) {
  if (!file) {
    ElMessage.warning('请选择一个视频文件')
    return false
  }
  const lowerName = file.name.toLowerCase()
  if (!allowedExtensions.some((extension) => lowerName.endsWith(extension))) {
    ElMessage.warning('仅支持 MP4、AVI、MOV、MKV、WebM 视频格式')
    return false
  }
  if (file.size > maxUploadBytes) {
    ElMessage.warning('单个视频文件不能超过 200 MB')
    return false
  }
  return true
}

async function submitUpload() {
  if (!uploadFormRef.value) {
    return
  }
  try {
    await uploadFormRef.value.validate()
  } catch {
    return
  }
  if (!validateSelectedFile(selectedFile.value)) {
    return
  }

  uploading.value = true
  uploadPercent.value = 0
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    formData.append('name', uploadForm.name.trim())
    formData.append('description', uploadForm.description.trim())
    await datasetApi.upload(formData, (event) => {
      if (event.total) {
        uploadPercent.value = Math.min(
          99,
          Math.round((event.loaded / event.total) * 100),
        )
      }
    })
    uploadPercent.value = 100
    ElMessage.success('数据集上传成功')
    uploadVisible.value = false
    page.value = 1
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '上传失败，请检查视频文件'))
  } finally {
    uploading.value = false
  }
}

function openPreview(row) {
  previewDataset.value = row
  previewVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  editForm.name = row.name
  editForm.description = row.description || ''
  editVisible.value = true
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
  savingEdit.value = true
  try {
    await datasetApi.update(editingId.value, {
      name: editForm.name.trim(),
      description: editForm.description.trim(),
    })
    ElMessage.success('数据集信息已更新')
    editVisible.value = false
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新数据集失败'))
  } finally {
    savingEdit.value = false
  }
}

async function removeDataset(row) {
  if (row.experiment_count > 0) {
    ElMessage.warning('该数据集仍有关联实验，请先删除相关实验')
    return
  }
  try {
    await ElMessageBox.confirm(
      `确定删除数据集“${row.name}”吗？视频文件也会一并删除。`,
      '删除数据集',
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
    await datasetApi.remove(row.id)
    ElMessage.success('数据集已删除')
    if (items.value.length === 1 && page.value > 1) {
      page.value -= 1
    }
    await fetchData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '删除数据集失败'))
  }
}

function goExperiments(row) {
  router.push({ path: '/experiments', query: { dataset_id: row.id } })
}

onMounted(async () => {
  await fetchData()
  if (route.query.upload === '1') {
    openUpload()
    await router.replace({ path: route.path })
  }
})
</script>

<template>
  <div class="page">
    <div class="page-heading">
      <div>
        <h2>数据集管理</h2>
        <p class="page-subtitle">
          上传与管理实验所需的视频数据集。系统会自动解析帧数、时长、分辨率和文件大小。
        </p>
      </div>
      <div class="page-actions">
        <el-button type="primary" @click="openUpload">
          <el-icon><Plus /></el-icon>
          上传数据集
        </el-button>
      </div>
    </div>

    <section class="surface-card">
      <div class="toolbar">
        <el-input
          v-model="keyword"
          class="search-input"
          placeholder="搜索数据集名称或原始文件名"
          clearable
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button @click="handleSearch">搜索</el-button>
        <el-button text @click="handleReset">重置</el-button>
        <div class="toolbar-spacer" />
        <span class="muted total-hint">共 {{ total }} 个数据集</span>
      </div>

      <div class="table-wrap">
        <el-table v-loading="loading" :data="items" row-key="id">
          <el-table-column label="数据集" min-width="230">
            <template #default="{ row }">
              <div class="dataset-name-cell">
                <span class="dataset-icon">
                  <el-icon><Film /></el-icon>
                </span>
                <div>
                  <strong>{{ row.name }}</strong>
                  <small :title="row.description || ''">
                    {{ row.description || '暂无描述' }}
                  </small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="视频信息" min-width="170">
            <template #default="{ row }">
              <div class="video-meta-cell">
                <span>{{ row.width }} × {{ row.height }}</span>
                <small>
                  {{ formatVideoDuration(row.duration_ms) }} ·
                  {{ formatNumber(row.frame_count) }} 帧
                </small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="文件大小" width="110">
            <template #default="{ row }">
              {{ formatFileSize(row.file_size) }}
            </template>
          </el-table-column>
          <el-table-column label="上传者" width="120">
            <template #default="{ row }">
              {{ row.uploader_name || '—' }}
            </template>
          </el-table-column>
          <el-table-column label="关联实验" width="100" align="center">
            <template #default="{ row }">
              <el-button
                v-if="row.experiment_count"
                link
                type="primary"
                @click="goExperiments(row)"
              >
                {{ row.experiment_count }} 次
              </el-button>
              <span v-else class="muted">0</span>
            </template>
          </el-table-column>
          <el-table-column label="上传时间" width="165">
            <template #default="{ row }">
              <span class="muted">{{ formatDateTime(row.created_at) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="175" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openPreview(row)">
                预览
              </el-button>
              <el-button
                link
                type="primary"
                :disabled="!canManage(row)"
                @click="openEdit(row)"
              >
                编辑
              </el-button>
              <el-button
                link
                type="danger"
                :disabled="!canManage(row)"
                @click="removeDataset(row)"
              >
                删除
              </el-button>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty-state">
              <strong>还没有数据集</strong>
              <p>上传一个视频，开始第一次视觉实验。</p>
              <el-button type="primary" plain @click="openUpload">
                <el-icon><Upload /></el-icon>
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
      v-model="uploadVisible"
      title="上传数据集"
      width="580px"
      :close-on-click-modal="false"
      @closed="resetUpload"
    >
      <el-form
        ref="uploadFormRef"
        :model="uploadForm"
        :rules="uploadRules"
        label-position="top"
      >
        <el-form-item label="视频文件" required>
          <el-upload
            ref="uploadRef"
            v-model:file-list="uploadFiles"
            drag
            :auto-upload="false"
            :limit="1"
            accept=".mp4,.avi,.mov,.mkv,.webm,video/*"
            :on-change="handleFileChange"
            :on-exceed="handleExceed"
            :on-remove="handleRemove"
          >
            <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
            <div class="el-upload__text">
              拖拽视频到此处，或 <em>点击选择</em>
            </div>
            <template #tip>
              <div class="el-upload__tip">
                支持 MP4、AVI、MOV、MKV、WebM，单个文件不超过 200 MB。
              </div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="数据集名称" prop="name">
          <el-input
            v-model="uploadForm.name"
            placeholder="例如：园区行人检测样本"
            maxlength="120"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="uploadForm.description"
            type="textarea"
            :rows="3"
            placeholder="记录视频来源、场景和用途（可选）"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
        <el-progress
          v-if="uploading || uploadPercent > 0"
          :percentage="uploadPercent"
          :stroke-width="8"
          :status="uploadPercent === 100 ? 'success' : ''"
          style="margin-bottom: 16px"
        />
      </el-form>
      <template #footer>
        <el-button :disabled="uploading" @click="uploadVisible = false">
          取消
        </el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">
          上传并解析视频
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="previewVisible"
      :title="previewDataset?.name || '数据集预览'"
      width="860px"
      destroy-on-close
      class="preview-dialog"
    >
      <div v-if="previewDataset" class="preview-layout">
        <div class="preview-video">
          <video
            v-if="previewDataset.video_url"
            :src="mediaUrl(previewDataset.video_url)"
            controls
            preload="metadata"
            playsinline
          />
        </div>
        <div class="preview-meta">
          <div>
            <span>原始文件</span>
            <strong>{{ previewDataset.original_filename }}</strong>
          </div>
          <div>
            <span>分辨率</span>
            <strong>{{ previewDataset.width }} × {{ previewDataset.height }}</strong>
          </div>
          <div>
            <span>视频帧数</span>
            <strong>{{ formatNumber(previewDataset.frame_count) }} 帧</strong>
          </div>
          <div>
            <span>视频时长</span>
            <strong>{{ formatVideoDuration(previewDataset.duration_ms) }}</strong>
          </div>
          <div>
            <span>文件大小</span>
            <strong>{{ formatFileSize(previewDataset.file_size) }}</strong>
          </div>
          <div>
            <span>上传者</span>
            <strong>{{ previewDataset.uploader_name || '—' }}</strong>
          </div>
        </div>
        <p v-if="previewDataset.description" class="preview-description">
          {{ previewDataset.description }}
        </p>
      </div>
    </el-dialog>

    <el-dialog
      v-model="editVisible"
      title="编辑数据集"
      width="500px"
      :close-on-click-modal="false"
    >
      <el-form
        ref="editFormRef"
        :model="editForm"
        :rules="editRules"
        label-position="top"
      >
        <el-form-item label="数据集名称" prop="name">
          <el-input
            v-model="editForm.name"
            maxlength="120"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="savingEdit" @click="editVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="savingEdit"
          @click="submitEdit"
        >
          保存修改
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.total-hint {
  font-size: 12px;
}

.dataset-name-cell {
  display: flex;
  gap: 11px;
  align-items: center;
  min-width: 0;
}

.dataset-icon {
  display: grid;
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  color: #0284c7;
  place-items: center;
  background: #e0f2fe;
  border-radius: 10px;
}

.dataset-name-cell > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.dataset-name-cell strong {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dataset-name-cell small {
  overflow: hidden;
  font-size: 11px;
  color: var(--muted-light);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.video-meta-cell {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.video-meta-cell span {
  font-weight: 500;
}

.video-meta-cell small {
  font-size: 11px;
  color: var(--muted);
}

.preview-dialog {
  max-width: 94vw;
}

.preview-layout {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.preview-video {
  overflow: hidden;
  background: #0b1220;
  border-radius: 14px;
}

.preview-video video {
  display: block;
  width: 100%;
  max-height: 460px;
  background: #000;
}

.preview-meta {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.preview-meta div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 11px 12px;
  background: #f8fafc;
  border: 1px solid var(--border-soft);
  border-radius: 10px;
}

.preview-meta span {
  font-size: 11px;
  color: var(--muted);
}

.preview-meta strong {
  font-size: 13px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.preview-description {
  padding: 12px 14px;
  margin: 0;
  font-size: 13px;
  color: var(--muted);
  background: #f8fafc;
  border-radius: 10px;
}

@media (max-width: 640px) {
  .preview-meta {
    grid-template-columns: 1fr 1fr;
  }
}
</style>

