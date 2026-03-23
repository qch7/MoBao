<template>
  <div class="preview-page">
    <section class="preview-layout">
      <div class="preview-main glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">览</span>
            <span>课件鉴览</span>
          </div>
          <span v-if="courseware.status" class="status-badge" :class="courseware.status">
            {{ statusText }}
          </span>
        </div>

        <el-skeleton v-if="loading" animated :rows="6" />
        <EmptyStateArt
          v-else-if="!coursewareLoaded"
          size="md"
          :title="'\u8fd8\u6ca1\u6709\u53ef\u9884\u89c8\u7684\u8bfe\u4ef6'"
          :description="'\u8bf7\u5148\u56de\u5230\u5bf9\u8bdd\u9875\u751f\u6210\u8bfe\u4ef6\u3002'"
        />
        <template v-else>
          <!-- 课件元信息 -->
          <div class="meta-grid">
            <div class="meta-item" v-for="meta in metaItems" :key="meta.label">
              <div class="meta-seal">{{ meta.icon }}</div>
              <div class="meta-info">
                <span class="meta-label">{{ meta.label }}</span>
                <span class="meta-value serif">{{ meta.value || '——' }}</span>
              </div>
            </div>
          </div>

          <!-- Tab · 折扇 -->
          <el-tabs v-model="activeTab" class="preview-tabs">
            <el-tab-pane label="PPT结构" name="ppt">
              <div class="tab-pane">
                <h4 class="serif">幻灯片目录</h4>
                <div class="slide-list">
                  <div
                    v-for="(slide, index) in courseware.slides || []"
                    :key="index"
                    class="slide-card"
                  >
                    <div class="slide-num serif">{{ toChineseNum(index + 1) }}</div>
                    <div class="slide-info">
                      <div class="slide-title">{{ slide.title }}</div>
                      <p class="slide-notes">{{ slide.notes }}</p>
                    </div>
                  </div>
                </div>
                <EmptyStateArt
                  v-if="!courseware.slides || courseware.slides.length === 0"
                  size="sm"
                  :show-image="false"
                  :description="'\u5f53\u524d\u8fd8\u6ca1\u6709 PPT \u7ed3\u6784\u4fe1\u606f\u3002'"
                />
              </div>
            </el-tab-pane>

            <el-tab-pane label="教案概要" name="plan">
              <div class="tab-pane">
                <h4 class="serif">教案摘要</h4>
                <div class="plan-text-wrap">
                  <p class="plan-text">
                    {{ courseware.lesson_plan_summary || '暂无教案摘要信息。' }}
                  </p>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="互动小游戏" name="game">
              <div class="tab-pane">
                <h4 class="serif">小游戏说明</h4>
                <p class="plan-text">
                  {{
                    courseware.game_desc ||
                    '系统将根据知识点生成对应的HTML5互动小游戏。'
                  }}
                </p>
                <button
                  class="game-btn"
                  :disabled="!courseware.id"
                  @click="openGamePreview"
                >
                  预览小游戏
                </button>
              </div>
            </el-tab-pane>
          </el-tabs>
        </template>
      </div>

      <!-- 右侧：导出 -->
      <aside class="preview-side glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">导</span>
            <span>导出与迭代</span>
          </div>
        </div>

        <div class="export-block">
          <h4 class="serif">导出课件</h4>
          <p class="desc">下载可直接在课堂上使用的课件文件。</p>
          <div class="btn-group">
            <button
              class="export-btn"
              :disabled="!courseware.id"
              @click="download('ppt')"
            >
              下载 PPT
            </button>
            <button
              class="export-btn"
              :disabled="!courseware.id"
              @click="download('word')"
            >
              下载教案
            </button>
            <button
              class="export-btn"
              :disabled="!courseware.id"
              @click="download('game')"
            >
              下载小游戏
            </button>
          </div>
        </div>

        <div class="ink-divider-h"></div>

        <div class="export-block">
          <h4 class="serif">回炉再造</h4>
          <p class="desc">
            如需修改教学节奏、难度或呈现方式，可返回对话继续打磨。
          </p>
          <button class="back-btn" @click="goBackToChat">
            返回对话继续优化
          </button>
        </div>
      </aside>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { coursewareApi } from '../api'
import EmptyStateArt from '../components/EmptyStateArt.vue'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const coursewareLoaded = ref(false)
const courseware = ref({})
const activeTab = ref('ppt')

const toChineseNum = (n) => {
  const nums = ['零', '壹', '贰', '叁', '肆', '伍', '陆', '柒', '捌', '玖', '拾']
  return nums[n] || n
}

