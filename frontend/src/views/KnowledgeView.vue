<template>
  <div class="knowledge-page">
    <section class="knowledge-layout">
      <div class="knowledge-main glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">藏</span>
            <span>藏书阁管理</span>
          </div>
        </div>

        <!-- 上传区 · 投卷 -->
        <div class="upload-block">
          <h4 class="serif">投卷入阁</h4>
          <p class="desc">
            支持 PDF / Word / PPT 等典籍格式，将作为教学 RAG 的知识源泉。
          </p>
          <el-upload
            drag
            :show-file-list="false"
            :auto-upload="false"
            :on-change="handleUploadChange"
            class="upload-area"
          >
            <div class="upload-inner">
              <div class="upload-stamp">卷</div>
              <div class="upload-text">
                拖拽文档至此，或 <em>点击选择</em>
              </div>
            </div>
            <template #tip>
              <div class="upload-tip">
                单次可上传一册文档，推荐按章节拆分入阁。
              </div>
            </template>
          </el-upload>
          
          <div class="upload-form" style="margin-top: 12px;" v-if="uploadFile">
            <div style="font-size: 13px; font-weight: bold; margin-bottom: 6px; color: var(--ink-black);">已选典籍：{{ uploadFile.name }}</div>
            <el-input 
              v-model="uploadDescription" 
              placeholder="请输入典籍描述 (选填，有助于更精准的检索)" 
              clearable
            />
          </div>

          <button
            class="upload-btn"
            :class="{ disabled: !uploadFile || uploading }"
            :disabled="!uploadFile || uploading"
            @click="handleUploadSubmit"
          >
            {{ uploading ? '入阁中…' : '开始入阁' }}
          </button>
        </div>

        <div class="ink-divider-h"></div>

        <!-- 检索区 -->
        <div class="search-block">
          <h4 class="serif">查阅典籍</h4>
          <p class="desc">输入查询问题，查看 RAG 能够检索到的知识片段。</p>
          <div class="search-row">
            <el-input
              v-model="query"
              placeholder="例如：二次函数图像的开口方向与a有什么关系？"
              clearable
              @keyup.enter.native="handleSearch"
            >
            </el-input>
            <button
              class="search-btn"
              :disabled="searching"
              @click="handleSearch"
            >
              {{ searching ? '检索中…' : '检索' }}
            </button>
          </div>

          <EmptyStateArt
            v-if="results.length === 0 && !searching"
            size="md"
            :description="'\u6682\u65f6\u8fd8\u6ca1\u6709\u68c0\u7d22\u7ed3\u679c\uff0c\u6362\u4e2a\u95ee\u9898\u8bd5\u8bd5\u3002'"
          />
          <el-skeleton v-else-if="searching" animated :rows="4" />
          <div v-else class="result-list">
            <div
              v-for="(item, index) in results"
              :key="index"
              class="result-card"
            >
              <div class="result-header">
                <div class="result-index serif">{{ toChineseNum(index + 1) }}</div>
                <span class="result-title">{{ item.metadata?.filename || '知识片段' }}</span>
                <span v-if="item.distance != null" class="result-score">
                  相关度 {{ ((1 - item.distance) * 100).toFixed(0) }}%
                </span>
              </div>
              <p class="result-content">
                {{ item.content }}
              </p>
              <div class="result-source" v-if="item.metadata?.description">
                描述：{{ item.metadata.description }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧概览 -->
      <aside class="knowledge-side glass-card">
        <div class="section-header">
          <div class="title-wrap serif">
            <span class="header-seal">览</span>
            <span>阁中概览</span>
          </div>
        </div>

        <el-skeleton v-if="loadingStats" animated :rows="3" />
        <div v-else class="stats-grid">
          <div class="stat-card">
            <div class="stat-icon-seal">籍</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ stats.total_documents ?? '—' }}</div>
              <div class="stat-label">典籍数量</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon-seal">向</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ stats.total_chunks ?? '—' }}</div>
              <div class="stat-label">向量条目</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon-seal">时</div>
            <div class="stat-info">
              <div class="stat-value small">{{ stats.last_updated || '——' }}</div>
              <div class="stat-label">最后更新</div>
            </div>
          </div>
        </div>

        <div class="tip-card">
          <h4 class="serif">治学之道</h4>
          <ul>
            <li>优先入阁官方教材、教辅等高品质典籍。</li>
            <li>按章节拆分文档，有利于更精准的检索。</li>
            <li>如更新了教材版本，记得从阁中撤去旧版。</li>
          </ul>
        </div>
      </aside>
    </section>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { knowledgeApi } from '../api'
