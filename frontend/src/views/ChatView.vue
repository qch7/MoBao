<template>
  <div class="chat-page">
    <section class="chat-layout">
      <!-- 会话列表 · 书签 -->
      <aside class="chat-sessions glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">卷</span>
            <span>对话卷宗</span>
          </div>
          <el-button
            size="small"
            class="new-session-btn"
            @click="createNewSession"
          >
            新建
          </el-button>
        </div>

        <el-scrollbar class="session-list">
          <EmptyStateArt
            v-if="sessions.length === 0 && !loading.sessions"
            size="compact"
            :show-image="false"
            :description="'\u6682\u65e0\u5377\u5b97\uff0c\u5148\u4ece\u53f3\u4fa7\u63d0\u7b14\u5f00\u59cb\u3002'"
          />
          <el-skeleton
            v-else-if="loading.sessions"
            animated
            :count="3"
          >
            <template #template>
              <div class="session-item skeleton-item" />
            </template>
          </el-skeleton>
          <div
            v-else
            v-for="s in sessions"
            :key="s.id"
            class="session-item"
            :class="{ active: s.id === currentSessionId }"
            @click="openSession(s.id)"
          >
            <div class="session-marker"></div>
            <div class="session-info">
              <div class="session-head">
                <div class="session-title">
                  <span class="session-title-text">{{ s.title || '未命名卷宗' }}</span>
                  <span v-if="s.is_pinned" class="pin-badge">置顶</span>
                </div>
                <div class="session-actions" @click.stop>
                  <el-dropdown
                    trigger="click"
                    @command="(cmd) => handleSessionCommand(cmd, s)"
                  >
                    <el-button
                      text
                      size="small"
                      class="session-more-btn"
                      :icon="MoreFilled"
                      @click.stop
                    />
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="togglePin">
                          {{ s.is_pinned ? '取消置顶' : '置顶' }}
                        </el-dropdown-item>
                        <el-dropdown-item command="rename">重命名</el-dropdown-item>
                        <el-dropdown-item command="delete" divided class="danger-item">删除</el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </div>
              </div>
              <div class="session-meta">
                <span class="session-time">{{ s.displayTime || '刚刚' }}</span>
                <span class="tag" v-if="s.stage">{{ humanizeStage(s.stage) }}</span>
              </div>
            </div>
          </div>
        </el-scrollbar>
      </aside>

      <!-- 对话 · 信笺 -->
      <section class="chat-main">
        <div class="chat-panel glass-card">
          <div class="section-header">
            <div class="title-wrap serif">
              <span class="header-seal">笔</span>
              <span>与教学智能体对话</span>
            </div>
            <div class="header-meta">
              <span v-if="currentSessionId" class="session-id">卷宗 #{{ currentSessionId?.slice(0, 8) }}</span>
              <span
                v-if="intentSummary"
                class="intent-badge"
              >
                ✓ 已识别意图
              </span>
            </div>
          </div>

          <el-scrollbar class="chat-messages" ref="messageScrollRef">
            <EmptyStateArt
              v-if="messages.length === 0 && !loading.messages"
              class="chat-empty"
              size="lg"
              :show-image="false"
              :title="'\u8bf7\u5728\u4e0b\u65b9\u843d\u7b14\uff0c\u63cf\u7ed8\u4f60\u7684\u6559\u5b66\u601d\u8def'"
              :description="'\u4f8b\u5982\uff1a\u6211\u60f3\u7ed9\u9ad8\u4e00\u5b66\u751f\u4e0a\u4e00\u5802\u5173\u4e8e\u4e8c\u6b21\u51fd\u6570\u56fe\u50cf\u7684 45 \u5206\u949f\u8bfe\u3002'"
            />
            <div
              v-for="(msg, index) in messages"
              :key="index"
              class="chat-message"
              :class="msg.role"
            >
              <div class="avatar-wrap">
                <div class="avatar" :class="msg.role">
                <span v-if="msg.role === 'user'" class="avatar-char serif">师</span>
                <span v-else class="avatar-char serif">墨</span>
              </div>
              </div>
              <div class="bubble">
                <div class="bubble-meta">
                  <span class="name serif">
                    {{ msg.role === 'user' ? '教师' : '教学智能体' }}
                  </span>
                  <span class="time">{{ msg.time }}</span>
                </div>
                <details v-if="msg.role === 'assistant' && msg.reasoning" class="reasoning-details" :open="msg.reasoningOpen">
                  <summary>思考过程</summary>
                  <div class="reasoning-content markdown-body" v-html="renderMarkdown(msg.reasoning)" />
                </details>
                <div
                  v-if="msg.role === 'assistant' && msg.content"
                  class="bubble-content markdown-body"
                  v-html="renderMarkdown(typeof msg.content === 'string' ? msg.content : msg.content?.text || '')"
                />
                <div v-else class="bubble-content">
                  <p>{{ typeof msg.content === 'string' ? msg.content : msg.content?.text }}</p>
                </div>
                <div
                  v-if="msg.role === 'assistant' && ((msg.toolSources && msg.toolSources.length) || msg.toolSummary)"
                  class="bubble-tools"
                >
                  <div v-if="msg.toolSources && msg.toolSources.length" class="bubble-tool-tags">
                    <span
                      v-for="tool in msg.toolSources"
                      :key="tool"
                      class="bubble-tool-tag"
                    >
                      {{ toolLabelMap[tool] || tool }}
                    </span>
                  </div>
                  <div v-if="msg.toolSummary" class="bubble-tool-summary">
                    {{ msg.toolSummary }}
                  </div>
                </div>
                <div v-if="msg.files && msg.files.length > 0" class="bubble-files">
                  <div class="bubble-files-header">
                    <span class="bubble-files-title">📎 附件 ({{ msg.files.length }})</span>
                  </div>
                  <div class="bubble-files-list">
                    <div
                      v-for="file in msg.files"
                      :key="file.id"
                      class="bubble-file-item"
                    >
                      <FileIcon :filename="file.name" />
                      <div class="bubble-file-info">
                        <div class="bubble-file-name">{{ file.name }}</div>
                        <div class="bubble-file-meta">
                          <span>{{ file.type }}</span>
                          <span>{{ formatFileSize(file.size) }}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
            <div v-if="loading.reply" class="assistant-typing">
              <div class="typing-dots">
                <span></span><span></span><span></span>
              </div>
              <span>智能体正在构思回复…</span>
            </div>
          </el-scrollbar>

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
          <div class="chat-input">
            <el-input
              v-model="inputText"
              :rows="3"
              type="textarea"
              resize="none"
              maxlength="1000"
              show-word-limit
              placeholder="以笔述意，描绘你的教学思路、目标、课堂时长、学生学段…"
              @keyup.enter.exact.prevent="handleSend"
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
                  @click="startVoiceInput"
                >
                    {{ isVoiceRecognizing ? '停止录音' : '语音输入' }}
                </el-button>
              </div>
              <div class="right-tools">
                <button
                  class="send-btn"
                  :class="{ disabled: !inputText.trim() || loading.send }"
                  :disabled="!inputText.trim() || loading.send"
                  @click="handleSend"
                >
                  {{ loading.send ? '发送中…' : '落笔' }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 右侧：教学意图 -->
        <aside class="chat-side glass-card">
          <div class="section-header">
            <div class="title-wrap serif">
              <span class="header-seal">意</span>
              <span>意图与课件</span>
            </div>
          </div>

          <el-skeleton v-if="loading.intent" animated :rows="4" />
          <template v-else>
            <div v-if="intentSummary" class="intent-card">
              <h4 class="serif">教学意图概览</h4>
              <p class="intent-text">{{ intentSummary }}</p>
              <div class="intent-seal">意</div>
            </div>
            <div v-if="agentStage || nextBestAction || latestToolSummary" class="intent-card agent-tools-panel">
              <h4 class="serif">Agent 状态</h4>
              <p v-if="agentStage" class="intent-text">阶段：{{ agentStage }}</p>
              <p v-if="nextBestAction" class="intent-text">下一步：{{ nextBestAction }}</p>
              <p v-if="latestToolSummary" class="agent-tool-summary">{{ latestToolSummary }}</p>
              <div v-if="latestToolSources.length" class="bubble-tool-tags">
                <span v-for="tool in latestToolSources" :key="tool" class="bubble-tool-tag">{{ toolLabelMap[tool] || tool }}</span>
              </div>
            </div>
            <EmptyStateArt
              v-if="!intentSummary && !agentStage && !nextBestAction && !latestToolSummary"
              class="intent-empty"
              size="md"
              :description="'\u5b8c\u6210\u4e00\u8f6e\u63cf\u8ff0\u540e\uff0c\u7cfb\u7edb\u4f1a\u81ea\u52a8\u6790\u53d6\u6559\u5b66\u610f\u56fe\u3002'"
            />
          </template>

          <div class="ink-divider-side"></div>

          <div class="courseware-actions">
            <h4 class="serif">课件生成</h4>
            <p class="desc">
              对教学设计满意后，可一键生成 PPT、教案和互动小游戏。
            </p>
            <el-button
              type="success"
              :disabled="!currentSessionId"
              @click="handleGenerateCourseware"
            >
              前往生成
            </el-button>
          </div>
        </aside>
      </section>
    </section>
  <!-- Live2D 数字人组件 -->
    <Live2DCharacter
      ref="live2dRef"
      model-path="/public/models/Haru/Haru.model3.json"
      position="bottom-right"
      tts-api-url="/api/tts"
      :width="200"
      :height="400"
      :bottom="20"
      :left="20"
      :show-controls="false"
      :auto-blink="true"
      :enable-lip-sync="true"
      theme="light"
      greeting="你好呀~ 有什么可以帮你的吗？"
      @ready="onCharacterReady"
    />
  </div>
</template>

<script setup>
import { onMounted, ref, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { MoreFilled } from '@element-plus/icons-vue'
import { chatApi, fileApi, coursewareApi } from '../api'
import { renderMarkdown } from '../utils/renderMarkdown'
import FileIcon from '../components/FileIcon.vue'
import EmptyStateArt from '../components/EmptyStateArt.vue'
import { Live2DCharacter } from '../components/Live2D'

const route = useRoute()
const router = useRouter()

const sessions = ref([])
const messages = ref([])
const currentSessionId = ref(null)
const intentSummary = ref('')
const agentStage = ref('')
const nextBestAction = ref('')
const latestToolSummary = ref('')
const latestToolSources = ref([])
const inputText = ref('')
const uploadedFiles = ref([])
const messageScrollRef = ref(null)
const isVoiceRecognizing = ref(false)
const voiceRecognition = ref(null)

const loading = ref({
  sessions: false,
  messages: false,
  send: false,
  reply: false,
  intent: false,
  courseware: false,
})

const toolLabelMap = {
  search_uploaded_files: '附件检索',
  web_search: '网页搜索',
  search_pdf_pages: 'PDF检索',
  inspect_pdf_page_image: '页面读图',
}

const getFileTypeLabel = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  const typeMap = {
    pdf: 'PDF',
    doc: 'Word',
    docx: 'Word',
    ppt: 'PPT',
    pptx: 'PPT',
    xls: 'Excel',
    xlsx: 'Excel',
    txt: '文本',
    jpg: '图片',
    jpeg: '图片',
    png: '图片',
    gif: '图片',
    mp4: '视频',
    avi: '视频',
    mp3: '音频',
    wav: '音频',
  }
  return typeMap[ext] || '文件'
}

const formatFileSize = (bytes) => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

const formatMessageTime = (timestamp) => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleTimeString()
}

