<template>
  <div>
    <!-- 文件预览卡片 -->
    <div v-if="uploadedFiles.length > 0" class="file-preview-area">
      <div class="file-preview-header">
        <span class="file-count">已选 {{ uploadedFiles.length }} 个文件</span>
        <button class="clear-all-btn" @click="clearAllFiles" title="清空所有文件">
          清空
        </button>
      </div>
      <div class="file-preview-list">
        <div
          v-for="(file, index) in uploadedFiles"
          :key="file.id"
          class="file-preview-card"
          :class="{ 'upload-success': file.status === 'success', 'upload-error': file.status === 'error' }"
        >
          <FileIcon :filename="file.name" />
          <div class="file-info">
            <div class="file-name" :title="file.name">{{ file.name }}</div>
            <div class="file-meta">
              <span class="file-type">{{ file.type }}</span>
              <span class="file-size">{{ formatFileSize(file.size) }}</span>
            </div>
            <div v-if="file.status === 'uploading'" class="upload-progress">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: file.progress + '%' }"></div>
              </div>
              <span class="progress-text">{{ file.progress }}%</span>
            </div>
            <div v-else-if="file.status === 'success'" class="upload-status success">
              <span>✓ 上传成功</span>
            </div>
            <div v-else-if="file.status === 'error'" class="upload-status error">
              <span>✗ 上传失败</span>
            </div>
          </div>
          <button
            v-if="file.status !== 'uploading'"
            class="file-remove-btn"
            @click="removeFile(index)"
            title="移除文件"
          >
            ✕
          </button>
        </div>
      </div>
    </div>

    <!-- 输入区 · 砚台 -->
    <div class="chat-input" role="form" aria-label="消息输入">
      <el-input
        v-model="inputText"
        :rows="3"
        type="textarea"
        resize="none"
        maxlength="1000"
        show-word-limit
        placeholder="以笔述意，描绘你的教学思路、目标、课堂时长、学生学段…"
        @keydown.enter.exact="handleEnterKey"
        @compositionstart="isComposing = true"
        @compositionend="isComposing = false"
      />
      <div class="input-toolbar">
        <div class="left-tools">
          <el-upload
            class="upload"
            :show-file-list="false"
            :auto-upload="false"
            :on-change="handleFileSelect"
          >
            <el-button text size="small">
              附加教学资料
            </el-button>
          </el-upload>
          <el-button
            text
            size="small"
            :class="{ 'voice-recognizing': isVoiceRecognizing }"
            @click="toggleVoiceInput"
          >
            {{ isVoiceRecognizing ? '停止录音' : '语音输入' }}
          </el-button>
          <div class="knowledge-selector">
            <el-select
              v-model="knowledgeSource"
              size="small"
              class="ink-select"
              popper-class="ink-select-dropdown"
              placeholder="知识库"
              style="width: 130px;"
            >
              <el-option label="系统知识库" value="system" />
              <el-option label="个人知识库" value="personal" />
              <el-option label="全部知识库" value="all" />
              <el-option label="不使用" value="none" />
            </el-select>
            <el-select
              v-if="knowledgeSource === 'personal' || knowledgeSource === 'all'"
              v-model="selectedLibraryId"
              size="small"
              class="ink-select"
              popper-class="ink-select-dropdown"
              placeholder="选择知识库"
              style="width: 180px; margin-left: 4px;"
              clearable
            >
              <el-option
                v-for="lib in personalLibraries"
                :key="lib.id"
                :label="lib.name"
                :value="lib.id"
              />
            </el-select>
          </div>
          <div class="skill-selector">
            <el-select
              v-model="skillMode"
              size="small"
              class="ink-select"
              popper-class="ink-select-dropdown"
              placeholder="功能模式"
              style="width: 120px;"
              clearable
            >
              <el-option label="默认对话" :value="null" />
              <el-option label="家长沟通" value="parent_comm" />
              <el-option label="错题分析" value="error_analysis" />
            </el-select>
          </div>
        </div>
        <div class="right-tools">
          <button
            class="send-btn"
            :class="{ disabled: !canSend }"
            :disabled="!canSend"
            aria-label="发送消息"
            @click="handleSend"
          >
            {{ sendLoading ? '发送中…' : '落笔' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { fileApi, knowledgeApi } from '../../api'
import { getFileTypeLabel, formatFileSize } from '../../utils/format'
import FileIcon from '../FileIcon.vue'

const props = defineProps({
  currentSessionId: { type: String, default: null },
  sendLoading: { type: Boolean, default: false },
  knowledgeSelection: { type: Object, default: () => ({ knowledge_source: 'system', library_id: null }) },
})

const emit = defineEmits(['send', 'session-created'])

const inputText = ref('')
const uploadedFiles = ref([])
const isVoiceRecognizing = ref(false)
const voiceRecognition = ref(null)
const isComposing = ref(false)

const knowledgeSource = ref('system')
const selectedLibraryId = ref(null)
const personalLibraries = ref([])
const skillMode = ref(null)

watch(() => props.knowledgeSelection, (selection) => {
  knowledgeSource.value = selection.knowledge_source || 'system'
  selectedLibraryId.value = selection.library_id || null
}, { immediate: true })

const canSend = computed(() => {
  return (inputText.value.trim() || uploadedFiles.value.length > 0) && !props.sendLoading
})

const fetchPersonalLibraries = async () => {
  try {
    const res = await knowledgeApi.getLibraries()
    personalLibraries.value = res.data?.libraries || []
  } catch {
    personalLibraries.value = []
  }
}

onMounted(() => {
  fetchPersonalLibraries()
})

// getFileTypeLabel and formatFileSize imported from utils/format.js

const removeFile = (index) => {
  uploadedFiles.value.splice(index, 1)
}

const clearAllFiles = () => {
  uploadedFiles.value = []
}

const handleFileSelect = async (file) => {
  const fileObj = {
    id: Date.now(),
    file: file.raw,
    name: file.name,
    size: file.size || 0,
    type: getFileTypeLabel(file.name),
    progress: 0,
    status: 'uploading',
    uploadedId: null,
  }

  uploadedFiles.value.push(fileObj)
  const fileIndex = uploadedFiles.value.length - 1
  const fd = new FormData()
  fd.append('file', file.raw)
  if (props.currentSessionId) {
    fd.append('session_id', props.currentSessionId)
  }

  try {
    const uploadRes = await fileApi.upload(fd, {
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total) {
          uploadedFiles.value[fileIndex].progress = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          )
        }
      }
    })
    uploadedFiles.value[fileIndex].uploadedId = uploadRes.data?.id
    uploadedFiles.value[fileIndex].status = 'success'
    uploadedFiles.value[fileIndex].progress = 100
    ElMessage.success(`${file.name} 上传成功`)

    if (!props.currentSessionId && uploadRes.data?.session_id) {
      emit('session-created', uploadRes.data.session_id)
    }
  } catch (error) {
    uploadedFiles.value[fileIndex].status = 'error'
    ElMessage.error(`${file.name} 上传失败，请重试`)
  }
}

