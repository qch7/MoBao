<template>
  <div class="panel glass-card preview-panel">
    <div class="header preview-header">
      <div class="preview-title-group">
        <div>
          <h2>实时预览</h2>
          <p class="sub">{{ statusText }}</p>
        </div>

        <div v-if="sortedVersions.length > 0" class="version-selector" style="margin-left: 20px;">
          <el-select v-model="selectedVersionId" size="small" style="width: 280px" @change="$emit('version-change', selectedVersionId)" placeholder="选择版本快照">
            <el-option
              v-for="v in sortedVersions"
              :key="v.id"
              :value="v.id"
              :label="'v' + v.version_num + ' [' + v.target_kind_label + '] - ' + v.user_prompt"
            ></el-option>
          </el-select>
        </div>

        <el-tabs v-if="previewableTabs.length" v-model="currentTab" class="header-tabs" @tab-change="(name) => $emit('tab-change', name)">
          <el-tab-pane
            v-for="tab in previewableTabs"
            :key="tab.name"
            :label="tab.label"
            :name="tab.name"
          />
        </el-tabs>
      </div>
      <button class="ghost-btn expand-btn" @click="$emit('toggle-expand')">
        {{ previewExpanded ? '收起预览' : '展开预览' }}
      </button>
    </div>

    <div v-if="hydratingCourseware || (generating && !coursewareId)" class="state">
      正在加载课件预览...
    </div>
    <div v-else-if="!coursewareId" class="state">
      生成完成后，预览会直接显示在这里。
    </div>
    <template v-else>
      <div class="tags">
        <span v-if="courseware.topic" class="tag">主题：{{ courseware.topic }}</span>
        <span v-if="courseware.subject" class="tag">学科：{{ courseware.subject }}</span>
        <span v-if="courseware.grade_level" class="tag">学段：{{ courseware.grade_level }}</span>
      </div>

      <div class="tab-content-area">
        <!-- PPT 预览 -->
        <div v-show="currentTab === 'ppt'" class="preview-shell">
          <div v-if="previewLoading.ppt" class="state">PPT 正在加载...</div>
          <div v-else-if="pptPdfUrl" class="pdf-wrap">
            <iframe class="pdf-frame" :src="pptPdfUrl" title="PPT PDF 预览"></iframe>
          </div>
          <div v-else-if="pptData" class="office-wrap">
            <VueOfficePptx :src="pptData" class="office-view" @rendered="onPptRendered" @error="onPptError" />
          </div>
          <div v-else class="fallback">
            <p>{{ previewError.ppt || 'PPT 在线预览不可用，已回退到结构摘要。' }}</p>
            <div v-if="pptOutlineSlides.length" class="outline-list">
              <div v-for="(slide, index) in pptOutlineSlides" :key="index" class="outline-item">
                <strong>{{ slide.title || `第 ${index + 1} 页` }}</strong>
                <p>{{ slide.notes || formatSlideContent(slide.content) }}</p>
              </div>
            </div>
          </div>
        </div>

        <!-- Word 预览 -->
        <div v-show="currentTab === 'word'" class="preview-shell">
          <div v-if="previewLoading.word" class="state">Word 正在加载...</div>
          <div v-else-if="wordData" class="office-wrap word-wrap">
            <VueOfficeDocx :src="wordData" class="office-view word-view" @rendered="onWordRendered" @error="onWordError" />
          </div>
          <div v-else class="fallback">
            <p>{{ previewError.word || 'Word 在线预览不可用，已回退到摘要。' }}</p>
            <pre class="plain-text">{{ lessonPlanFallbackText }}</pre>
          </div>
        </div>

        <!-- 小游戏预览 -->
        <div v-show="currentTab === 'game'" class="preview-shell">
          <div v-if="previewLoading.game" class="state">小游戏正在加载...</div>
          <div v-else-if="gameHtml" class="game-wrap">
            <iframe
              class="game-frame"
              :srcdoc="gameHtml"
              title="小游戏预览"
              sandbox="allow-scripts allow-same-origin"
            ></iframe>
            <button class="ghost-btn" @click="$emit('download-kind', 'game')">在新窗口打开</button>
          </div>
          <div v-else class="fallback">
            <p>{{ previewError.game || '小游戏预览不可用，可以直接下载查看。' }}</p>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import VueOfficeDocx from '@vue-office/docx'