const formatSessionTime = (timestamp) => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) return ''

  const now = new Date()
  const sameYear = date.getFullYear() === now.getFullYear()
  const sameDay = date.toDateString() === now.toDateString()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)

  const timeText = date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

  if (sameDay) return `\u4eca\u5929 ${timeText}`
  if (date.toDateString() === yesterday.toDateString()) return `\u6628\u5929 ${timeText}`

  return date.toLocaleDateString('zh-CN', {
    ...(sameYear ? {} : { year: 'numeric' }),
    month: '2-digit',
    day: '2-digit',
  }).replace(/\//g, '-') + ` ${timeText}`
}

const humanizeStage = (stage) => {
  const stageMap = {
    idle: '待开始',
    clarifying: '澄清中',
    analyzing_resources: '资料解析',
    designing: '设计中',
    awaiting_confirmation: '待确认',
    generating: '可生成',
    completed: '已完成',
  }
  return stageMap[stage] || stage || '澄清中'
}

const toArray = (value) => {
  if (Array.isArray(value)) return value
  if (!value) return []
  return [value]
}

const updateAgentState = (data = {}) => {
  agentStage.value = data.current_stage || ''
  nextBestAction.value = data.next_best_action || ''
  latestToolSummary.value = data.tool_summary || ''
  latestToolSources.value = Array.isArray(data.tool_sources) ? data.tool_sources : []
}