const toggleVoiceInput = () => {
  if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
    ElMessage.warning('您的浏览器不支持语音识别功能，请使用Chrome等现代浏览器')
    return
  }

  if (isVoiceRecognizing.value) {
    stopVoiceInput()
    return
  }

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  voiceRecognition.value = new SpeechRecognition()
  voiceRecognition.value.continuous = false
  voiceRecognition.value.interimResults = false
  voiceRecognition.value.lang = 'zh-CN'

  isVoiceRecognizing.value = true
  ElMessage.info('请开始说话...')

  voiceRecognition.value.onresult = (event) => {
    const transcript = event.results[0][0].transcript
    inputText.value = transcript
    ElMessage.success('语音识别完成')
    isVoiceRecognizing.value = false
  }

  voiceRecognition.value.onerror = () => {
    ElMessage.error('语音识别失败，请重试')
    isVoiceRecognizing.value = false
  }

  voiceRecognition.value.onend = () => {
    isVoiceRecognizing.value = false
  }

  voiceRecognition.value.start()
}

const stopVoiceInput = () => {
  if (voiceRecognition.value) {
    voiceRecognition.value.stop()
    voiceRecognition.value = null
  }
  isVoiceRecognizing.value = false
  ElMessage.info('语音识别已停止')
}

const handleEnterKey = (e) => {
  if (isComposing.value) return
  e.preventDefault()
  handleSend()
}

