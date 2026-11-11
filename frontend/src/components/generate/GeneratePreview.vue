<template>
  <div class="panel glass-card preview-panel">
    <!-- Header -->
    <div class="preview-header">
      <div class="preview-title-row">
        <div class="preview-title-left">
          <span class="header-seal">览</span>
          <div>
            <h2 class="serif">实时预览</h2>
            <p class="sub">{{ statusText }}</p>
          </div>
        </div>

        <div class="preview-controls">
          <FileVersionTree
            v-if="fileTreeNodes.length > 0"
            :nodes="fileTreeNodes"
            :current-file-id="currentFileId"
            compact
            @select="$emit('file-select', $event)"
            @branch="$emit('file-branch', $event)"
          />

          <button class="expand-btn" @click="$emit('toggle-expand')">
            {{ previewExpanded ? '收起' : '展开' }}
          </button>
        </div>
      </div>

      <el-tabs
        v-if="previewableTabs.length"
        v-model="currentTab"
        class="header-tabs"
        @tab-change="(name) => $emit('tab-change', name)"
      >
        <el-tab-pane
          v-for="tab in previewableTabs"
          :key="tab.name"
          :label="tab.label"
          :name="tab.name"
        />
      </el-tabs>
    </div>

    <!-- Loading / Empty State -->
    <div v-if="hydratingCourseware || (generating && !previewableTabs.length)" class="empty-state">
      <div class="empty-icon loading-icon">
        <span class="ink-brush serif">墨</span>
      </div>
      <p class="empty-title serif">正在生成课件...</p>
      <p class="empty-desc">墨迹尚未干，请稍候片刻</p>
    </div>
    <div v-else-if="!coursewareId" class="empty-state">
      <div class="empty-icon">
        <span class="ink-scroll serif">卷</span>
      </div>
      <p class="empty-title serif">等待落笔</p>
      <p class="empty-desc">配置好参数后点击「开始生成」，预览将在此呈现</p>
    </div>

    <!-- Preview Content -->
    <template v-else>
      <div class="tab-content-area">
        <!-- PPT 预览 -->
        <div v-show="currentTab === 'ppt'" class="preview-shell">
          <ul v-if="pptQualityWarnings.length" class="quality-warnings" role="status">
            <li v-for="warning in pptQualityWarnings" :key="warning">{{ warning }}</li>
          </ul>
          <div v-if="previewLoading.ppt" class="state-inline">
            <span class="state-dot"></span> PPT 正在加载...
          </div>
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
          <div v-if="previewLoading.word" class="state-inline">
            <span class="state-dot"></span> Word 正在加载...
          </div>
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
          <div v-if="previewLoading.game" class="state-inline">
            <span class="state-dot"></span> 小游戏正在加载...
          </div>
          <div v-else-if="gameHtml" class="game-wrap">
            <iframe
              class="game-frame"
              :srcdoc="sandboxedGameHtml"
              title="小游戏预览"
              sandbox="allow-scripts allow-popups allow-modals"
            ></iframe>
            <button class="game-open-btn" @click="$emit('download-kind', 'game')">
              ↗ 在新窗口打开
            </button>
          </div>
          <div v-else class="fallback">
            <p>{{ previewError.game || '小游戏预览不可用，可以直接下载查看。' }}</p>
          </div>
        </div>
      </div>

      <!-- Asset Panel (below preview content) -->
      <FileAssetPanel
        v-if="fileAssets.length > 0"
        :assets="fileAssets"
        @download="(id, name) => $emit('download-asset', id)"
      />
    </template>
  </div>
</template>

<script setup>
import { computed, defineAsyncComponent, ref, watch } from 'vue'
// Office 预览库体积很大，只在真正打开 PPT / Word 预览时再加载
const VueOfficeDocx = defineAsyncComponent(() => Promise.all([
  import('@vue-office/docx'),
  import('@vue-office/docx/lib/index.css'),
]).then(([mod]) => mod.default))
const VueOfficePptx = defineAsyncComponent(() => import('@vue-office/pptx'))
import FileVersionTree from './FileVersionTree.vue'
import FileAssetPanel from './FileAssetPanel.vue'