const removeFile = (index) => {
  uploadedFiles.value.splice(index, 1)
}

const clearAllFiles = () => {
  uploadedFiles.value = []
}

const scrollToBottom = async () => {
  await nextTick()
  const wrap = messageScrollRef.value
  if (wrap && wrap.wrapRef) {
    wrap.wrapRef.scrollTop = wrap.wrapRef.scrollHeight
  }
}

const fetchSessions = async () => {
  loading.value.sessions = true
  try {
    const res = await chatApi.getSessions()
    sessions.value = (res.data || []).map((session) => ({
      ...session,
      displayTime: formatSessionTime(session.updated_at || session.created_at),
    }))
  } catch (e) {
    ElMessage.error('获取卷宗列表失败')
  } finally {
    loading.value.sessions = false
  }
}

const fetchSessionDetail = async (id) => {
  if (!id) return
  loading.value.messages = true
  loading.value.intent = true
  try {
    const [msgRes, intentRes] = await Promise.all([
      chatApi.getSession(id),
      chatApi.getIntent(id).catch(() => null),
    ])
    const rawMessages = msgRes.data?.messages || []
    console.log('原始消息数据:', msgRes)
    const normalizedMessages = rawMessages.map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      reasoning: m.reasoning || '',
      time: m.time || formatMessageTime(m.timestamp),
      attachments: toArray(m.attachments),
      files: toArray(m.files),
      toolSources: toArray(m.tool_sources),
      toolSummary: m.tool_summary || '',
    }))

    const fileIds = [
      ...new Set(
        normalizedMessages
          .flatMap((m) => m.attachments || [])
          .filter(Boolean)
      )
    ]

    if (fileIds.length > 0) {
      const fileRes = await fileApi.getBatch(fileIds).catch(() => ({ data: [] }))
      const fileList = fileRes.data || []
      const fileMap = new Map(fileList.map((f) => [f.id, f]))
      normalizedMessages.forEach((m) => {
        if (m.files && m.files.length > 0) return
        m.files = (m.attachments || []).map((fid) => {
          const f = fileMap.get(fid)
          if (!f) {
            return { id: fid, name: fid, size: 0, type: '文件' }
          }
          return {
            id: f.id,
            name: f.filename,
            size: f.file_size ?? 0,
            type: f.file_type || getFileTypeLabel(f.filename),
          }
        })
      })
    }

    messages.value = normalizedMessages
    // intent 接口返回的是原始 TeachingIntent 对象，与 sendMessage 一致
    if (intentRes?.data) {
      const intent = intentRes.data
      const parts = []
      if (intent.subject) parts.push(`学科: ${intent.subject}`)
      if (intent.topic) parts.push(`主题: ${intent.topic}`)
      if (intent.grade_level) parts.push(`学段: ${intent.grade_level}`)
      if (intent.duration) parts.push(`时长: ${intent.duration}`)
      intentSummary.value = parts.join(' | ') || ''
    } else {
      intentSummary.value = ''
    }
    updateAgentState(msgRes.data || {})
    await scrollToBottom()
  } catch (e) {
    ElMessage.error('获取卷宗详情失败')
  } finally {
    loading.value.messages = false
    loading.value.intent = false
  }
}

