<template>
  <div class="chat-page">
    <section class="chat-layout">

      <!-- 对话 · 信笺 -->
      <section class="chat-main" ref="chatMainRef">
        <div class="chat-panel glass-card" :style="{ width: chatPanelWidth + '%' }">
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

          <ChatMessageList
            ref="messageListRef"
            :messages="messages"
            :loading="loading.messages"
            :loading-reply="loading.reply"
          />

          <ChatInput
            :current-session-id="currentSessionId"
            :knowledge-selection="knowledgeSelection"
            :send-loading="loading.send"
            @send="handleSend"
            @session-created="handleUploadSessionCreated"
          />
        </div>

        <!-- 拖拽分割线 -->
        <div
          class="resize-handle"
          @mousedown="onResizeStart"
        >
          <div class="resize-line"></div>
        </div>

        <!-- 右侧：教学意图 -->
        <ChatIntentPanel
          :intent-summary="intentSummary"
          :agent-stage="agentStage"
          :next-best-action="nextBestAction"
          :latest-tool-summary="latestToolSummary"
          :latest-tool-sources="latestToolSources"
          :loading-intent="loading.intent"
          :current-session-id="currentSessionId"
          @generate="handleGenerateCourseware"
          style="flex: 1; min-width: 0;"
        />
      </section>
    </section>

    <!-- Live2D 数字人组件 -->
    <Live2DCharacter
      ref="live2dRef"
      model-path="/models/Haru/Haru.model3.json"
      position="bottom-right"
      tts-api-url="/api/tts"
      :width="280"
      :height="280"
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
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { chatApi, fileApi } from '../api'
import { storage, STORAGE_KEYS } from '../utils/storage'
import { getFileTypeLabel } from '../utils/format'
import { Live2DCharacter } from '../components/Live2D'

import ChatMessageList from '../components/chat/ChatMessageList.vue'
import ChatInput from '../components/chat/ChatInput.vue'
import ChatIntentPanel from '../components/chat/ChatIntentPanel.vue'

const route = useRoute()
const router = useRouter()

const sessions = ref([])
const messages = ref([])
const currentSessionId = ref(null)
const knowledgeSelection = ref({ knowledge_source: 'system', library_id: null })
let streamController = null
let streamRevision = 0
let activeStreamSessionId = null

const stopStream = () => {
  streamRevision += 1
  streamController?.abort()
  streamController = null
  activeStreamSessionId = null
  loading.value.send = false
  loading.value.reply = false
}
const intentSummary = ref('')
const agentStage = ref('')
const nextBestAction = ref('')
const latestToolSummary = ref('')
const latestToolSources = ref([])
const messageListRef = ref(null)
const live2dRef = ref(null)

const loading = ref({
  sessions: false,
  messages: false,
  send: false,
  reply: false,
  intent: false,
})

// ── 拖拽调整面板比例 ──
const chatMainRef = ref(null)
const chatPanelWidth = ref(64) // 默认左侧占 64%
const PANEL_MIN = 45
const PANEL_MAX = 80
let resizing = false

const onResizeStart = (e) => {
  e.preventDefault()
  resizing = true
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  document.addEventListener('mousemove', onResizeMove)
  document.addEventListener('mouseup', onResizeEnd)
}

const onResizeMove = (e) => {
  if (!resizing || !chatMainRef.value) return
  const rect = chatMainRef.value.getBoundingClientRect()
  const offset = e.clientX - rect.left
  let pct = (offset / rect.width) * 100
  pct = Math.max(PANEL_MIN, Math.min(PANEL_MAX, pct))
  chatPanelWidth.value = pct
}

const onResizeEnd = () => {
  resizing = false
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  document.removeEventListener('mousemove', onResizeMove)
  document.removeEventListener('mouseup', onResizeEnd)
}

onUnmounted(() => {
  document.removeEventListener('mousemove', onResizeMove)
  document.removeEventListener('mouseup', onResizeEnd)
})

// ── Helpers ──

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

  if (sameDay) return `今天 ${timeText}`
  if (date.toDateString() === yesterday.toDateString()) return `昨天 ${timeText}`

  return date.toLocaleDateString('zh-CN', {
    ...(sameYear ? {} : { year: 'numeric' }),
    month: '2-digit',
    day: '2-digit',
  }).replace(/\//g, '-') + ` ${timeText}`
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

const scrollToBottom = () => {
  messageListRef.value?.scrollToBottom()
}

// ── Data Fetching ──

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
    const normalizedMessages = rawMessages.map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content,
      status: m.status,
      reasoning: m.reasoning || '',
      reasoningExpanded: false,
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

    if (currentSessionId.value !== id) return
    knowledgeSelection.value = {
      knowledge_source: msgRes.data?.knowledge_source || 'system',
      library_id: msgRes.data?.library_id || null,
    }
    messages.value = normalizedMessages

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
    scrollToBottom()
  } catch (e) {
    ElMessage.error('获取卷宗详情失败')
  } finally {
    loading.value.messages = false
    loading.value.intent = false
  }
}