const props = defineProps({
  courseware: { type: Object, default: () => ({}) },
  coursewareId: { type: String, default: '' },
  generating: { type: Boolean, default: false },
  pptQualityWarnings: { type: Array, default: () => [] },
  hydratingCourseware: { type: Boolean, default: false },
  previewExpanded: { type: Boolean, default: false },
  statusText: { type: String, default: '等待生成' },
  previewableTabs: { type: Array, default: () => [] },
  fileTreeNodes: { type: Array, default: () => [] },
  activeTab: { type: String, default: 'ppt' },
  currentFileId: { type: String, default: '' },
  fileAssets: { type: Array, default: () => [] },
  pptPdfUrl: { type: String, default: '' },
  pptData: { type: null, default: null },
  wordData: { type: null, default: null },
  gameHtml: { type: String, default: '' },
  previewLoading: { type: Object, default: () => ({ ppt: false, word: false, game: false }) },
  previewError: { type: Object, default: () => ({ ppt: '', word: '', game: '' }) },
  pptOutlineSlides: { type: Array, default: () => [] },
  lessonPlanFallbackText: { type: String, default: '' },
})

const emit = defineEmits(['toggle-expand', 'file-select', 'file-branch', 'tab-change', 'download-kind', 'download-asset', 'ppt-error', 'word-error'])

// 小游戏 HTML 由 LLM 生成，iframe 不再给 allow-same-origin（否则游戏脚本能读到本站的登录令牌）。
// 没有同源权限时访问 localStorage 会抛 SecurityError，这里注入一个内存版替身，保证游戏里的存档逻辑不报错。
const GAME_STORAGE_SHIM = `<script>(function(){function mk(){var d={};return{getItem:function(k){return Object.prototype.hasOwnProperty.call(d,k)?d[k]:null},setItem:function(k,v){d[k]=String(v)},removeItem:function(k){delete d[k]},clear:function(){d={}},key:function(i){return Object.keys(d)[i]||null},get length(){return Object.keys(d).length}}}['localStorage','sessionStorage'].forEach(function(n){try{window[n].length}catch(e){try{Object.defineProperty(window,n,{value:mk(),configurable:true})}catch(_){}}})})();<\/script>`

const sandboxedGameHtml = computed(() => (props.gameHtml ? GAME_STORAGE_SHIM + props.gameHtml : ''))

const currentTab = ref(props.activeTab)

watch(() => props.activeTab, (val) => { currentTab.value = val })

const formatSlideContent = (content) => {
  if (!Array.isArray(content) || content.length === 0) return '暂无内容摘要。'
  return content.join('；')
}

const onPptRendered = () => {}
const onPptError = (e) => { emit('ppt-error', e) }
const onWordRendered = () => {}
const onWordError = (e) => { emit('word-error', e) }
</script>

<style scoped>
.quality-warnings {
  margin: 0 0 12px;
  padding: 12px 16px 12px 30px;
  border: 1px solid #e7d1a8;
  border-radius: 8px;
  color: #7f5723;
  background: #fff8eb;
  font-size: 13px;
}
/* ── Panel ── */
.preview-panel {
  padding: 0;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: linear-gradient(170deg, rgba(255,252,245,0.95) 0%, rgba(245,240,232,0.88) 100%);
}

/* ── Header ── */
.preview-header {
  padding: 20px 24px 0;
  position: relative;
}

.preview-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 24px;
  right: 24px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--amber, #C9A96E), transparent);
  opacity: 0.25;
}

.preview-title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;
}

.preview-title-left {
  display: flex;
  align-items: center;
  gap: 12px;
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

.preview-header h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-black, #2C2C2C);
  letter-spacing: 1px;
  white-space: nowrap;
}