const openSession = (id) => {
  if (!id) return
  currentSessionId.value = id
  router.push({ name: 'ChatSession', params: { sessionId: id } })
  fetchSessionDetail(id)
}

const createNewSession = () => {
  currentSessionId.value = null
  messages.value = []
  intentSummary.value = ''
  agentStage.value = ''
  nextBestAction.value = ''
  latestToolSummary.value = ''
  latestToolSources.value = []
  router.push({ name: 'Chat' })
}

const handleSessionCommand = async (command, session) => {
  if (!session?.id) return
  try {
    if (command === 'togglePin') {
      await chatApi.updateSession(session.id, { is_pinned: !session.is_pinned })
      await fetchSessions()
      return
    }

    if (command === 'rename') {
      const { value } = await ElMessageBox.prompt(
        '请输入新的卷宗名称',
        '重命名',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          inputValue: session.title || '',
          inputValidator: (val) => (val && val.trim().length > 0) || '名称不能为空',
        }
      )
      const title = value?.trim()
      if (!title) return
      await chatApi.updateSession(session.id, { title })
      await fetchSessions()
      ElMessage.success('已重命名')
      return
    }

    if (command === 'delete') {
      await ElMessageBox.confirm(
        '删除后将无法恢复，是否继续？',
        '删除卷宗',
        {
          type: 'warning',
          confirmButtonText: '删除',
          cancelButtonText: '取消',
        }
      )
      await chatApi.deleteSession(session.id)
      if (currentSessionId.value === session.id) {
        createNewSession()
      }
      await fetchSessions()
      ElMessage.success('已删除')
    }
  } catch (e) {
    // 用户取消时 ElMessageBox 会抛异常，这里静默即可
  }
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
  if (currentSessionId.value) {
    fd.append('session_id', currentSessionId.value)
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

    // 如果当前还没有会话（新建页直接上传），则以上传接口创建的会话为准，
    // 确保后续 send 时 file_ids 会挂到同一个 session 下。
    if (!currentSessionId.value && uploadRes.data?.session_id) {
      currentSessionId.value = uploadRes.data.session_id
      router.push({ name: 'ChatSession', params: { sessionId: uploadRes.data.session_id } })
      fetchSessions()
    }
  } catch (error) {
    uploadedFiles.value[fileIndex].status = 'error'
    ElMessage.error(`${file.name} 上传失败，请重试`)
    console.error('上传错误:', error)
  }
}