import '@vue-office/docx/lib/index.css'
import VueOfficePptx from '@vue-office/pptx'

const props = defineProps({
  courseware: { type: Object, default: () => ({}) },
  coursewareId: { type: String, default: '' },
  generating: { type: Boolean, default: false },
  hydratingCourseware: { type: Boolean, default: false },
  previewExpanded: { type: Boolean, default: false },
  statusText: { type: String, default: '等待生成' },
  previewableTabs: { type: Array, default: () => [] },
  sortedVersions: { type: Array, default: () => [] },
  activeTab: { type: String, default: 'ppt' },
  currentVersionId: { type: String, default: '' },
  // Preview data
  pptPdfUrl: { type: String, default: '' },
  pptData: { type: null, default: null },
  wordData: { type: null, default: null },
  gameHtml: { type: String, default: '' },
  previewLoading: { type: Object, default: () => ({ ppt: false, word: false, game: false }) },
  previewError: { type: Object, default: () => ({ ppt: '', word: '', game: '' }) },
  pptOutlineSlides: { type: Array, default: () => [] },
  lessonPlanFallbackText: { type: String, default: '' },
})

const emit = defineEmits(['toggle-expand', 'version-change', 'tab-change', 'download-kind', 'ppt-error', 'word-error'])

const currentTab = ref(props.activeTab)
const selectedVersionId = ref(props.currentVersionId)

watch(() => props.activeTab, (val) => { currentTab.value = val })
watch(() => props.currentVersionId, (val) => { selectedVersionId.value = val })

const formatSlideContent = (content) => {
  if (!Array.isArray(content) || content.length === 0) return '暂无内容摘要。'
  return content.join('；')
}

const onPptRendered = () => {}
const onPptError = (e) => {
  emit('ppt-error', e)
}

const onWordRendered = () => {}
const onWordError = (e) => {
  emit('word-error', e)
}
</script>

<style scoped>
.preview-panel {
  padding: 24px;
  min-height: 0;
  overflow: hidden;
}

.preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  padding-bottom: 0;
  gap: 16px;
}

.preview-title-group {
  display: flex;
  align-items: center;
  gap: 24px;
  flex: 1;
  min-width: 0;
}

.preview-header h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--ink-black, #1a1a1a);
  letter-spacing: 0.5px;
  white-space: nowrap;
}