const statusText = computed(() => {
  if (!courseware.value.status) return '已生成'
  const map = {
    pending: '生成中',
    done: '已生成',
    failed: '生成失败',
  }
  return map[courseware.value.status] || courseware.value.status
})

const metaItems = computed(() => [
  { icon: '标', label: '课件ID', value: courseware.value.id },
  { icon: '题', label: '教学主题', value: courseware.value.topic },
  { icon: '学', label: '学段/年级', value: courseware.value.grade },
  { icon: '科', label: '学科', value: courseware.value.subject },
])

const fetchCourseware = async () => {
  const id = route.params.coursewareId
  if (!id) return
  loading.value = true
  try {
    const res = await coursewareApi.get(id)
    courseware.value = res.data || {}
    coursewareLoaded.value = true
  } catch (e) {
    ElMessage.error('获取课件信息失败')
  } finally {
    loading.value = false
  }
}

const download = (type) => {
  if (!courseware.value.id) return
  let url = ''
  if (type === 'ppt') url = coursewareApi.downloadPpt(courseware.value.id)
  else if (type === 'word') url = coursewareApi.downloadWord(courseware.value.id)
  else if (type === 'game') url = coursewareApi.downloadGame(courseware.value.id)
  if (url) {
    window.open(url, '_blank')
  }
}

const openGamePreview = () => {
  if (!courseware.value.id) return
  const url = coursewareApi.downloadGame(courseware.value.id)
  window.open(url, '_blank')
}

const goBackToChat = () => {
  router.push({ name: 'Chat' })
}

onMounted(() => {
  fetchCourseware()
})
</script>

<style scoped>
.preview-page {
  min-height: 100vh;
  padding: 24px 28px;
}

.preview-layout {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 20px;
}

.preview-main {
  min-height: calc(100vh - 80px);
}

.preview-side {
  min-height: calc(100vh - 80px);
}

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

.status-badge {
  padding: 3px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 1px;
}

.status-badge.done {
  background: rgba(91, 140, 90, 0.12);
  color: var(--jade);
  border: 1px solid rgba(91, 140, 90, 0.2);
}

.status-badge.pending {
  background: rgba(201, 169, 110, 0.15);
  color: var(--amber);
  border: 1px solid rgba(201, 169, 110, 0.25);
}

.status-badge.failed {
  background: var(--cinnabar-glow);
  color: var(--cinnabar);
  border: 1px solid rgba(197, 61, 67, 0.2);
}

/* ── 元信息 ── */
.meta-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  margin-bottom: 20px;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
  transition: var(--transition);
}

.meta-item:hover {
  border-color: var(--border-strong);
}

.meta-seal {
  width: 28px;
  height: 28px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 13px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.meta-label {
  display: block;
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 2px;
}

.meta-value {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-black);
}

/* ── Tab 面板 ── */
.preview-tabs {
  margin-top: 8px;
}

.tab-pane {
  padding-top: 8px;
}

.tab-pane h4 {
  font-size: 16px;
  margin-bottom: 12px;
  letter-spacing: 2px;
  color: var(--ink-black);
}

/* ── Slides ── */
.slide-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.slide-card {
  display: flex;
  gap: 14px;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-overlay);
  transition: var(--transition);
}

.slide-card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-sm);
}

.slide-num {
  width: 32px;
  height: 32px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  color: var(--cinnabar);
  flex-shrink: 0;
  transform: rotate(-2deg);
}

.slide-title {
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--ink-black);
}

.slide-notes {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}

/* ── Plan text ── */
.plan-text-wrap {
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
}

.plan-text {
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.8;
  white-space: pre-wrap;
}

.game-btn {
  margin-top: 14px;
  background: var(--indigo);
  border: none;
  color: #fff;
  padding: 8px 24px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 1px;
}

.game-btn:hover {
  background: var(--indigo-light);
}

.game-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* ── Export ── */
.export-block h4 {
  font-size: 15px;
  margin-bottom: 6px;
  letter-spacing: 2px;
  color: var(--ink-black);
}

.export-block .desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 12px;
  line-height: 1.6;
}

.btn-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.export-btn {
  width: 100%;
  background: var(--bg-card);
  border: 1.5px solid var(--border-strong);
  color: var(--ink-black);
  padding: 10px 16px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  text-align: left;
  letter-spacing: 1px;
}

.export-btn:hover:not(:disabled) {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: var(--cinnabar-glow);
}

.export-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.ink-divider-h {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin: 18px 0;
}

.back-btn {
  background: transparent;
  border: 1.5px solid var(--indigo);
  color: var(--indigo);
  padding: 9px 20px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 1px;
}

.back-btn:hover {
  background: var(--indigo-glow);
}

@media (max-width: 1100px) {
  .preview-layout {
    grid-template-columns: 1fr;
  }
}
</style>