const startVoiceInput = () => {
  // 检查浏览器是否支持语音识别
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

  voiceRecognition.value.onerror = (event) => {
    console.error('语音识别错误:', event.error)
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

const handleSend = async () => {
  const content = inputText.value.trim()
  if (!content && uploadedFiles.value.length === 0) return

  const uploadingFiles = uploadedFiles.value.filter(f => f.status === 'uploading')
  if (uploadingFiles.length > 0) {
    ElMessage.warning('有文件正在上传中，请稍候...')
    return
  }

  const successFiles = uploadedFiles.value.filter(f => f.status === 'success')
  
  const userMsg = {
    role: 'user',
    content,
    time: new Date().toLocaleTimeString(),
    files: successFiles.map(f => ({
      id: f.uploadedId,
      name: f.name,
      size: f.size,
      type: f.type,
    })),
  }
  messages.value.push(userMsg)
  inputText.value = ''
  clearAllFiles()
  

  loading.value.send = true
  loading.value.reply = true
  await scrollToBottom()
  try {
    const payload = {
      session_id: currentSessionId.value,
      message: content,
      file_ids: successFiles.map(f => f.uploadedId).filter(Boolean),
    }

    const token = localStorage.getItem('token')
    const headers = { 'Content-Type': 'application/json' }
    if (token) headers['Authorization'] = `Bearer ${token}`

    const response = await fetch('/api/agent/chat/send', {
      method: 'POST',
      headers,
      body: JSON.stringify(payload)
    })

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }

    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('text/event-stream')) {
      messages.value.push({
        role: 'assistant',
        content: '',
        reasoning: '',
        reasoningOpen: true,
        time: new Date().toLocaleTimeString(),
        toolSources: [],
        toolSummary: '',
      })
      const proxyMsg = messages.value[messages.value.length - 1]
      await scrollToBottom()

      const reader = response.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let done = false
      let buffer = ''

      while (!done) {
        const { value, done: readerDone } = await reader.read()
        done = readerDone
        if (value) {
          buffer += decoder.decode(value, { stream: true })
          const parts = buffer.split('\n\n')
          buffer = parts.pop()

          for (const part of parts) {
            if (part.startsWith('data: ')) {
              const dataStr = part.replace(/^data:\s*/, '').trim()
              if (dataStr === '[DONE]') break
              if (!dataStr) continue
              try {
                const edata = JSON.parse(dataStr)
                if (edata.type === 'chunk') {
                  proxyMsg.content += edata.content
                  scrollToBottom()
                } else if (edata.type === 'reasoning') {
                  if (proxyMsg.reasoning === undefined) proxyMsg.reasoning = ''
                  proxyMsg.reasoning += edata.content
                  scrollToBottom()
                } else if (edata.type === 'final') {
                  const data = edata.data
                  if (data.session_id) {
                    currentSessionId.value = data.session_id
                    if (route.params.sessionId !== data.session_id) {
                      router.push({ name: 'ChatSession', params: { sessionId: data.session_id } })
                    }
                    // 局部更新会话列表，避免整体重渲染闪烁
                    const idx = sessions.value.findIndex(s => s.id === data.session_id)
                    const now = new Date()
                    const displayTime = formatSessionTime(now.toISOString())
                    if (idx >= 0) {
                      // 已有会话：就地更新标题和时间
                      const existing = sessions.value[idx]
                      if (data.teaching_intent) {
                        const parts = []
                        if (data.teaching_intent.grade_level) parts.push(data.teaching_intent.grade_level)
                        if (data.teaching_intent.subject) parts.push(data.teaching_intent.subject)
                        if (data.teaching_intent.topic) parts.push(data.teaching_intent.topic)
                        if (parts.length) existing.title = parts.join(' - ')
                      }
                      existing.updated_at = now.toISOString()
                      existing.displayTime = displayTime
                      // 移到列表顶部（非置顶区之后）
                      if (idx > 0) {
                        sessions.value.splice(idx, 1)
                        const firstUnpinned = sessions.value.findIndex(s => !s.is_pinned)
                        sessions.value.splice(firstUnpinned >= 0 ? firstUnpinned : 0, 0, existing)
                      }
                    } else {
                      // 新会话：插入到列表顶部（非置顶区之后）
                      const newSession = {
                        id: data.session_id,
                        title: '新课件对话',
                        created_at: now.toISOString(),
                        updated_at: now.toISOString(),
                        is_pinned: false,
                        stage: 'clarifying',
                        displayTime,
                      }
                      if (data.teaching_intent) {
                        const parts = []
                        if (data.teaching_intent.grade_level) parts.push(data.teaching_intent.grade_level)
                        if (data.teaching_intent.subject) parts.push(data.teaching_intent.subject)
                        if (data.teaching_intent.topic) parts.push(data.teaching_intent.topic)
                        if (parts.length) newSession.title = parts.join(' - ')
                      }
                      const firstUnpinned = sessions.value.findIndex(s => !s.is_pinned)
                      sessions.value.splice(firstUnpinned >= 0 ? firstUnpinned : 0, 0, newSession)
                    }
                  }
                  if (!proxyMsg.content) {
                    proxyMsg.content = data.message || '课件智能体已收到你的需求...'
                  }
                  proxyMsg.toolSources = Array.isArray(data.tool_sources) ? data.tool_sources : []
                  proxyMsg.toolSummary = data.tool_summary || ''
                  
                  if (data.teaching_intent) {
                    const intent = data.teaching_intent
                    const intentParts = []
                    if (intent.subject) intentParts.push(`学科: ${intent.subject}`)
                    if (intent.topic) intentParts.push(`主题: ${intent.topic}`)
                    if (intent.grade_level) intentParts.push(`学段: ${intent.grade_level}`)
                    if (intent.duration) intentParts.push(`时长: ${intent.duration}`)
                    intentSummary.value = intentParts.join(' | ') || ''
                  }
                  updateAgentState(data)
                  proxyMsg.reasoningOpen = false
                  void narrateLatestAssistantReply(proxyMsg)
                } else if (edata.type === 'error') {
                   ElMessage.error(edata.content || '流式输出发生错误')
                }
              } catch (e) {
                console.error('SSE JSON parse error:', e, dataStr)
              }
            }
          }
        }
      }
    } else {
      const data = await response.json()
      
      if (data.session_id) {
        currentSessionId.value = data.session_id
        if (route.params.sessionId !== data.session_id) {
          router.push({ name: 'ChatSession', params: { sessionId: data.session_id } })
        }
        fetchSessions()
      }

      const assistantMsg = {
        role: 'assistant',
        content: data.message || '课件智能体已收到你的需求，并正在进行分析与规划。',
        reasoning: '',
        time: new Date().toLocaleTimeString(),
        toolSources: Array.isArray(data.tool_sources) ? data.tool_sources : [],
        toolSummary: data.tool_summary || '',
      }
      messages.value.push(assistantMsg)
      await scrollToBottom()
      void narrateLatestAssistantReply(assistantMsg)

      if (data.teaching_intent) {
        const intent = data.teaching_intent
        const intentParts = []
        if (intent.subject) intentParts.push(`学科: ${intent.subject}`)
        if (intent.topic) intentParts.push(`主题: ${intent.topic}`)
        if (intent.grade_level) intentParts.push(`学段: ${intent.grade_level}`)
        if (intent.duration) intentParts.push(`时长: ${intent.duration}`)
        intentSummary.value = intentParts.join(' | ') || ''
      }
      updateAgentState(data)
    }
  } catch (e) {
    ElMessage.error('发送消息失败，请稍后重试')
  } finally {
    loading.value.send = false
    loading.value.reply = false
  }
}

