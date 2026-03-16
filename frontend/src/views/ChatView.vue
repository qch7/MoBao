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
          <el-empty
            v-if="sessions.length === 0 && !loading.sessions"
            description="暂无卷宗，先从右侧提笔开始"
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
              <div class="session-title">
                {{ s.title || '未命名卷宗' }}
              </div>
              <div class="session-meta">
                <span>{{ s.updated_at || s.created_at || '方才' }}</span>
                <span class="tag" v-if="s.stage">{{ s.stage }}</span>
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
            <div v-if="messages.length === 0 && !loading.messages" class="chat-empty">
              <div class="empty-seal">笔</div>
              <p class="serif">请在下方落笔，描绘你的教学思路</p>
              <p class="hint">"我想给高一学生上一次关于二次函数图像的45分钟课堂。"</p>
            </div>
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
                <div
                  v-if="msg.role === 'assistant'"
                  class="bubble-content markdown-body"
                  v-html="renderMarkdown(typeof msg.content === 'string' ? msg.content : msg.content?.text || '')"
                />
                <div v-else class="bubble-content">
                  <p>{{ typeof msg.content === 'string' ? msg.content : msg.content?.text }}</p>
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
                <span v-if="selectedFileName" class="file-chip">
                  已选：{{ selectedFileName }}
                </span>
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
            <el-empty
              v-else
              description="完成一轮描述后，系统会自动析取教学意图"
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
              :loading="loading.courseware"
              @click="handleGenerateCourseware"
            >
              生成课件
            </el-button>
          </div>
        </aside>
      </section>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { chatApi, fileApi, coursewareApi } from '../api'
import { renderMarkdown } from '../utils/renderMarkdown'

const route = useRoute()
const router = useRouter()

const sessions = ref([])
const messages = ref([])
const currentSessionId = ref(null)
const intentSummary = ref('')
const inputText = ref('')
const selectedFile = ref(null)
const selectedFileName = ref('')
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
    sessions.value = res.data || []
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
    messages.value = msgRes.data?.messages || []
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
  router.push({ name: 'Chat' })
}

const handleFileSelect = (file) => {
  selectedFile.value = file.raw
  selectedFileName.value = file.name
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
  if (!content) return

  const userMsg = {
    role: 'user',
    content,
    time: new Date().toLocaleTimeString(),
  }
  messages.value.push(userMsg)
  inputText.value = ''
  await scrollToBottom()

  loading.value.send = true
  loading.value.reply = true

  let fileId = null
  try {
    if (selectedFile.value) {
    const fd = new FormData()
    fd.append('file', selectedFile.value)
    fd.append('session_id', currentSessionId.value || '')
    const uploadRes = await fileApi.upload(fd)
    fileId = uploadRes.data?.id
    selectedFile.value = null
    selectedFileName.value = ''
  }

    const payload = {
      session_id: currentSessionId.value,
      message: content,
      file_ids: fileId ? [fileId] : [],
    }
    const res = await chatApi.send(payload)
    const data = res.data || {}

    if (data.session_id) {
      currentSessionId.value = data.session_id
      router.push({ name: 'ChatSession', params: { sessionId: data.session_id } })
      fetchSessions()
    }

    const assistantMsg = {
      role: 'assistant',
      content: data.message || '课件智能体已收到你的需求，并正在进行分析与规划。',
      time: new Date().toLocaleTimeString(),
    }
    messages.value.push(assistantMsg)
    await scrollToBottom()

    // 更新教学意图
    if (data.teaching_intent) {
      const intent = data.teaching_intent
      const parts = []
      if (intent.subject) parts.push(`学科: ${intent.subject}`)
      if (intent.topic) parts.push(`主题: ${intent.topic}`)
      if (intent.grade_level) parts.push(`学段: ${intent.grade_level}`)
      if (intent.duration) parts.push(`时长: ${intent.duration}`)
      intentSummary.value = parts.join(' | ') || ''
    }
  } catch (e) {
    ElMessage.error('发送消息失败，请稍后重试')
  } finally {
    loading.value.send = false
    loading.value.reply = false
  }
}

const handleGenerateCourseware = async () => {
  if (!currentSessionId.value) return
  loading.value.courseware = true
  try {
    const res = await coursewareApi.generate({
      session_id: currentSessionId.value,
    })
    const id = res.data?.id
    if (id) {
      ElMessage.success('课件生成任务已创建')
      router.push({ name: 'Preview', params: { coursewareId: id } })
    } else {
      ElMessage.warning('课件生成接口未返回课件ID')
    }
  } catch (e) {
    ElMessage.error('课件生成失败，请检查后端服务')
  } finally {
    loading.value.courseware = false
  }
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
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: var(--transition);
  margin-bottom: 4px;
  border: 1px solid transparent;
}

.session-marker {
  width: 4px;
  height: 100%;
  min-height: 32px;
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

.session-title {
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 3px;
  color: var(--ink-black);
}

.session-meta {
  font-size: 11px;
  color: var(--text-muted);
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.session-meta .tag {
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--indigo-glow);
  color: var(--indigo);
  font-size: 10px;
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
  text-align: center;
  margin-top: 60px;
  color: var(--text-secondary);
}

.empty-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border: 2px solid var(--ink-faint);
  border-radius: 6px;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 18px;
  color: var(--ink-faint);
  margin-bottom: 16px;
  transform: rotate(-3deg);
}

.chat-empty .hint {
  margin-top: 10px;
  color: var(--ink-medium);
  font-style: italic;
  font-size: 14px;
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
}
</style>