import EmptyStateArt from '../components/EmptyStateArt.vue'

const uploadFile = ref(null)
const uploadDescription = ref('')
const uploading = ref(false)

const query = ref('')
const searching = ref(false)
const results = ref([])

const stats = ref({})
const loadingStats = ref(false)

const toChineseNum = (n) => {
  const nums = ['零', '壹', '贰', '叁', '肆', '伍', '陆', '柒', '捌', '玖', '拾']
  return nums[n] || n
}

const handleUploadChange = (file) => {
  uploadFile.value = file.raw
}

const handleUploadSubmit = async () => {
  if (!uploadFile.value) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', uploadFile.value)
    if (uploadDescription.value.trim()) {
      fd.append('description', uploadDescription.value.trim())
    }
    await knowledgeApi.upload(fd)
    ElMessage.success('入阁成功，系统将自动更新向量索引')
    uploadFile.value = null
    uploadDescription.value = ''
    fetchStats()
  } catch (e) {
    ElMessage.error('入阁失败，请检查后端服务')
  } finally {
    uploading.value = false
  }
}

const handleSearch = async () => {
  if (!query.value.trim()) return
  searching.value = true
  results.value = []
  try {
    const res = await knowledgeApi.search(query.value, 5)
    results.value = res.data?.results || res.data || []
  } catch (e) {
    ElMessage.error('检索失败，请稍后重试')
  } finally {
    searching.value = false
  }
}

const fetchStats = async () => {
  loadingStats.value = true
  try {
    const res = await knowledgeApi.getStats()
    stats.value = res.data || {}
  } catch {
    // ignore
  } finally {
    loadingStats.value = false
  }
}

onMounted(() => {
  fetchStats()
})
</script>

<style scoped>
.knowledge-page {
  min-height: 100vh;
  padding: 24px 28px;
}

.knowledge-layout {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 20px;
}

.knowledge-main {
  min-height: calc(100vh - 80px);
}

.knowledge-side {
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

/* ── Upload · 投卷 ── */
.upload-block h4,
.search-block h4 {
  font-size: 16px;
  margin-bottom: 6px;
  letter-spacing: 2px;
  color: var(--ink-black);
}

.upload-block .desc,
.search-block .desc {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 12px;
}

.upload-area {
  margin-top: 4px;
}

.upload-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 16px 0;
}

.upload-stamp {
  width: 48px;
  height: 48px;
  border: 2.5px solid var(--cinnabar);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 22px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
}

.upload-text {
  color: var(--text-secondary);
  font-size: 14px;
}

.upload-text em {
  color: var(--cinnabar);
  font-style: normal;
  font-weight: 700;
}

.upload-tip {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 8px;
  text-align: center;
}

.upload-btn {
  margin-top: 12px;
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

.upload-btn:hover:not(.disabled) {
  background: var(--cinnabar-light);
}

.upload-btn.disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* ── Divider ── */
.ink-divider-h {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin: 24px 0;
}

/* ── Search ── */
.search-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.search-btn {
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
  white-space: nowrap;
}

.search-btn:hover {
  background: var(--indigo-light);
}

/* ── Results ── */
.result-list {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-card {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-overlay);
  transition: var(--transition);
}

.result-card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-sm);
}

.result-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.result-index {
  width: 26px;
  height: 26px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--cinnabar);
  flex-shrink: 0;
  transform: rotate(-2deg);
}

.result-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-black);
}

.result-score {
  margin-left: auto;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(91, 140, 90, 0.1);
  color: var(--jade);
}

.result-content {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
}

.result-source {
  margin-top: 6px;
  font-size: 11px;
  color: var(--text-muted);
}

/* ── Stats ── */
.stats-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: var(--bg-overlay);
  border: 1px solid var(--border-color);
}

.stat-icon-seal {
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

.stat-value {
  font-size: 22px;
  font-weight: 700;
  color: var(--ink-black);
  line-height: 1.2;
}

.stat-value.small {
  font-size: 13px;
}

.stat-label {
  font-size: 11px;
  color: var(--text-muted);
}

/* ── Tips ── */
.tip-card {
  margin-top: 18px;
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--bg-overlay);
  border: 1px dashed var(--border-strong);
}

.tip-card h4 {
  font-size: 14px;
  margin-bottom: 10px;
  letter-spacing: 2px;
  color: var(--ink-black);
}

.tip-card ul {
  padding-left: 18px;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.8;
}

.tip-card li + li {
  margin-top: 2px;
}

@media (max-width: 1100px) {
  .knowledge-layout {
    grid-template-columns: 1fr;
  }
}
</style>