.sub {
  margin: 2px 0 0;
  color: var(--text-muted, #888);
  font-size: 12px;
  line-height: 1.4;
}

.expand-btn {
  flex-shrink: 0;
  min-width: 100px;
}

/* Tabs */
.header-tabs {
  margin: 0;
  flex-shrink: 0;
}

.header-tabs :deep(.el-tabs__header) {
  margin: 0;
  border-bottom: none;
}

.header-tabs :deep(.el-tabs__nav-wrap::after) {
  display: none;
}

.header-tabs :deep(.el-tabs__item) {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  padding: 0 16px;
  height: 36px;
  line-height: 36px;
  transition: color 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.header-tabs :deep(.el-tabs__item.is-active) {
  color: var(--cinnabar, #c4464a);
  font-weight: 600;
}

.header-tabs :deep(.el-tabs__active-bar) {
  background-color: var(--cinnabar, #c4464a);
  height: 3px;
  border-radius: 3px 3px 0 0;
}

.header-tabs :deep(.el-tabs__content) {
  display: none;
}

/* Tab content */
.tab-content-area {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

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
}

.preview-panel > .tags {
  display: none;
}

/* States */
.state,
.fallback {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 100%;
  padding: 40px;
  color: var(--text-muted, #888);
  text-align: center;
  font-size: 14px;
  line-height: 1.6;
  background: rgba(255, 255, 255, 0.3);
  border-radius: 16px;
  border: 1px dashed var(--border-color, #ccc);
}

/* Preview shell */
.preview-shell {
  height: 100%;
  min-height: 0;
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 16px;
  background: rgba(255, 252, 245, 0.8);
  box-shadow: inset 0 2px 10px rgba(0,0,0,0.02);
  overflow: hidden;
  position: relative;
}

/* Office views */
.office-wrap {
  height: 100%;
  overflow: auto;
  background: #fdfbf7;
}

.word-wrap {
  min-width: 0;
  min-height: 0;
  height: 100%;
  max-height: 100%;
  padding: 16px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.pdf-wrap {
  height: 100%;
  padding: 16px;
  background: #fcfcfc;
}

.pdf-frame {
  width: 100%;
  height: 100%;
  min-height: 720px;
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 14px;
  background: #fff;
}

.office-view {
  min-height: 100%;
}

.word-view {
  width: 100%;
  min-width: 0;
  min-height: 100%;
}

.word-view :deep(.docx-wrapper) {
  width: 100%;
  height: auto !important;
  min-width: 0;
  padding: 0 !important;
  background: transparent !important;
  overflow: visible !important;
}

.word-view :deep(.docx) {
  width: min(100%, 960px) !important;
  max-width: 100% !important;
  margin: 0 auto !important;
  box-sizing: border-box;
}

.word-view :deep(.docx > section) {
  box-sizing: border-box;
  max-width: 100% !important;
  margin-left: auto !important;
  margin-right: auto !important;
}

/* Outline fallback */
.outline-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 24px;
  width: 100%;
  max-width: 600px;
}

.outline-item {
  padding: 16px 20px;
  border-radius: 14px;
  border: 1px solid rgba(0,0,0,0.06);
  background: #fff;
  box-shadow: 0 4px 12px rgba(0,0,0,0.02);
  text-align: left;
}

.outline-item strong {
  display: block;
  font-size: 15px;
  color: var(--ink-black);
  margin-bottom: 8px;
}

.outline-item p,
.plain-text {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--text-secondary);
  font-size: 14px;
}

.plain-text {
  text-align: left;
  background: #fff;
  padding: 24px;
  border-radius: 14px;
  border: 1px solid rgba(0,0,0,0.06);
  width: 100%;
  max-width: 680px;
  overflow-y: auto;
  max-height: 60vh;
}

/* Game */
.game-wrap {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 16px;
  background: #fcfcfc;
}

.game-frame {
  flex: 1;
  width: 100%;
  min-height: 480px;
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(0,0,0,0.04);
}

.game-wrap .ghost-btn {
  align-self: flex-end;
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: transparent;
}

.game-wrap .ghost-btn:hover {
  background: rgba(197, 61, 67, 0.05);
}

/* Shared button styles */
.ghost-btn {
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
  border: 1px solid var(--border-color, #e5e5e5);
  background: rgba(255, 255, 255, 0.9);
  color: var(--ink-black, #333);
}

.ghost-btn:hover:not(:disabled) {
  border-color: rgba(197, 61, 67, 0.4);
  background: rgba(255, 255, 255, 1);
  box-shadow: 0 4px 12px rgba(197, 61, 67, 0.05);
  transform: translateY(-1px);
}

@media (max-width: 992px) {
  .preview-panel {
    height: 70vh;
  }
  .game-frame {
    min-height: 400px;
  }
  .pdf-frame {
    min-height: 560px;
  }
}

@media (max-width: 768px) {
  .expand-btn {
    width: 100%;
  }
  .preview-header {
    flex-wrap: wrap;
  }
}
</style>
