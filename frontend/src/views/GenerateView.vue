<template>
  <div class="generate-page">
    <section class="generate-layout">
      <!-- 左栏：配置面板 -->
      <div class="generate-config glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">造</span>
            <span>课件生成工坊</span>
          </div>
          <button class="back-link" @click="goBack">← 返回对话</button>
        </div>

        <!-- 教学意图概览 -->
        <div v-if="intentSummary" class="intent-overview">
          <h4 class="serif">教学意图概览</h4>
          <div class="intent-tags">
            <span v-for="tag in intentTags" :key="tag.label" class="intent-tag">
              <span class="tag-label">{{ tag.label }}</span>
              <span class="tag-value">{{ tag.value }}</span>
            </span>
          </div>
        </div>
        <div v-else class="intent-overview empty">
          <p class="empty-hint">未检测到教学意图，请先回到对话完善需求。</p>
        </div>

        <div class="ink-divider"></div>

        <!-- 生成模式选择 -->
        <div class="config-section">
          <h4 class="serif">生成模式</h4>
          <div class="mode-selector">
            <div
              class="mode-card"
              :class="{ active: mode === 'fast' }"
              @click="selectMode('fast')"
            >
              <div class="mode-icon">🚀</div>
              <div class="mode-info">
                <div class="mode-title">快速模式</div>
                <div class="mode-desc">基于对话上下文快速生成，速度优先</div>
              </div>
              <div class="mode-check" v-if="mode === 'fast'">✓</div>
            </div>
            <div
              class="mode-card"
              :class="{ active: mode === 'deep_research' }"
              @click="selectMode('deep_research')"
            >
              <div class="mode-icon">🔬</div>
              <div class="mode-info">
                <div class="mode-title">深度调研模式</div>
                <div class="mode-desc">自动搜索补充资料，生成更加丰富的内容</div>
              </div>
              <div class="mode-check" v-if="mode === 'deep_research'">✓</div>
            </div>
          </div>
        </div>

        <!-- 深度调研展开设置 -->
        <transition name="slide-fade">
          <div v-if="mode === 'deep_research'" class="deep-options">
            <h4 class="serif">调研增强选项</h4>
            <div class="toggle-row">
              <div class="toggle-info">
                <span class="toggle-icon">🌐</span>
                <div>
                  <div class="toggle-label">Web Search</div>
                  <div class="toggle-desc">联网搜索补充最新资料和图片到 PPT 中</div>
                </div>
              </div>
              <el-switch v-model="enableWebSearch" active-color="var(--jade)" />
            </div>
            <div class="toggle-row">
              <div class="toggle-info">
                <span class="toggle-icon">🎨</span>
                <div>
                  <div class="toggle-label">AI 图片生成</div>
                  <div class="toggle-desc">自动生成配合教学内容的氛围图和点缀图</div>
                </div>
              </div>
              <el-switch v-model="enableAiImage" active-color="var(--jade)" />
            </div>
          </div>
        </transition>

        <div class="ink-divider"></div>

        <!-- 生成内容选择 -->
        <div class="config-section">
          <h4 class="serif">生成内容</h4>
          <div class="content-checks">
            <label class="check-card" :class="{ checked: generatePpt }">
              <el-checkbox v-model="generatePpt" />
              <div class="check-info">
                <span class="check-icon">📊</span>
                <span class="check-label">PPT 幻灯片</span>
              </div>
            </label>
            <label class="check-card" :class="{ checked: generateWord }">
              <el-checkbox v-model="generateWord" />
              <div class="check-info">
                <span class="check-icon">📝</span>
                <span class="check-label">Word 教案</span>
              </div>
            </label>
            <label class="check-card" :class="{ checked: generateGame }">
              <el-checkbox v-model="generateGame" />
              <div class="check-info">
                <span class="check-icon">🎮</span>
                <span class="check-label">互动小游戏</span>
              </div>
            </label>
          </div>

          <!-- 游戏类型选择 -->
          <transition name="slide-fade">
            <div v-if="generateGame" class="game-type-select">
              <span class="game-type-label">游戏类型：</span>
              <el-select v-model="gameType" size="small" style="width: 160px">
                <el-option label="选择题" value="quiz" />
                <el-option label="连线配对" value="matching" />
                <el-option label="排序游戏" value="sorting" />
                <el-option label="填空游戏" value="fillblank" />
              </el-select>
            </div>
          </transition>
        </div>

        <div class="ink-divider"></div>

        <!-- 开始生成按钮 -->
        <div class="generate-action">
          <button
            class="generate-btn"
            :class="{ loading: generating }"
            :disabled="generating || (!generatePpt && !generateWord && !generateGame)"
            @click="startGenerate"
          >
            <span v-if="!generating">开始生成</span>
            <span v-else class="btn-loading">
              <span class="loading-dots"><span></span><span></span><span></span></span>
              生成中，请稍候…
            </span>
          </button>
          <p v-if="generating" class="generate-hint">
            {{ mode === 'deep_research' ? '深度调研模式可能需要较长时间，请耐心等候。' : '正在为您快速生成课件…' }}
          </p>
        </div>
      </div>

      <!-- 右栏：结果展示 -->
      <aside class="generate-result glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">果</span>
            <span>生成结果</span>
          </div>
        </div>

        <!-- 空状态 -->
        <div v-if="!courseware.id && !generating" class="result-empty">
          <div class="empty-art">
            <div class="empty-seal">待</div>
          </div>
          <p class="empty-title serif">等待生成</p>
          <p class="empty-desc">配置好参数后，点击"开始生成"即可。</p>
        </div>

        <!-- 生成中 -->
        <div v-else-if="generating && !courseware.id" class="result-loading">
          <div class="loading-animation">
            <div class="pulse-ring"></div>
            <div class="pulse-ring delay-1"></div>
            <div class="pulse-ring delay-2"></div>
            <div class="loading-seal serif">造</div>
          </div>
          <p class="loading-text serif">匠心打磨中…</p>
        </div>

        <!-- 生成完成 -->
        <template v-else-if="courseware.id">
          <!-- 元信息 -->
          <div class="result-meta">
            <div class="meta-chip" v-if="courseware.topic">
              <span class="chip-icon">📌</span> {{ courseware.topic }}
            </div>
            <div class="meta-chip" v-if="courseware.subject">
              <span class="chip-icon">📚</span> {{ courseware.subject }}
            </div>
            <div class="meta-chip" v-if="courseware.grade_level">
              <span class="chip-icon">🎓</span> {{ courseware.grade_level }}
            </div>
          </div>

          <!-- Tab 切换 -->
          <el-tabs v-model="activeTab" class="result-tabs">
            <el-tab-pane label="PPT 结构" name="ppt" v-if="courseware.ppt_path">
              <div class="slide-list">
                <div
                  v-for="(slide, index) in courseware.slides || []"
                  :key="index"
                  class="slide-card"
                >
                  <div class="slide-num serif">{{ index + 1 }}</div>
                  <div class="slide-info">
                    <div class="slide-title">{{ slide.title }}</div>
                    <p class="slide-notes">{{ slide.notes }}</p>
                  </div>
                </div>
                <div v-if="!courseware.slides?.length" class="tab-empty">
                  PPT 已生成，结构数据暂无。
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="教案概要" name="plan" v-if="courseware.word_path">
              <div class="plan-text-wrap">
                <p class="plan-text">
                  {{ courseware.lesson_plan_summary || '教案已生成，概要信息暂无。' }}
                </p>
              </div>
            </el-tab-pane>

            <el-tab-pane label="互动小游戏" name="game" v-if="courseware.game_path">
              <p class="plan-text">小游戏已生成，可点击下方按钮预览或下载。</p>
              <button class="game-preview-btn" @click="openGamePreview">预览小游戏</button>
            </el-tab-pane>
          </el-tabs>

          <!-- 下载区 -->
          <div class="download-section">
            <h4 class="serif">导出文件</h4>
            <div class="download-btns">
              <button
                v-if="courseware.ppt_path"
                class="download-btn"
                @click="download('ppt')"
              >
                📊 下载 PPT
              </button>
              <button
                v-if="courseware.word_path"
                class="download-btn"
                @click="download('word')"
              >
                📝 下载教案
              </button>
              <button
                v-if="courseware.game_path"
                class="download-btn"
                @click="download('game')"
              >
                🎮 下载小游戏
              </button>
            </div>
          </div>

          <div class="ink-divider"></div>

          <!-- 返回按钮 -->
          <div class="result-actions">
            <button class="action-btn outline" @click="goBack">返回对话继续优化</button>
            <button class="action-btn outline" @click="goToPreview" v-if="courseware.id">
              查看完整预览
            </button>
          </div>
        </template>
      </aside>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { chatApi, coursewareApi } from '../api'