const handleGenerateCourseware = () => {
  if (!currentSessionId.value) return
  window.location.href = `/generate/${currentSessionId.value}`
}

onMounted(() => {
  fetchSessions()
  const sessionId = route.params.sessionId
  if (sessionId) {
    currentSessionId.value = sessionId
    fetchSessionDetail(sessionId)
  }
})

watch(
  () => route.params.sessionId,
  (val) => {
    if (val) {
      currentSessionId.value = val
      fetchSessionDetail(val)
    }
  }
)
const live2dRef = ref(null)

const onCharacterReady = () => {  
  // 可选：自动播放欢迎语
  setTimeout(() => {
    live2dRef.value?.speak('欢迎来到书院！我是你的数字人助手。')
  }, 1000)
}

const makeCharacterSay = async (text, options) => {
  await live2dRef.value?.speak(text, options);
}

const extractMessageText = (msg) => {
  if (!msg) return ''
  if (typeof msg.content === 'string') return msg.content
  if (msg.content?.text) return msg.content.text
  return ''
}

const narrateLatestAssistantReply = async (msg) => {
  const text = extractMessageText(msg).trim()
  if (!text) return
  const digest = text.slice(0, 400)
  try {
    await live2dRef.value?.speak(`${digest}`)
  } catch (err) {
    console.error('数字人朗读失败:', err)
  }
}
</script>

<style scoped>
.chat-page {
  min-height: 100vh;
  padding: 24px 28px;
}

.chat-layout {
  display: grid;
  grid-template-columns: 250px 1fr;
  gap: 20px;
}

.chat-main {
  display: grid;
  grid-template-columns: 1.6fr 0.9fr;
  gap: 20px;
}

/* ── Header ── */
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 15px;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.header-seal {
  width: 22px;
  height: 22px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 11px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
}

.avatar-char {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0;
}

/* ── Sessions · 书签 ── */
.chat-sessions {
  height: calc(100vh - 80px);
  display: flex;
  flex-direction: column;
}

.new-session-btn {
  font-family: var(--font-body);
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  font-size: 12px;
}

.new-session-btn:hover {
  background: var(--cinnabar-glow);
}

.session-list {
  margin-top: 8px;
}

.session-item {
  display: flex;
  align-items: stretch;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: var(--transition);
  margin-bottom: 6px;
  border: 1px solid transparent;
}

.session-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.session-marker {
  width: 4px;
  min-height: 44px;
  border-radius: 4px;
  background: var(--ink-faint);
  flex-shrink: 0;
  transition: var(--transition);
}

.session-item:hover {
  background: var(--bg-card-hover);
}

.session-item:hover .session-marker {
  background: var(--cinnabar);
}

.session-item.active {
  border-color: var(--border-active);
  background: var(--cinnabar-glow);
}

.session-item.active .session-marker {
  background: var(--cinnabar);
}

