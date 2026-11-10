<template>
  <el-scrollbar class="chat-messages" ref="scrollRef">
    <div v-if="messages.length === 0 && !loading" class="chat-empty">
      <div class="greeting-section">
        <h2 class="greeting-title serif">{{ greetingText }}</h2>
        <p class="greeting-tagline">
          <span>{{ taglineText }}</span>
          <span v-if="taglineCursorVisible" class="typewriter-cursor">|</span>
        </p>
      </div>
    </div>
    <div
      v-for="msg in messages"
      :key="msg.id || msg.time"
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
          <span v-if="msg.status === 'interrupted' || msg.status === 'failed'" class="time">
            {{ msg.status === 'interrupted' ? '回复已中断，内容已保存' : '回复生成失败' }}
          </span>
        </div>
        <details
          v-if="msg.role === 'assistant' && msg.reasoning"
          class="reasoning-details"
          :open="msg.reasoningExpanded !== false"
        >
          <summary class="reasoning-summary">
            <span class="reasoning-icon">💭</span>
            <span class="reasoning-title">思考过程</span>
          </summary>
          <div class="reasoning-content" v-html="renderMarkdown(msg.reasoning)" />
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
    <div v-if="loadingReply" class="assistant-typing">
      <div class="typing-dots">
        <span></span><span></span><span></span>
      </div>
      <span>智能体正在构思回复…</span>
    </div>
  </el-scrollbar>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted, watch } from 'vue'
import { renderMarkdown } from '../../utils/renderMarkdown'
import { formatFileSize } from '../../utils/format'
import { TOOL_LABEL_MAP } from '../../constants/chat'
import { useAuthStore } from '../../stores/auth'
import FileIcon from '../FileIcon.vue'

const props = defineProps({
  messages: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  loadingReply: { type: Boolean, default: false },
})

const toolLabelMap = TOOL_LABEL_MAP
const authStore = useAuthStore()

// ─── 问候语 ─────────────────────────────────────
const timeGreeting = computed(() => {
  const h = new Date().getHours()
  if (h < 6) return '夜深了'
  if (h < 12) return '早上好'
  if (h < 14) return '中午好'
  if (h < 18) return '下午好'
  return '晚上好'
})

const greetingText = computed(() => {
  const name = authStore.user?.display_name || authStore.user?.username || ''
  return name ? `${name}老师，${timeGreeting.value}` : `老师，${timeGreeting.value}`
})

// ─── 打字机轮播 ────────────────────────────────────
const taglines = [
  '请在下方落笔，描绘你的教学思路',
  '例如：我想给高一学生上一堂关于二次函数图像的课',
  '支持语音、文字、文件等多种方式输入',
  '上传参考资料，让AI帮你生成更专业的课件',
  '一键生成PPT、教案与互动小游戏',
]

const taglineText = ref('')
const taglineCursorVisible = ref(false)
let typewriterTimer = null

function typeText(text, speed = 60) {
  return new Promise((resolve) => {
    taglineCursorVisible.value = true
    let i = 0
    const timer = setInterval(() => {
      if (i < text.length) {
        taglineText.value = text.slice(0, i + 1)
        i++
      } else {
        clearInterval(timer)
        resolve()
      }
    }, speed)
  })
}

function eraseText(speed = 25) {
  return new Promise((resolve) => {
    const timer = setInterval(() => {
      if (taglineText.value.length > 0) {
        taglineText.value = taglineText.value.slice(0, -1)
      } else {
        clearInterval(timer)
        resolve()
      }
    }, speed)
  })
}

async function startTypewriterLoop() {
  let idx = 0
  await typeText(taglines[0])
  taglineCursorVisible.value = false

  while (true) {
    await new Promise(r => { typewriterTimer = setTimeout(r, 3500) })
    idx = (idx + 1) % taglines.length
    taglineCursorVisible.value = true
    await eraseText()
    await new Promise(r => setTimeout(r, 300))
    await typeText(taglines[idx])
    taglineCursorVisible.value = false
  }
}

// ─── 生命周期 ────────────────────────────────────
const scrollRef = ref(null)

const scrollToBottom = async () => {
  await nextTick()
  const wrap = scrollRef.value
  if (wrap && wrap.wrapRef) {
    wrap.wrapRef.scrollTop = wrap.wrapRef.scrollHeight
  }
}

onMounted(() => {
  if (props.messages.length === 0) {
    startTypewriterLoop()
  }
})

onUnmounted(() => {
  if (typewriterTimer) clearTimeout(typewriterTimer)
})

// 有消息后停止打字机
watch(() => props.messages.length, (len) => {
  if (len > 0 && typewriterTimer) {
    clearTimeout(typewriterTimer)
    typewriterTimer = null
  }
})

defineExpose({ scrollToBottom })
</script>

<style scoped>
.chat-messages {
  flex: 1;
  padding: 4px 4px 4px 0;
}

.chat-empty {
  padding: 24px 16px 16px;
}

.greeting-section {
  text-align: center;
}

.greeting-title {
  font-size: 24px;
  font-weight: 700;
  color: var(--ink-black);
  letter-spacing: 2px;
  margin: 0 0 8px;
}

.greeting-tagline {
  font-size: 14px;
  color: var(--text-muted);
  letter-spacing: 1px;
  min-height: 1.6em;
  margin: 0;
}

.typewriter-cursor {
  display: inline-block;
  color: var(--cinnabar, #d9480f);
  font-weight: 300;
  animation: cursorBlink 0.8s steps(2) infinite;
  margin-left: 1px;
}

@keyframes cursorBlink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

.chat-message {
  display: flex;
  margin-bottom: 10px;
  gap: 8px;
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

.avatar-char {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0;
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
  padding: 10px 14px;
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
  margin-bottom: 4px;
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
  margin: 4px 0 0 42px;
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

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.6; }
}

/* ── Bubble Files ── */
.bubble-files {
  margin-top: 8px;
  padding-top: 8px;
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

/* ── Tool Tags ── */
.bubble-tools {
  margin-top: 6px;
  padding-top: 6px;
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

.bubble-tool-summary {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
}

/* ── Reasoning ── */
.reasoning-details {
  margin-bottom: 8px;
  padding: 0;
  background: transparent;
  border: none;
  font-size: 12px;
  color: var(--text-muted);
}

.reasoning-summary {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  outline: none;
  user-select: none;
  padding: 4px 0;
  transition: var(--transition);
}

.reasoning-icon {
  font-size: 14px;
  opacity: 0.8;
}

.reasoning-title {
  font-weight: 500;
  font-size: 12px;
  letter-spacing: 0.5px;
  color: var(--text-muted);
}

.reasoning-summary:hover .reasoning-title {
  color: var(--text-secondary);
}

.reasoning-details[open] .reasoning-summary {
  margin-bottom: 8px;
}

.reasoning-content {
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
  padding-left: 20px;
  border-left: 2px solid var(--border-color);
  margin-left: 6px;
  opacity: 0.85;
}

.reasoning-content p {
  margin: 0 0 8px 0;
}

.reasoning-content p:last-child {
  margin-bottom: 0;
}
</style>