const route = useRoute()
const router = useRouter()

// 配置状态
const mode = ref('fast')
const enableWebSearch = ref(true)
const enableAiImage = ref(false)
const generatePpt = ref(true)
const generateWord = ref(true)
const generateGame = ref(false)
const gameType = ref('quiz')
const generating = ref(false)

// 教学意图
const intentData = ref(null)
const intentSummary = ref('')
const intentTags = computed(() => {
  if (!intentData.value) return []
  const i = intentData.value
  const tags = []
  if (i.subject) tags.push({ label: '学科', value: i.subject })
  if (i.topic) tags.push({ label: '主题', value: i.topic })
  if (i.grade_level) tags.push({ label: '学段', value: i.grade_level })
  if (i.duration) tags.push({ label: '时长', value: i.duration })
  return tags
})

// 生成结果
const courseware = ref({})
const activeTab = ref('ppt')

const sessionId = computed(() => route.params.sessionId)

const selectMode = (m) => {
  mode.value = m
  if (m === 'fast') {
    enableWebSearch.value = false
    enableAiImage.value = false
  } else {
    enableWebSearch.value = true
  }
}

const fetchIntent = async () => {
  try {
    const res = await chatApi.getIntent(sessionId.value)
    if (res.data) {
      intentData.value = res.data
      const parts = []
      if (res.data.subject) parts.push(res.data.subject)
      if (res.data.topic) parts.push(res.data.topic)
      intentSummary.value = parts.join(' · ') || ''
    }
  } catch {
    // 意图可能不存在
  }
}