const handleSend = () => {
  const content = inputText.value.trim()
  if (!content && uploadedFiles.value.length === 0) return

  const uploadingFiles = uploadedFiles.value.filter(f => f.status === 'uploading')
  if (uploadingFiles.length > 0) {
    ElMessage.warning('有文件正在上传中，请稍候...')
    return
  }

  const successFiles = uploadedFiles.value.filter(f => f.status === 'success')

  emit('send', {
    content,
    files: successFiles.map(f => ({
      id: f.uploadedId,
      name: f.name,
      size: f.size,
      type: f.type,
    })),
    fileIds: successFiles.map(f => f.uploadedId).filter(Boolean),
    knowledgeSource: knowledgeSource.value,
    libraryId: selectedLibraryId.value,
    skillMode: skillMode.value,
  })

  inputText.value = ''
  clearAllFiles()
}
</script>

<style scoped>
/* ── File Preview ── */
.file-preview-area {
  padding: 4px 0;
  border-top: 1px solid var(--border-color);
}

.file-preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
  padding: 0 4px;
}

.file-count {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.clear-all-btn {
  padding: 2px 8px;
  font-size: 11px;
  color: var(--cinnabar);
  background: transparent;
  border: 1px solid var(--cinnabar);
  border-radius: 4px;
  cursor: pointer;
  transition: var(--transition);
}

.clear-all-btn:hover {
  background: var(--cinnabar);
  color: #fff;
}

.file-preview-list {
  display: flex;
  flex-direction: row;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 4px;
}

.file-preview-list::-webkit-scrollbar {
  height: 4px;
}

.file-preview-list::-webkit-scrollbar-track {
  background: var(--bg-overlay);
  border-radius: 2px;
}

.file-preview-list::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 2px;
}

.file-preview-list::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}

.file-preview-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  transition: var(--transition);
  position: relative;
  flex-shrink: 0;
  min-width: 180px;
  max-width: 240px;
}

.file-preview-card.upload-success {
  border-color: var(--jade);
  background: rgba(91, 140, 90, 0.05);
}

.file-preview-card.upload-error {
  border-color: var(--cinnabar);
  background: rgba(197, 61, 67, 0.05);
}

.file-info {
  flex: 1;
  min-width: 0;
}

.file-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-black);
  margin-bottom: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.file-type {
  padding: 1px 6px;
  background: var(--indigo-glow);
  color: var(--indigo);
  border-radius: 3px;
  font-weight: 500;
  font-size: 10px;
}

.file-size {
  color: var(--text-secondary);
}

.upload-progress {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

.progress-bar {
  flex: 1;
  height: 3px;
  background: var(--bg-overlay);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--cinnabar);
  border-radius: 2px;
  transition: width 0.3s ease;
}

.progress-text {
  font-size: 11px;
  color: var(--text-muted);
  min-width: 32px;
  text-align: right;
}

.upload-status {
  font-size: 11px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 4px;
}

.upload-status.success {
  color: var(--jade);
}

.upload-status.error {
  color: var(--cinnabar);
}

.file-remove-btn {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 18px;
  height: 18px;
  border: none;
  background: var(--bg-overlay);
  color: var(--text-muted);
  border-radius: 50%;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  transition: var(--transition);
}

.file-remove-btn:hover {
  background: var(--cinnabar);
  color: #fff;
}

/* ── Input · 砚台 ── */
.chat-input {
  margin-top: 6px;
  padding-top: 6px;
  border-top: 1px solid var(--border-color);
}

.input-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 4px;
}

.left-tools {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
}

.knowledge-selector {
  display: flex;
  align-items: center;
  margin-left: 8px;
}

.skill-selector {
  display: flex;
  align-items: center;
  margin-left: 8px;
}

.send-btn {
  background: var(--cinnabar);
  border: none;
  color: #fff;
  padding: 8px 24px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 2px;
}

.send-btn:hover:not(.disabled) {
  background: var(--cinnabar-light);
  transform: translateY(-1px);
}

.send-btn.disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* 语音识别状态 */
.voice-recognizing {
  color: var(--cinnabar) !important;
  font-weight: 700;
  animation: pulse 1.2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.6; }
}
</style>
