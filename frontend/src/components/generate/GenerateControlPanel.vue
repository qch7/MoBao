<template>
  <div v-show="!previewExpanded" class="panel glass-card control-panel">
    <!-- Header -->
    <div class="ctrl-header">
      <div class="ctrl-header-left">
        <span class="header-seal">造</span>
        <h2 class="serif">课件工作台</h2>
      </div>
      <button class="back-link" @click="$emit('go-back')">
        <span class="back-icon">←</span> 返回对话
      </button>
    </div>

    <div class="ctrl-body">
      <!-- 教学意图 -->
      <div class="ctrl-section">
        <div class="ctrl-section-title"><i class="section-dot"></i>教学意图</div>
        <div v-if="intentTags.length" class="tags">
          <span v-for="tag in intentTags" :key="tag.label" class="tag">
            <span class="tag-label">{{ tag.label }}</span>
            <span class="tag-value">{{ tag.value }}</span>
          </span>
        </div>
        <p v-else class="hint">暂无完整教学意图，可返回对话补充。</p>
      </div>

      <!-- 生成模式 -->
      <div class="ctrl-section">
        <div class="ctrl-section-title"><i class="section-dot"></i>生成模式</div>
        <div class="mode-grid">
          <button class="mode-card" :class="{ active: mode === 'fast' }" @click="selectMode('fast')">
            <span class="mode-label">快速模式</span>
            <span class="mode-desc">标准质量，快速出稿</span>
          </button>
          <button
            class="mode-card"
            :class="{ active: mode === 'deep_research' }"
            @click="selectMode('deep_research')"
          >
            <span class="mode-label">深度调研</span>
            <span class="mode-desc">联网搜索，内容更丰富</span>
          </button>
        </div>
        <div v-if="mode === 'deep_research'" class="toggle-group">
          <label class="toggle"><span>联网搜索</span><el-switch v-model="enableWebSearch" /></label>
          <label class="toggle" title="需要 Codex 引擎及其图像生成技能，其他引擎会忽略此项"><span>AI 图片生成（Codex）</span><el-switch v-model="enableAiImage" /></label>
        </div>
      </div>

      <!-- 生成内容 -->
      <div class="ctrl-section">
        <div class="ctrl-section-title"><i class="section-dot"></i>生成内容</div>
        <div class="content-checks">
          <label class="content-card" :class="{ checked: generatePpt }">
            <el-checkbox v-model="generatePpt" />
            <span class="content-text">PPT 幻灯片</span>
          </label>
          <label class="content-card" :class="{ checked: generateWord }">
            <el-checkbox v-model="generateWord" />
            <span class="content-text">Word 教案</span>
          </label>
          <label class="content-card" :class="{ checked: generateGame }">
            <el-checkbox v-model="generateGame" />
            <span class="content-text">互动小游戏</span>
          </label>
        </div>
        <div v-if="generateGame" class="game-type-select">
          <span class="small-label">游戏类型</span>
          <el-select
            v-model="gameType"
            size="small"
            class="ink-select"
            popper-class="ink-select-dropdown"
            style="width: 100%"
          >
            <el-option label="选择题" value="quiz" />
            <el-option label="连线配对" value="matching" />
            <el-option label="排序游戏" value="sorting" />
            <el-option label="填空游戏" value="fillblank" />
          </el-select>
        </div>
      </div>

      <!-- 二次定稿 -->
      <div class="ctrl-section" v-if="coursewareId && (activeTab === 'ppt' || activeTab === 'word')">
        <div class="ctrl-section-title">
          <i class="section-dot"></i>
          基于对话二次定稿
          <span class="edit-target-badge">{{ activeTab === 'ppt' ? 'PPT' : 'Word' }}</span>
        </div>
        <textarea
          class="edit-textarea"
          v-model="editPrompt"
          rows="3"
          :placeholder="activeTab === 'ppt'
            ? '例如：将第一页幻灯片背景修改为蓝色并加粗标题...'
            : '例如：将教学重难点修改得更符合初学者的水平...'"
          :disabled="editing || generating"
        ></textarea>
        <button
          class="edit-submit-btn"
          :disabled="editing || generating || !editPrompt.trim()"
          @click="$emit('submit-edit', editPrompt.trim())"
        >
          {{ editing ? '正在修改...' : '发送修改指令' }}
        </button>
      </div>
    </div>

    <!-- Footer -->
    <div class="ctrl-footer">
      <section v-if="generationTask" class="task-progress" aria-live="polite">
        <strong>{{ generationTask.stage }}</strong>
        <ul>
          <li v-for="(step, kind) in generationTask.steps" :key="kind" :class="`task-${step.status}`">
            <span>{{ step.label }}</span>
            <span>{{ taskStatusLabel(step.status) }}</span>
            <p v-if="step.detail" class="task-detail">{{ step.detail }}</p>
            <p v-if="step.error" class="task-error">{{ step.error }}</p>
          </li>
        </ul>
        <button v-if="generationTask.retryable" class="export-btn" :disabled="generating || editing" @click="$emit('retry')">
          仅重试失败项
        </button>
        <p v-if="generationTask.error_message && !generationTask.retryable" class="task-error">{{ generationTask.error_message }}</p>
      </section>
      <p v-if="taskConnectionError" class="task-error" role="status">{{ taskConnectionError }}</p>
      <button class="generate-btn" :disabled="!canGenerate" @click="$emit('generate')">
        <span class="generate-btn-text">{{ editing ? '正在修改...' : generating ? '正在生成...' : '开始生成' }}</span>
      </button>
      <p v-if="!currentSessionId" class="hint compact">当前没有可用会话，无法发起生成。</p>
      <p v-else-if="generating" class="hint compact generating-hint">任务在后台执行，刷新页面后可继续查看进度。已完成产物会自动加载。</p>

      <template v-if="coursewareId">
        <div class="export-grid">
          <button
            v-for="f in downloadableFiles"
            :key="f.id"
            class="export-btn"
            @click="$emit('download', f.id)"
          >
            ↓ {{ kindLabel(f.kind) }}
          </button>
          <button class="export-btn regen" :disabled="generating" @click="$emit('generate')">重新生成</button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  intentTags: { type: Array, default: () => [] },
  coursewareId: { type: String, default: '' },
  activeTab: { type: String, default: 'ppt' },
  generating: { type: Boolean, default: false },
  generationTask: { type: Object, default: null },
  taskConnectionError: { type: String, default: '' },
  editing: { type: Boolean, default: false },
  canGenerate: { type: Boolean, default: false },
  currentSessionId: { type: String, default: '' },
  downloadableFiles: { type: Array, default: () => [] },
  previewExpanded: { type: Boolean, default: false },
})