const startGenerate = async () => {
  if (generating.value) return
  generating.value = true
  courseware.value = {}
  try {
    const res = await coursewareApi.generate({
      session_id: sessionId.value,
      generate_ppt: generatePpt.value,
      generate_word: generateWord.value,
      generate_game: generateGame.value,
      game_type: gameType.value,
      mode: mode.value,
      enable_web_search: enableWebSearch.value,
      enable_ai_image: enableAiImage.value,
    })
    const id = res.data?.id
    if (id) {
      ElMessage.success('课件生成完成！')
      // 拉取完整结果
      const detail = await coursewareApi.get(id)
      courseware.value = detail.data || {}
      // 智能选中第一个有内容的 tab
      if (courseware.value.ppt_path) activeTab.value = 'ppt'
      else if (courseware.value.word_path) activeTab.value = 'plan'
      else if (courseware.value.game_path) activeTab.value = 'game'
    } else {
      ElMessage.warning('生成接口未返回课件ID')
    }
  } catch (e) {
    ElMessage.error('课件生成失败，请检查后端服务')
    console.error(e)
  } finally {
    generating.value = false
  }
}

const download = (type) => {
  if (!courseware.value.id) return
  let url = ''
  if (type === 'ppt') url = coursewareApi.downloadPpt(courseware.value.id)
  else if (type === 'word') url = coursewareApi.downloadWord(courseware.value.id)
  else if (type === 'game') url = coursewareApi.downloadGame(courseware.value.id)
  if (url) window.open(url, '_blank')
}

const openGamePreview = () => {
  if (!courseware.value.id) return
  window.open(coursewareApi.downloadGame(courseware.value.id), '_blank')
}

const goBack = () => {
  router.push({ name: 'ChatSession', params: { sessionId: sessionId.value } })
}

const goToPreview = () => {
  if (courseware.value.id) {
    router.push({ name: 'Preview', params: { coursewareId: courseware.value.id } })
  }
}

onMounted(() => {
  fetchIntent()
})
</script>

<style scoped>
.generate-page {
  min-height: 100vh;
  padding: 24px 28px;
}

.generate-layout {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 20px;
}

/* ── 通用样式 ── */
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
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