// ── Session Actions ──

const openSession = (id) => {
  if (!id) return
  router.push({ name: 'ChatSession', params: { sessionId: id } })
}

const createNewSession = () => {
  stopStream()
  knowledgeSelection.value = { knowledge_source: 'system', library_id: null }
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

const handleUploadSessionCreated = (sessionId) => {
  currentSessionId.value = sessionId
  router.push({ name: 'ChatSession', params: { sessionId } })
  fetchSessions()
}

// ── Send Message ──

const handleSend = async ({ content, files, fileIds, knowledgeSource: ks, libraryId: lid, skillMode: sm }) => {
  stopStream()
  const revision = streamRevision
  streamController = new AbortController()
  activeStreamSessionId = currentSessionId.value
  knowledgeSelection.value = { knowledge_source: ks || 'system', library_id: lid || null }
  const userMsg = {
    role: 'user',
    content,
    time: new Date().toLocaleTimeString(),
    files,
  }
  messages.value.push(userMsg)
  scrollToBottom()

  loading.value.send = true
  loading.value.reply = true

  try {
    const payload = {
      session_id: currentSessionId.value,
      message: content,
      file_ids: fileIds,
      knowledge_source: ks || 'system',
      library_id: lid || null,
      skill_mode: sm || null,
    }

    const token = storage.get(STORAGE_KEYS.TOKEN)
    const headers = { 'Content-Type': 'application/json' }
    if (token) headers['Authorization'] = `Bearer ${token}`

    const response = await fetch('/api/agent/chat/send', {
      method: 'POST',
      headers,
      signal: streamController.signal,
      body: JSON.stringify(payload)
    })

    if (!response.ok) {
      const body = await response.json().catch(() => null)
      const error = new Error(`HTTP error! status: ${response.status}`)
      // 422 的 detail 是数组，只显示后端给出的文字说明
      if (typeof body?.detail === 'string') error.detail = body.detail
      throw error
    }

    const contentType = response.headers.get('content-type') || ''
    if (contentType.includes('text/event-stream')) {
      await handleSSEResponse(response, revision)
    } else {
      await handleJSONResponse(response, revision)
    }
  } catch (e) {
    if (e.name !== 'AbortError' && revision === streamRevision) ElMessage.error(e.detail || '发送消息失败，请稍后重试')
  } finally {
    if (revision === streamRevision) {
      loading.value.send = false
      loading.value.reply = false
      streamController = null
      activeStreamSessionId = null
    }
  }
}

const handleSSEResponse = async (response, revision) => {
  if (revision !== streamRevision) return
  messages.value.push({
    role: 'assistant',
    content: '',
    reasoning: '',
    reasoningExpanded: true,
    time: new Date().toLocaleTimeString(),
    toolSources: [],
    toolSummary: '',
  })
  const proxyMsg = messages.value[messages.value.length - 1]
  scrollToBottom()

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let done = false
  let buffer = ''

  while (!done) {
    const { value, done: readerDone } = await reader.read()
    if (revision !== streamRevision) return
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
            if (edata.type === 'session') {
              activeStreamSessionId = edata.session_id
              currentSessionId.value = edata.session_id
              await router.replace({ name: 'ChatSession', params: { sessionId: edata.session_id } })
              fetchSessions()
            } else if (edata.type === 'chunk') {
              proxyMsg.content += edata.content
              scrollToBottom()
            } else if (edata.type === 'reasoning') {
              if (proxyMsg.reasoning === undefined) proxyMsg.reasoning = ''
              proxyMsg.reasoningExpanded = true
              proxyMsg.reasoning += edata.content
              scrollToBottom()
            } else if (edata.type === 'final') {
              handleFinalEvent(edata.data, proxyMsg)
            } else if (edata.type === 'error') {
              proxyMsg.status = 'failed'
              ElMessage.error(edata.content || '流式输出发生错误')
            }
          } catch (e) {
            // SSE JSON parse error — skip malformed chunk
          }
        }
      }
    }
  }
}