defineEmits(['go-back', 'generate', 'retry', 'submit-edit', 'download'])

const taskStatusLabel = (status) => ({
  pending: '等待', running: '进行中', completed: '已完成', failed: '失败',
}[status] || status)

const mode = ref('fast')
const enableWebSearch = ref(false)
const enableAiImage = ref(false)
const generatePpt = ref(true)
const generateWord = ref(true)
const generateGame = ref(false)
const gameType = ref('quiz')
const editPrompt = ref('')

const selectMode = (selectedMode) => {
  mode.value = selectedMode
  if (selectedMode === 'fast') {
    enableWebSearch.value = false
    enableAiImage.value = false
  } else {
    enableWebSearch.value = true
  }
}

const kindLabel = (kind) => {
  const labels = { ppt: 'PPT', word: 'Word', game: '游戏' }
  return labels[kind] || kind
}

const clearEditPrompt = () => {
  editPrompt.value = ''
}

const getGenerateParams = () => ({
  generate_ppt: generatePpt.value,
  generate_word: generateWord.value,
  generate_game: generateGame.value,
  game_type: gameType.value,
  mode: mode.value,
  enable_web_search: enableWebSearch.value,
  enable_ai_image: enableAiImage.value,
})

defineExpose({ getGenerateParams, clearEditPrompt })
</script>

