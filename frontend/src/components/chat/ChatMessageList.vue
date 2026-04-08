<template>
  <el-scrollbar class="chat-messages" ref="scrollRef">
    <EmptyStateArt
      v-if="messages.length === 0 && !loading"
      class="chat-empty"
      size="lg"
      :show-image="false"
      title="请在下方落笔，描绘你的教学思路"
      description="例如：我想给高一学生上一堂关于二次函数图像的 45 分钟课。"
    />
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
        </div>
        <details v-if="msg.role === 'assistant' && msg.reasoning" class="reasoning-details" open>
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
import { ref, nextTick } from 'vue'
import { renderMarkdown } from '../../utils/renderMarkdown'
import { formatFileSize } from '../../utils/format'
import { TOOL_LABEL_MAP } from '../../constants/chat'
import FileIcon from '../FileIcon.vue'
import EmptyStateArt from '../EmptyStateArt.vue'

defineProps({
  messages: { type: Array, required: true },
  loading: { type: Boolean, default: false },
  loadingReply: { type: Boolean, default: false },
})

const toolLabelMap = TOOL_LABEL_MAP

const scrollRef = ref(null)

const scrollToBottom = async () => {
  await nextTick()
  const wrap = scrollRef.value
  if (wrap && wrap.wrapRef) {
    wrap.wrapRef.scrollTop = wrap.wrapRef.scrollHeight
  }
}

defineExpose({ scrollToBottom })
</script>

<style scoped>
.chat-messages {
  flex: 1;
  padding: 8px 4px 8px 0;
}

.chat-empty {
  padding: 24px 0 12px;
}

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

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.6; }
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

/* ── Tool Tags ── */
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

.bubble-tool-summary {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
}

/* ── Reasoning ── */
.reasoning-details {
  margin-bottom: 12px;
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