.sub {
  margin: 2px 0 0;
  color: var(--text-muted, #9C9488);
  font-size: 12px;
  line-height: 1.3;
}

.preview-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.expand-btn {
  padding: 6px 16px;
  font-size: 12px;
  font-weight: 600;
  font-family: inherit;
  border: 1.5px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-sm, 6px);
  background: rgba(255,255,255,0.8);
  color: var(--text-secondary, #6B6358);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
  white-space: nowrap;
}

.expand-btn:hover {
  border-color: var(--cinnabar, #C53D43);
  color: var(--cinnabar, #C53D43);
  background: rgba(197,61,67,0.04);
}

/* ── Tabs ── */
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
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-muted, #9C9488);
  padding: 0 16px;
  height: 38px;
  line-height: 38px;
  transition: color 0.25s ease;
}

.header-tabs :deep(.el-tabs__item:hover) {
  color: var(--text-secondary, #6B6358);
}

.header-tabs :deep(.el-tabs__item.is-active) {
  color: var(--cinnabar, #C53D43);
  font-weight: 600;
}

.header-tabs :deep(.el-tabs__active-bar) {
  background-color: var(--cinnabar, #C53D43);
  height: 2.5px;
  border-radius: 2px 2px 0 0;
}

.header-tabs :deep(.el-tabs__content) {
  display: none;
}

/* ── Empty State ── */
.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  padding: 40px 32px;
  margin: 16px 24px 24px;
  border-radius: var(--radius-lg, 16px);
  border: 1.5px dashed var(--border-color, rgba(44,44,44,0.1));
  background: radial-gradient(ellipse at 50% 40%, rgba(201,169,110,0.04) 0%, transparent 70%);
}

.empty-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border: 2px solid var(--cinnabar, #C53D43);
  border-radius: 6px;
  color: var(--cinnabar, #C53D43);
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 16px;
  opacity: 0.6;
  transform: rotate(-3deg);
}

.loading-icon {
  animation: float 2.5s ease-in-out infinite;
}

@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-8px); }
}

.empty-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-black, #2C2C2C);
  margin-bottom: 6px;
  letter-spacing: 1px;
}

.empty-desc {
  font-size: 13px;
  color: var(--text-muted, #9C9488);
  line-height: 1.5;
}

/* ── Tab Content ── */
.tab-content-area {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  padding: 16px 24px 24px;
}

/* ── Preview Shell ── */
.preview-shell {
  height: 100%;
  min-height: 0;
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  border-radius: var(--radius-lg, 16px);
  background: rgba(255, 252, 245, 0.6);
  box-shadow: inset 0 2px 8px rgba(44,44,44,0.02);
  overflow: hidden;
  position: relative;
}

/* ── Inline State ── */
.state-inline {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 100%;
  padding: 40px;
  color: var(--text-muted, #9C9488);
  font-size: 14px;
}

.state-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--cinnabar, #C53D43);
  animation: pulse 1.4s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.3; transform: scale(0.85); }
}

/* ── Fallback ── */
.fallback {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 100%;
  padding: 40px;
  color: var(--text-muted, #9C9488);
  text-align: center;
  font-size: 14px;
  line-height: 1.6;
}

/* ── Office Views ── */
.office-wrap {
  height: 100%;
  overflow: auto;
  background: rgba(253,251,247,0.8);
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
  background: rgba(252,252,252,0.8);
}

.pdf-frame {
  width: 100%;
  height: 100%;
  min-height: 720px;
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  border-radius: var(--radius-md, 10px);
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

/* ── Outline Fallback ── */
.outline-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 20px;
  width: 100%;
  max-width: 600px;
}

.outline-item {
  padding: 14px 18px;
  border-radius: var(--radius-md, 10px);
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  background: rgba(255,255,255,0.9);
  box-shadow: var(--shadow-sm, 0 2px 8px rgba(44,44,44,0.04));
  text-align: left;
}

.outline-item strong {
  display: block;
  font-size: 14px;
  color: var(--ink-black, #2C2C2C);
  margin-bottom: 6px;
}

.outline-item p,
.plain-text {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--text-secondary, #6B6358);
  font-size: 13px;
}

.plain-text {
  text-align: left;
  background: rgba(255,255,255,0.9);
  padding: 20px;
  border-radius: var(--radius-md, 10px);
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  width: 100%;
  max-width: 680px;
  overflow-y: auto;
  max-height: 60vh;
}

/* ── Game ── */
.game-wrap {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  background: rgba(252,252,252,0.8);
}

.game-frame {
  flex: 1;
  width: 100%;
  min-height: 480px;
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  border-radius: var(--radius-md, 10px);
  background: #fff;
  box-shadow: var(--shadow-sm, 0 2px 8px rgba(44,44,44,0.04));
}

.game-open-btn {
  align-self: flex-end;
  padding: 6px 14px;
  font-size: 12px;
  font-weight: 600;
  font-family: inherit;
  border: 1.5px solid var(--cinnabar, #C53D43);
  border-radius: var(--radius-sm, 6px);
  background: transparent;
  color: var(--cinnabar, #C53D43);
  cursor: pointer;
  transition: var(--transition-fast, all 0.2s ease);
}

.game-open-btn:hover {
  background: rgba(197, 61, 67, 0.06);
}

/* ── Responsive ── */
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
  .preview-title-row {
    flex-wrap: wrap;
  }
  .preview-controls {
    width: 100%;
    justify-content: flex-end;
  }
  .tab-content-area {
    padding: 12px 16px 16px;
  }
}
</style>