<style scoped>
.task-progress {
  margin-bottom: 14px;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  font-size: 13px;
}
.task-progress ul {
  list-style: none;
  padding: 0;
  margin: 12px 0;
}
.task-progress li {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px;
  margin: 8px 0;
}
.task-running {
  color: var(--primary-color, #a73535);
  font-weight: 600;
}
.task-completed {
  color: #347852;
}
.task-failed, .task-error {
  color: #a73535;
}
.task-error {
  flex-basis: 100%;
  margin: 4px 0;
  font-size: 12px;
  overflow-wrap: anywhere;
}
.task-detail {
  flex-basis: 100%;
  margin: 4px 0;
  font-size: 12px;
  color: var(--text-secondary, #777);
}
/* ── Panel ── */
.control-panel {
  overflow: hidden;
  padding: 0;
  background: linear-gradient(170deg, rgba(255,252,245,0.95) 0%, rgba(245,240,232,0.92) 100%);
  border: 1px solid var(--border-color, rgba(44,44,44,0.1));
}

/* ── Header ── */
.ctrl-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 22px 16px;
  border-bottom: none;
  position: relative;
}

.ctrl-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 22px;
  right: 22px;
  height: 2px;
  background: linear-gradient(90deg, var(--cinnabar, #C53D43), transparent 70%);
  opacity: 0.2;
}

.ctrl-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 2px solid var(--cinnabar, #C53D43);
  border-radius: 4px;
  color: var(--cinnabar, #C53D43);
  font-family: var(--font-display, 'Noto Serif SC', serif);
  font-weight: 700;
  font-size: 13px;
  transform: rotate(-3deg);
  flex-shrink: 0;
}

.ctrl-header h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-black, #2C2C2C);
  letter-spacing: 1px;
}

.back-link {
  background: none;
  border: none;
  color: var(--text-muted, #9C9488);
  font-size: 13px;
  cursor: pointer;
  padding: 5px 10px;
  border-radius: var(--radius-sm, 6px);
  transition: var(--transition-fast, all 0.2s ease);
  font-family: inherit;
  display: flex;
  align-items: center;
  gap: 4px;
}

.back-link:hover {
  color: var(--cinnabar, #C53D43);
  background: var(--cinnabar-glow, rgba(197,61,67,0.15));
}

.back-icon {
  font-size: 15px;
  transition: transform 0.2s ease;
}

.back-link:hover .back-icon {
  transform: translateX(-2px);
}

/* ── Body ── */
.ctrl-body {
  flex: 1;
  padding: 8px 20px 8px;
  display: flex;
  flex-direction: column;
  gap: 0;
  overflow-y: auto;
}

.ctrl-section {
  padding: 14px 0;
}

.ctrl-section + .ctrl-section {
  border-top: 1px solid rgba(44,44,44,0.05);
}

.ctrl-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary, #6B6358);
  letter-spacing: 0.5px;
}

.section-dot {
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: var(--cinnabar, #C53D43);
  opacity: 0.6;
  flex-shrink: 0;
}

/* ── Tags ── */
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: var(--radius-sm, 6px);
  border: 1px solid rgba(197, 61, 67, 0.12);
  background: rgba(197, 61, 67, 0.04);
  font-size: 12.5px;
  transition: var(--transition-fast, all 0.2s ease);
}

.tag:hover {
  background: rgba(197, 61, 67, 0.08);
  border-color: rgba(197, 61, 67, 0.2);
}

.tag-label {
  color: var(--text-muted, #9C9488);
  font-weight: 400;
}

.tag-value {
  color: var(--cinnabar, #C53D43);
  font-weight: 600;
}

/* ── Mode Cards ── */
.mode-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.mode-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 14px 10px 12px;
  border: 1.5px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-md, 10px);
  background: rgba(255,255,255,0.8);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
  font-family: inherit;
}

.mode-card:hover {
  border-color: var(--border-strong, rgba(44,44,44,0.2));
  background: rgba(255,255,255,1);
  box-shadow: var(--shadow-sm, 0 2px 8px rgba(44,44,44,0.06));
  transform: translateY(-1px);
}

.mode-card.active {
  border-color: var(--cinnabar, #C53D43);
  background: rgba(197, 61, 67, 0.04);
  box-shadow: 0 0 0 3px var(--cinnabar-glow, rgba(197,61,67,0.15));
}

.mode-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-black, #2C2C2C);
}

.mode-card.active .mode-label {
  color: var(--cinnabar, #C53D43);
}

.mode-desc {
  font-size: 11px;
  color: var(--text-muted, #9C9488);
  line-height: 1.3;
}

/* ── Toggle Group ── */
.toggle-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}

.toggle {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: rgba(255, 255, 255, 0.6);
  border: 1px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-sm, 6px);
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text-secondary, #6B6358);
  transition: background 0.2s;
}

.toggle:hover {
  background: rgba(255, 255, 255, 0.9);
}

/* ── Content Checks ── */
.content-checks {
  display: flex;
  flex-direction: column;
  gap: 0;
  border: 1px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-sm, 6px);
  overflow: hidden;
  background: rgba(255,255,255,0.6);
}

.content-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 14px;
  border: none;
  border-bottom: 1px solid rgba(44,44,44,0.05);
  background: transparent;
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary, #6B6358);
  border-radius: 0;
}

.content-card:last-child {
  border-bottom: none;
}

.content-card:hover {
  background: rgba(255,255,255,0.8);
}

.content-card.checked {
  background: rgba(91, 140, 90, 0.04);
  color: var(--ink-black, #2C2C2C);
}

.content-card :deep(.el-checkbox) {
  --el-checkbox-checked-bg-color: var(--jade, #5B8C5A);
  --el-checkbox-checked-input-border-color: var(--jade, #5B8C5A);
}

.content-text {
  flex: 1;
}

/* ── Game Type ── */
.game-type-select {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}

/* ── Edit Section ── */
.edit-target-badge {
  font-size: 11px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--indigo-glow, rgba(61,90,128,0.12));
  color: var(--indigo, #3D5A80);
  font-weight: 600;
  margin-left: 4px;
}

.edit-textarea {
  width: 100%;
  padding: 10px 14px;
  border-radius: var(--radius-sm, 6px);
  border: 1.5px solid var(--border-color, rgba(44,44,44,0.1));
  background: var(--bg-input, #FFFCF5);
  font-family: inherit;
  font-size: 13px;
  color: var(--text-primary, #2C2C2C);
  resize: none;
  outline: none;
  transition: var(--transition-fast, all 0.2s ease);
  line-height: 1.6;
}

.edit-textarea:focus {
  border-color: var(--cinnabar, #C53D43);
  box-shadow: 0 0 0 3px var(--cinnabar-glow, rgba(197,61,67,0.15));
}

.edit-textarea:disabled {
  background: rgba(0,0,0,0.02);
  color: var(--text-muted, #9C9488);
}

.edit-submit-btn {
  width: 100%;
  margin-top: 8px;
  padding: 7px 0;
  font-size: 12.5px;
  font-weight: 600;
  font-family: inherit;
  border: 1.5px solid var(--indigo, #3D5A80);
  border-radius: var(--radius-sm, 6px);
  background: transparent;
  color: var(--indigo, #3D5A80);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
}

.edit-submit-btn:hover:not(:disabled) {
  background: var(--indigo-glow, rgba(61,90,128,0.12));
}

.edit-submit-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* ── Footer ── */
.ctrl-footer {
  padding: 16px 20px 20px;
  border-top: 1px solid rgba(44,44,44,0.06);
  display: flex;
  flex-direction: column;
  gap: 8px;
  position: relative;
}

.ctrl-footer::before {
  content: '';
  position: absolute;
  top: -1px;
  left: 22px;
  right: 22px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--amber, #C9A96E), transparent);
  opacity: 0.3;
}

/* ── Generate Button ── */
.generate-btn {
  width: 100%;
  border: none;
  background: linear-gradient(135deg, var(--cinnabar, #C53D43), #a83238);
  color: #fff;
  font-weight: 700;
  font-family: inherit;
  letter-spacing: 1.5px;
  padding: 14px 16px;
  font-size: 15px;
  border-radius: var(--radius-md, 10px);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
  box-shadow: 0 4px 16px rgba(197, 61, 67, 0.25);
  position: relative;
  overflow: hidden;
}

.generate-btn::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, transparent 40%, rgba(255,255,255,0.18) 50%, transparent 60%);
  transform: translateX(-100%);
  transition: transform 0.6s ease;
}

.generate-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 6px 24px rgba(197, 61, 67, 0.35);
}

.generate-btn:hover:not(:disabled)::after {
  transform: translateX(100%);
}

.generate-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.generate-btn-text {
  position: relative;
  z-index: 1;
}

/* ── Export Grid ── */
.export-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 4px;
}

.export-btn {
  padding: 8px 10px;
  font-size: 12px;
  font-weight: 600;
  font-family: inherit;
  border: 1.5px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-sm, 6px);
  background: rgba(255,255,255,0.8);
  color: var(--text-secondary, #6B6358);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
  text-align: center;
}

.export-btn:hover:not(:disabled) {
  border-color: var(--cinnabar, #C53D43);
  color: var(--cinnabar, #C53D43);
  background: rgba(197,61,67,0.04);
  transform: translateY(-1px);
}

.export-btn.regen {
  border-style: dashed;
}

.export-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* ── Hint ── */
.small-label,
.hint {
  color: var(--text-muted, #9C9488);
  font-size: 12px;
  line-height: 1.4;
}

.hint {
  margin: 4px 0 0;
  padding: 8px 12px;
  background: rgba(44,44,44,0.02);
  border-radius: var(--radius-sm, 6px);
  border: 1px dashed var(--border-color, rgba(44,44,44,0.08));
}

.hint.compact {
  margin: 4px 0 0;
  padding: 6px 10px;
  font-size: 11.5px;
  border: none;
  background: none;
  text-align: center;
}

.generating-hint {
  animation: pulse 1.8s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

/* ── Responsive ── */
@media (max-width: 768px) {
  .ctrl-header {
    padding: 14px 16px 12px;
  }
  .ctrl-body {
    padding: 6px 14px 6px;
  }
  .ctrl-footer {
    padding: 12px 14px 16px;
  }
  .mode-grid,
  .export-grid {
    grid-template-columns: 1fr;
  }
}
</style>
