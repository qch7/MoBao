<template>
  <div v-show="!previewExpanded" class="panel glass-card control-panel">
    <div class="ctrl-header">
      <h2>课件工作台</h2>
      <button class="back-link" @click="$emit('go-back')">← 返回对话</button>
    </div>

    <div class="ctrl-body">
      <div class="ctrl-section">
        <div class="ctrl-section-title">教学意图</div>
        <div v-if="intentTags.length" class="tags">
          <span v-for="tag in intentTags" :key="tag.label" class="tag">
            {{ tag.label }}：{{ tag.value }}
          </span>
        </div>
        <p v-else class="hint">暂无完整教学意图，可返回对话补充。</p>
      </div>

      <div class="ctrl-section">
        <div class="ctrl-section-title">生成模式</div>
        <div class="card-grid">
          <button class="choice" :class="{ active: mode === 'fast' }" @click="selectMode('fast')">
            快速模式
          </button>
          <button
            class="choice"
            :class="{ active: mode === 'deep_research' }"
            @click="selectMode('deep_research')"
          >
            深度调研
          </button>
        </div>
        <div v-if="mode === 'deep_research'" class="stack">
          <label class="toggle"><span>联网搜索</span><el-switch v-model="enableWebSearch" /></label>
          <label class="toggle"><span>AI 图片生成</span><el-switch v-model="enableAiImage" /></label>
        </div>
      </div>

      <div class="ctrl-section">
        <div class="ctrl-section-title">生成内容</div>
        <div class="checks">
          <label><el-checkbox v-model="generatePpt" /> PPT 幻灯片</label>
          <label><el-checkbox v-model="generateWord" /> Word 教案</label>
          <label><el-checkbox v-model="generateGame" /> 互动小游戏</label>
        </div>
        <div v-if="generateGame" class="stack">
          <span class="small-label">游戏类型</span>
          <el-select v-model="gameType" size="small" style="width: 100%">
            <el-option label="选择题" value="quiz" />
            <el-option label="连线配拔" value="matching" />
            <el-option label="排序游戏" value="sorting" />
            <el-option label="填空游戏" value="fillblank" />
          </el-select>
        </div>
      </div>

      <div class="ctrl-section" v-if="coursewareId && (activeTab === 'ppt' || activeTab === 'word')">
        <div class="ctrl-section-title">基于对话二次定稿({{ activeTab === 'ppt' ? 'PPT' : 'Word教案' }})</div>
        <textarea class="edit-textarea" v-model="editPrompt" rows="3" :placeholder="activeTab === 'ppt' ? '例如：将第一页幻灯片背景修改为蓝色并加粗标题...' : '例如：将教学重难点修改得更符合初学者的水平，并删去活动二...'" :disabled="editing"></textarea>
        <button class="primary-btn wide" style="margin-top: 8px; font-size: 13px; padding: 6px 0;" :disabled="editing || !editPrompt.trim()" @click="$emit('submit-edit', editPrompt.trim())">
          {{ editing ? '正在打补丁更新...' : '发送修改指令' }}
        </button>
      </div>
    </div>

    <div class="ctrl-footer">
      <button class="primary-btn" :disabled="!canGenerate" @click="$emit('generate')">
        {{ generating ? '正在生成...' : '开始生成' }}
      </button>
      <p v-if="!currentSessionId" class="hint compact">当前没有可用会话，无法发起生成。</p>
      <p v-else-if="generating" class="hint compact">生成后会自动加载预览。</p>

      <template v-if="coursewareId">
        <div class="export-grid">
          <button
            v-for="f in downloadableFiles"
            :key="f.id"
            class="ghost-btn wide"
            @click="$emit('download', f.id)"
          >
            下载 {{ kindLabel(f.kind) }}
          </button>
          <button class="ghost-btn wide" :disabled="generating" @click="$emit('generate')">重新生成</button>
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
  editing: { type: Boolean, default: false },
  canGenerate: { type: Boolean, default: false },
  currentSessionId: { type: String, default: '' },
  downloadableFiles: { type: Array, default: () => [] },
  previewExpanded: { type: Boolean, default: false },
})

defineEmits(['go-back', 'generate', 'submit-edit', 'download'])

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
.control-panel {
  overflow: hidden;
  padding: 0;
  background: linear-gradient(165deg, rgba(255,255,255,0.92) 0%, rgba(252,248,243,0.95) 100%);
  border: 1px solid rgba(197, 61, 67, 0.08);
}

.ctrl-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 22px 14px;
  border-bottom: 1px solid rgba(0,0,0,0.05);
  background: linear-gradient(135deg, rgba(197,61,67,0.04) 0%, transparent 60%);
  border-radius: 20px 20px 0 0;
}

.ctrl-header h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-black, #1a1a1a);
  letter-spacing: 0.3px;
}