.back-link {
  background: none;
  border: none;
  color: var(--text-secondary);
  font-size: 13px;
  cursor: pointer;
  font-family: var(--font-body);
  transition: var(--transition);
}

.back-link:hover {
  color: var(--cinnabar);
}

.ink-divider {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin: 18px 0;
}

/* ── 意图概览 ── */
.intent-overview {
  margin-bottom: 4px;
}

.intent-overview h4 {
  font-size: 14px;
  margin-bottom: 10px;
  letter-spacing: 1px;
  color: var(--ink-black);
}

.intent-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.intent-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: var(--radius-sm);
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
  font-size: 13px;
}

.tag-label {
  color: var(--text-muted);
  font-size: 11px;
}

.tag-value {
  color: var(--ink-black);
  font-weight: 600;
}

.empty-hint {
  color: var(--text-muted);
  font-size: 13px;
}

/* ── 配置区段 ── */
.config-section h4 {
  font-size: 14px;
  margin-bottom: 12px;
  letter-spacing: 1px;
  color: var(--ink-black);
}

/* ── 模式选择 ── */
.mode-selector {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mode-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  border-radius: var(--radius-md);
  border: 1.5px solid var(--border-color);
  background: var(--bg-overlay);
  cursor: pointer;
  transition: all 0.25s ease;
  position: relative;
}

.mode-card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-sm);
}

.mode-card.active {
  border-color: var(--cinnabar);
  background: var(--cinnabar-glow);
}

.mode-icon {
  font-size: 28px;
  flex-shrink: 0;
}

.mode-title {
  font-weight: 700;
  font-size: 14px;
  color: var(--ink-black);
  margin-bottom: 3px;
}

.mode-desc {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.mode-check {
  position: absolute;
  right: 16px;
  top: 50%;
  transform: translateY(-50%);
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--cinnabar);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
}

/* ── 深度选项 ── */
.deep-options {
  padding: 16px 18px;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, rgba(91, 140, 90, 0.06), rgba(201, 169, 110, 0.06));
  border: 1px solid rgba(91, 140, 90, 0.15);
  margin-top: 12px;
}

.deep-options h4 {
  font-size: 13px;
  margin-bottom: 14px;
  color: var(--jade);
  letter-spacing: 1px;
}

.toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0;
}

.toggle-row + .toggle-row {
  border-top: 1px solid var(--border-color);
}

.toggle-info {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.toggle-icon {
  font-size: 20px;
  flex-shrink: 0;
  margin-top: 2px;
}

.toggle-label {
  font-weight: 600;
  font-size: 13px;
  color: var(--ink-black);
  margin-bottom: 2px;
}

.toggle-desc {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.4;
}

/* ── 内容选择 ── */
.content-checks {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.check-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 12px;
  border-radius: var(--radius-md);
  border: 1.5px solid var(--border-color);
  background: var(--bg-overlay);
  cursor: pointer;
  transition: all 0.25s ease;
}

.check-card:hover {
  border-color: var(--border-strong);
}

.check-card.checked {
  border-color: var(--jade);
  background: rgba(91, 140, 90, 0.06);
}

.check-info {
  display: flex;
  align-items: center;
  gap: 6px;
}

.check-icon {
  font-size: 16px;
}

.check-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-black);
}

.game-type-select {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
}

.game-type-label {
  font-size: 13px;
  color: var(--text-secondary);
}

/* ── 生成按钮 ── */
.generate-action {
  text-align: center;
}

.generate-btn {
  width: 100%;
  padding: 14px 32px;
  border: none;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, var(--cinnabar), #a0343a);
  color: #fff;
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 15px;
  letter-spacing: 2px;
  cursor: pointer;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.generate-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(197, 61, 67, 0.35);
}

.generate-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.generate-btn.loading {
  background: linear-gradient(135deg, var(--jade), #3d6b3e);
}

.btn-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.loading-dots {
  display: flex;
  gap: 4px;
}

.loading-dots span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #fff;
  animation: dotPulse 1.4s infinite ease-in-out;
}

.loading-dots span:nth-child(2) { animation-delay: 0.2s; }
.loading-dots span:nth-child(3) { animation-delay: 0.4s; }