.session-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.session-title {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-black);
  min-width: 0;
  line-height: 1.35;
}

.session-title-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pin-badge {
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(217, 72, 15, 0.12);
  color: var(--cinnabar);
  font-size: 10px;
  font-weight: 700;
  flex-shrink: 0;
  line-height: 18px;
}

.session-actions {
  flex-shrink: 0;
  display: flex;
  align-items: flex-start;
}

.session-more-btn {
  color: var(--text-muted);
  padding: 2px;
  min-height: auto;
  opacity: 0.72;
}

.session-actions :deep(.danger-item) {
  color: var(--cinnabar);
}

.session-meta {
  font-size: 10px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.session-time {
  flex: 1;
  min-width: 0;
  letter-spacing: 0.2px;
}

.session-meta .tag {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(61, 90, 128, 0.1);
  color: rgba(61, 90, 128, 0.88);
  font-size: 10px;
  line-height: 1.5;
  white-space: nowrap;
}

/* ── Chat Panel ── */
.chat-panel {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 80px);
}

.header-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.session-id {
  color: var(--text-muted);
  font-family: monospace;
  font-size: 11px;
}

.intent-badge {
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(91, 140, 90, 0.12);
  color: var(--jade);
  font-size: 11px;
  font-weight: 700;
}

/* ── Messages ── */
.chat-messages {
  flex: 1;
  padding: 8px 4px 8px 0;
}

.chat-empty {
  padding: 24px 0 12px;
}


/* ── Message Bubble · 信笺 ── */
.chat-message {
  display: flex;
  margin-bottom: 16px;
  gap: 10px;
}

.chat-message.user {
  flex-direction: row-reverse;
}

.avatar {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
}

.avatar.user {
  background: var(--indigo-glow);
  border: 1px solid rgba(61, 90, 128, 0.2);
}

.avatar.assistant {
  background: var(--cinnabar-glow);
  border: 1px solid rgba(197, 61, 67, 0.2);
}

.bubble {
  max-width: 72%;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  position: relative;
}

.chat-message.user .bubble {
  background: var(--indigo);
  border-color: transparent;
  color: #fff;
}

.bubble-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  margin-bottom: 6px;
  color: var(--text-muted);
  gap: 12px;
}

.bubble-meta .name {
  font-weight: 700;
  letter-spacing: 1px;
}

.chat-message.user .bubble-meta {
  color: rgba(255, 255, 255, 0.7);
}

.bubble-content {
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
}

/* ── Markdown 渲染内容 ── */
.bubble-content.markdown-body {
  white-space: normal;
}

.bubble-content.markdown-body :deep(h1),
.bubble-content.markdown-body :deep(h2),
.bubble-content.markdown-body :deep(h3),
.bubble-content.markdown-body :deep(h4) {
  font-family: var(--font-display), serif;
  margin: 12px 0 6px;
  font-weight: 700;
  color: var(--ink-black);
}

.bubble-content.markdown-body :deep(h1) { font-size: 18px; }
.bubble-content.markdown-body :deep(h2) { font-size: 16px; }
.bubble-content.markdown-body :deep(h3) { font-size: 15px; }

.bubble-content.markdown-body :deep(p) {
  margin: 6px 0;
}

.bubble-content.markdown-body :deep(ul),
.bubble-content.markdown-body :deep(ol) {
  padding-left: 20px;
  margin: 6px 0;
}

.bubble-content.markdown-body :deep(li) {
  margin: 3px 0;
}

.bubble-content.markdown-body :deep(code) {
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 5px;
  border-radius: 3px;
  font-size: 13px;
  font-family: 'Fira Code', 'Consolas', monospace;
}

.bubble-content.markdown-body :deep(pre) {
  background: rgba(0, 0, 0, 0.05);
  padding: 10px 14px;
  border-radius: 6px;
  overflow-x: auto;
  margin: 8px 0;
}

.bubble-content.markdown-body :deep(pre code) {
  background: none;
  padding: 0;
}

.bubble-content.markdown-body :deep(blockquote) {
  border-left: 3px solid var(--cinnabar);
  margin: 8px 0;
  padding: 4px 12px;
  color: var(--text-secondary);
  background: rgba(197, 61, 67, 0.04);
  border-radius: 0 4px 4px 0;
}

.bubble-content.markdown-body :deep(hr) {
  border: none;
  border-top: 1px solid var(--border-color);
  margin: 12px 0;
}

.bubble-content.markdown-body :deep(strong) {
  font-weight: 700;
  color: var(--ink-black);
}

.bubble-content.markdown-body :deep(table) {
  border-collapse: collapse;
  margin: 8px 0;
  width: 100%;
}

.bubble-content.markdown-body :deep(th),
.bubble-content.markdown-body :deep(td) {
  border: 1px solid var(--border-color);
  padding: 6px 10px;
  font-size: 13px;
}

.bubble-content.markdown-body :deep(th) {
  background: rgba(0, 0, 0, 0.04);
  font-weight: 700;
}