.back-link {
  background: none;
  border: none;
  color: var(--text-muted, #999);
  font-size: 13px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
  transition: all 0.2s;
  font-family: inherit;
}

.back-link:hover {
  color: var(--cinnabar, #c4464a);
  background: rgba(197,61,67,0.05);
}

.ctrl-body {
  flex: 1;
  padding: 12px 20px 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.ctrl-section {
  padding: 10px 0;
}

.ctrl-section + .ctrl-section {
  border-top: 1px solid rgba(0,0,0,0.04);
}

.ctrl-section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary, #555);
  letter-spacing: 0.3px;
}

.ctrl-footer {
  padding: 14px 20px 18px;
  border-top: 1px solid rgba(0,0,0,0.05);
  background: linear-gradient(0deg, rgba(252,248,243,1) 0%, transparent 100%);
  border-radius: 0 0 20px 20px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.export-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 4px;
}

/* Tags */
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.tag {
  display: inline-flex;
  align-items: center;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid rgba(197, 61, 67, 0.15);
  background: rgba(197, 61, 67, 0.04);
  font-size: 13px;
  color: var(--cinnabar, #c4464a);
  font-weight: 500;
  letter-spacing: 0.5px;
  transition: transform 0.2s ease;
}

.tag:hover {
  transform: translateY(-1px);
}

/* Buttons */
.card-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.choice,
.ghost-btn,
.primary-btn {
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
  font-family: inherit;
  font-weight: 500;
  display: flex;
  justify-content: center;
  align-items: center;
  text-align: center;
}

.choice,
.ghost-btn {
  border: 1px solid var(--border-color, #e5e5e5);
  background: rgba(255, 255, 255, 0.9);
  color: var(--ink-black, #333);
}

.choice:hover:not(:disabled),
.ghost-btn:hover:not(:disabled) {
  border-color: rgba(197, 61, 67, 0.4);
  background: rgba(255, 255, 255, 1);
  box-shadow: 0 4px 12px rgba(197, 61, 67, 0.05);
  transform: translateY(-1px);
}

.choice.active {
  border-color: var(--cinnabar, #c4464a);
  color: var(--cinnabar, #c4464a);
  background: rgba(197, 61, 67, 0.06);
  font-weight: 600;
  box-shadow: 0 0 0 3px rgba(197, 61, 67, 0.1);
}

.primary-btn {
  width: 100%;
  border: none;
  background: linear-gradient(135deg, #d35054, #ac373b);
  color: white;
  font-weight: 600;
  letter-spacing: 0.5px;
  padding: 13px 16px;
  font-size: 14px;
  box-shadow: 0 4px 16px rgba(197, 61, 67, 0.3);
  border-radius: 12px;
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(197, 61, 67, 0.4);
  background: linear-gradient(135deg, #df5b5f, #b94246);
}

.primary-btn:disabled,
.ghost-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none !important;
  box-shadow: none !important;
}

.ghost-btn.wide {
  width: 100%;
  padding: 9px 12px;
  font-size: 12px;
}

/* Forms */
.stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.toggle {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: rgba(255, 255, 255, 0.6);
  border: 1px solid var(--border-color, #eee);
  border-radius: 8px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-black);
  transition: background 0.2s;
}

.toggle:hover {
  background: rgba(255, 255, 255, 0.9);
}

.checks {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.checks label {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--border-color, #e5e5e5);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
}

.checks label:hover {
  border-color: rgba(197, 61, 67, 0.3);
  background: rgba(255, 255, 255, 0.9);
}

.checks label:has(.el-checkbox.is-checked) {
  border-color: rgba(91, 140, 90, 0.4);
  background: rgba(91, 140, 90, 0.05);
  color: var(--ink-black);
}

.small-label,
.hint {
  color: var(--text-muted, #888);
  font-size: 12px;
  line-height: 1.4;
}

.hint {
  margin: 8px 0 0;
  padding: 8px 10px;
  background: rgba(0,0,0,0.02);
  border-radius: 8px;
}

.hint.compact {
  margin: 4px 0 0;
  padding: 6px 8px;
  font-size: 11px;
}

/* Edit Textarea */
.edit-textarea {
  width: 100%;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid rgba(0,0,0,0.1);
  background: rgba(255,255,255,0.8);
  font-family: inherit;
  font-size: 13px;
  color: var(--text-color, #333);
  resize: none;
  outline: none;
  transition: all 0.2s;
}

.edit-textarea:focus {
  border-color: var(--cinnabar, #c4464a);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(197, 61, 67, 0.1);
}

.edit-textarea:disabled {
  background: rgba(0,0,0,0.02);
  color: #999;
}

@media (max-width: 768px) {
  .ctrl-header {
    padding: 14px 16px 12px;
  }
  .ctrl-body {
    padding: 10px 14px 6px;
  }
  .ctrl-footer {
    padding: 10px 14px 14px;
  }
  .card-grid,
  .export-grid {
    grid-template-columns: 1fr;
  }
}
</style>