@keyframes dotPulse {
  0%, 80%, 100% { opacity: 0.3; transform: scale(0.8); }
  40% { opacity: 1; transform: scale(1.2); }
}

.generate-hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-muted);
}

/* ── 右栏 · 结果 ── */
.generate-result {
  min-height: calc(100vh - 80px);
}

/* 空状态 */
.result-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
}

.empty-art {
  margin-bottom: 16px;
}

.empty-seal {
  width: 60px;
  height: 60px;
  border: 2px solid var(--border-color);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 24px;
  color: var(--text-muted);
  transform: rotate(-3deg);
}

.empty-title {
  font-size: 16px;
  color: var(--ink-black);
  margin-bottom: 6px;
  letter-spacing: 2px;
}

.empty-desc {
  font-size: 13px;
  color: var(--text-muted);
}

/* 生成中 */
.result-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
}

.loading-animation {
  position: relative;
  width: 100px;
  height: 100px;
  margin-bottom: 20px;
}

.pulse-ring {
  position: absolute;
  inset: 0;
  border: 2px solid var(--cinnabar);
  border-radius: 50%;
  animation: pulseRing 2s ease-out infinite;
  opacity: 0;
}

.pulse-ring.delay-1 { animation-delay: 0.6s; }
.pulse-ring.delay-2 { animation-delay: 1.2s; }

@keyframes pulseRing {
  0% { transform: scale(0.5); opacity: 0.8; }
  100% { transform: scale(1.3); opacity: 0; }
}

.loading-seal {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 700;
  color: var(--cinnabar);
}

.loading-text {
  font-size: 15px;
  color: var(--ink-black);
  letter-spacing: 3px;
}

/* 结果元信息 */
.result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 12px;
  border-radius: 20px;
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
  font-size: 12px;
  color: var(--ink-black);
  font-weight: 500;
}

.chip-icon {
  font-size: 14px;
}

/* Tab */
.result-tabs {
  margin-bottom: 16px;
}

.slide-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 320px;
  overflow-y: auto;
}

.slide-card {
  display: flex;
  gap: 12px;
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background: var(--bg-overlay);
  transition: var(--transition);
}

.slide-card:hover {
  border-color: var(--border-strong);
}

.slide-num {
  width: 28px;
  height: 28px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  color: var(--cinnabar);
  flex-shrink: 0;
}

.slide-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--ink-black);
  margin-bottom: 2px;
}

.slide-notes {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.tab-empty {
  padding: 20px;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
}

.plan-text-wrap {
  padding: 14px;
  border-radius: var(--radius-sm);
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
}

.plan-text {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.8;
  white-space: pre-wrap;
}

.game-preview-btn {
  margin-top: 12px;
  background: var(--indigo);
  border: none;
  color: #fff;
  padding: 8px 20px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
}

.game-preview-btn:hover {
  background: var(--indigo-light);
}

/* 下载区 */
.download-section {
  margin-top: 8px;
}

.download-section h4 {
  font-size: 14px;
  margin-bottom: 10px;
  letter-spacing: 1px;
  color: var(--ink-black);
}

.download-btns {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.download-btn {
  width: 100%;
  background: var(--bg-card);
  border: 1.5px solid var(--border-strong);
  color: var(--ink-black);
  padding: 10px 16px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  text-align: left;
  letter-spacing: 1px;
}

.download-btn:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: var(--cinnabar-glow);
}

/* 底部操作 */
.result-actions {
  display: flex;
  gap: 10px;
}

.action-btn {
  flex: 1;
  padding: 10px 16px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  text-align: center;
}

.action-btn.outline {
  background: transparent;
  border: 1.5px solid var(--indigo);
  color: var(--indigo);
}

.action-btn.outline:hover {
  background: var(--indigo-glow);
}

/* ── 动画 ── */
.slide-fade-enter-active {
  transition: all 0.3s ease;
}

.slide-fade-leave-active {
  transition: all 0.2s ease;
}

.slide-fade-enter-from {
  opacity: 0;
  transform: translateY(-10px);
}

.slide-fade-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

/* ── 响应式 ── */
@media (max-width: 1100px) {
  .generate-layout {
    grid-template-columns: 1fr;
  }

  .content-checks {
    grid-template-columns: 1fr;
  }
}
</style>