const handleJSONResponse = async (response, revision) => {
  const data = await response.json()
  if (revision !== streamRevision) return

  if (data.session_id) {
    activeStreamSessionId = data.session_id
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
    reasoningExpanded: false,
    time: new Date().toLocaleTimeString(),
    toolSources: Array.isArray(data.tool_sources) ? data.tool_sources : [],
    toolSummary: data.tool_summary || '',
  }
  messages.value.push(assistantMsg)
  scrollToBottom()
  void narrateLatestAssistantReply(assistantMsg)

  updateIntentFromData(data)
  updateAgentState(data)
}

const handleFinalEvent = (data, proxyMsg) => {
  if (data.session_id) {
    activeStreamSessionId = data.session_id
    currentSessionId.value = data.session_id
    if (route.params.sessionId !== data.session_id) {
      router.push({ name: 'ChatSession', params: { sessionId: data.session_id } })
    }
    updateSessionInList(data)
  }
  if (!proxyMsg.content) {
    proxyMsg.content = data.message || '课件智能体已收到你的需求...'
  }
  proxyMsg.reasoningExpanded = false
  proxyMsg.status = 'completed'
  proxyMsg.toolSources = Array.isArray(data.tool_sources) ? data.tool_sources : []
  proxyMsg.toolSummary = data.tool_summary || ''

  updateIntentFromData(data)
  updateAgentState(data)
  void narrateLatestAssistantReply(proxyMsg)
}

const updateSessionInList = (data) => {
  const idx = sessions.value.findIndex(s => s.id === data.session_id)
  const now = new Date()
  const displayTime = formatSessionTime(now.toISOString())

  if (idx >= 0) {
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
    if (idx > 0) {
      sessions.value.splice(idx, 1)
      const firstUnpinned = sessions.value.findIndex(s => !s.is_pinned)
      sessions.value.splice(firstUnpinned >= 0 ? firstUnpinned : 0, 0, existing)
    }
  } else {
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

const updateIntentFromData = (data) => {
  if (data.teaching_intent) {
    const intent = data.teaching_intent
    const parts = []
    if (intent.subject) parts.push(`学科: ${intent.subject}`)
    if (intent.topic) parts.push(`主题: ${intent.topic}`)
    if (intent.grade_level) parts.push(`学段: ${intent.grade_level}`)
    if (intent.duration) parts.push(`时长: ${intent.duration}`)
    intentSummary.value = parts.join(' | ') || ''
  }
}

// ── Courseware ──

const handleGenerateCourseware = () => {
  if (!currentSessionId.value) return
  router.push({ name: 'Generate', params: { sessionId: currentSessionId.value } })
}

// ── Live2D ──

const onCharacterReady = () => {
  setTimeout(() => {
    live2dRef.value?.speak('欢迎来到书院！我是你的数字人助手。')
  }, 1000)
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
    // Live2D narration failed — non-critical
  }
}

// ── Lifecycle ──

onUnmounted(stopStream)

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
    if (val && val === activeStreamSessionId && streamController) return
    stopStream()
    if (val) {
      currentSessionId.value = val
      fetchSessionDetail(val)
    } else {
      currentSessionId.value = null
      knowledgeSelection.value = { knowledge_source: 'system', library_id: null }
      messages.value = []
      intentSummary.value = ''
      agentStage.value = ''
      nextBestAction.value = ''
      latestToolSummary.value = ''
      latestToolSources.value = []
    }
  }
)
</script>

<style scoped>
.chat-page {
  min-height: 100vh;
  padding: 10px 12px;
}

.chat-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

.chat-main {
  display: flex;
  gap: 0;
}

/* ── Header ── */
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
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

/* ── Chat Panel ── */
.chat-panel {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 40px);
  padding: 14px 16px;
  flex-shrink: 0;
  min-width: 0;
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

/* ── Resize Handle ── */
.resize-handle {
  width: 12px;
  cursor: col-resize;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  position: relative;
  z-index: 2;
}

.resize-handle:hover .resize-line,
.resize-handle:active .resize-line {
  background: var(--cinnabar);
  opacity: 0.6;
}

.resize-line {
  width: 3px;
  height: 40px;
  border-radius: 2px;
  background: var(--border-color);
  opacity: 0.5;
  transition: background 0.2s, opacity 0.2s, height 0.2s;
}

.resize-handle:hover .resize-line {
  height: 60px;
}

@media (max-width: 1200px) {
  .chat-main {
    flex-direction: column;
  }
  .chat-panel {
    width: 100% !important;
  }
  .resize-handle {
    display: none;
  }
}
</style>