/* KaTeX 公式样式微调 */
.bubble-content.markdown-body :deep(.katex-display) {
  margin: 12px 0;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 4px 0;
}

.bubble-content.markdown-body :deep(.katex) {
  font-size: 1.1em;
}

.math-error {
  color: var(--cinnabar);
  font-family: monospace;
  font-size: 13px;
}

/* ── Typing ── */
.assistant-typing {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-muted);
  margin: 8px 0 0 44px;
}

.typing-dots {
  display: flex;
  gap: 4px;
}

.typing-dots span {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--cinnabar);
  animation: pulse 1.2s infinite;
}

.typing-dots span:nth-child(2) { animation-delay: 0.2s; }
.typing-dots span:nth-child(3) { animation-delay: 0.4s; }

/* ── File Preview ── */
.file-preview-area {
  padding: 8px 0;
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

/* ── Bubble Files ── */
.bubble-files {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-color);
}

.chat-message.user .bubble-files {
  border-top-color: rgba(255, 255, 255, 0.2);
}

.bubble-files-header {
  margin-bottom: 8px;
}

.bubble-files-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.chat-message.user .bubble-files-title {
  color: rgba(255, 255, 255, 0.8);
}

.bubble-files-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bubble-file-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  transition: var(--transition);
}

.chat-message.user .bubble-file-item {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.2);
}

.bubble-file-item:hover {
  background: var(--bg-card-hover);
}

.chat-message.user .bubble-file-item:hover {
  background: rgba(255, 255, 255, 0.15);
}

.bubble-file-item .file-icon-wrapper {
  width: 36px;
  height: 36px;
}

.bubble-file-info {
  flex: 1;
  min-width: 0;
}

.bubble-file-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-black);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-message.user .bubble-file-name {
  color: #fff;
}

.bubble-file-meta {
  display: flex;
  gap: 8px;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 2px;
}

.chat-message.user .bubble-file-meta {
  color: rgba(255, 255, 255, 0.7);
}

/* ── Input · 砚台 ── */
.chat-input {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--border-color);
}

.input-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
}

.left-tools {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
}

.file-chip {
  padding: 2px 10px;
  border-radius: 4px;
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  font-size: 11px;
  background: var(--bg-overlay);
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
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.6;
  }
}

/* ── Side Panel ── */
.chat-side {
  height: calc(100vh - 80px);
  display: flex;
  flex-direction: column;
}

.intent-card {
  padding: 12px 0;
  position: relative;
}

.intent-card h4 {
  font-size: 14px;
  margin-bottom: 8px;
  letter-spacing: 1px;
}

.intent-text {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
}

.intent-seal {
  position: absolute;
  top: 8px;
  right: 0;
  width: 28px;
  height: 28px;
  border: 2px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 12px;
  color: var(--cinnabar);
  transform: rotate(-5deg);
  opacity: 0.5;
}

.ink-divider-side {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin: 14px 0;
}

.courseware-actions h4 {
  font-size: 14px;
  margin-bottom: 6px;
  letter-spacing: 1px;
}

.courseware-actions .desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 12px;
  line-height: 1.6;
}

.bubble-tools {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--ink-faint);
}

.bubble-tool-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.bubble-tool-tag {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(84, 107, 146, 0.12);
  color: #546b92;
  font-size: 12px;
  font-weight: 600;
}

.bubble-tool-summary,
.agent-tool-summary {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
}

.agent-tools-panel {
  margin-top: 12px;
}

.intent-empty {
  padding-top: 6px;
}

.reasoning-details {
  margin-bottom: 8px;
  padding: 8px 12px;
  background: var(--bg-overlay);
  border: 1px dashed var(--border-color);
  border-radius: 6px;
  font-size: 13px;
  color: var(--text-secondary);
  transition: all 0.3s ease;
}
.reasoning-details summary {
  cursor: pointer;
  outline: none;
  user-select: none;
  font-weight: 500;
  color: var(--text-muted);
  transition: color 0.3s ease;
}
.reasoning-details[open] summary {
  margin-bottom: 8px;
  color: var(--text-primary);
}
.reasoning-content {
  font-size: 13px;
  color: var(--text-secondary);
  animation: fadeIn 0.3s ease;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: translateY(0); }
}


@media (max-width: 1200px) {
  .chat-layout {
    grid-template-columns: 220px 1fr;
  }
  .chat-main {
    grid-template-columns: 1fr;
    grid-template-rows: 1fr auto;
  }
  .chat-side {
    height: auto;
  }
}

@media (max-width: 800px) {
  .chat-layout {
    grid-template-columns: 1fr;
  }
  .chat-sessions {
    height: auto;
    max-height: 200px;
  }

  .session-item {
    padding: 10px;
  }

  .session-meta {
    align-items: flex-start;
    flex-direction: column;
    gap: 6px;
  }
}
</style>
