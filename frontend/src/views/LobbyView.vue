<template>
  <div class="lobby-page">
    <div class="page-container">
      <!-- 欢迎 + 统计面板 -->
      <section class="stats-section anim-1">
        <div class="stats-welcome">
          <div class="welcome-seal">台</div>
          <div class="welcome-text">
            <h1 class="serif stats-title">我的工作台</h1>
            <p class="stats-subtitle">笔墨丹青 · 教学相长</p>
          </div>
        </div>
        <div class="stat-cards">
          <div class="stat-card">
            <div class="stat-seal">话</div>
            <div class="stat-body">
              <div class="stat-number serif">{{ stats.total_sessions }}</div>
              <div class="stat-label">对话会话</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-seal">传</div>
            <div class="stat-body">
              <div class="stat-number serif">{{ stats.total_uploaded }}</div>
              <div class="stat-label">上传文件</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-seal">卷</div>
            <div class="stat-body">
              <div class="stat-number serif">{{ stats.total_produced }}</div>
              <div class="stat-label">产出文件</div>
            </div>
          </div>
          <!-- 文件类型分布图 -->
          <div class="stat-card stat-card-chart" v-if="typeDistribution.length > 0">
            <div class="donut-chart">
              <svg viewBox="0 0 36 36" class="donut-svg">
                <circle
                  v-for="(seg, i) in donutSegments"
                  :key="i"
                  cx="18" cy="18" r="15.9155"
                  fill="none"
                  :stroke="seg.color"
                  stroke-width="3"
                  :stroke-dasharray="seg.dash"
                  :stroke-dashoffset="seg.offset"
                  class="donut-segment"
                />
              </svg>
            </div>
            <div class="donut-legend">
              <div v-for="(item, i) in typeDistribution" :key="i" class="legend-item">
                <span class="legend-dot" :style="{ background: donutColors[i % donutColors.length] }"></span>
                <span class="legend-label">{{ item.type }}</span>
                <span class="legend-count">{{ item.count }}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- 全局搜索栏 -->
      <section class="global-search-section anim-1-5">
        <div class="search-bar">
          <input
            v-model="globalSearchQuery"
            type="text"
            class="search-input"
            placeholder="跨会话搜索文件…"
            @input="onGlobalSearch"
          />
          <button v-if="globalSearchQuery" type="button" class="search-clear" @click="clearGlobalSearch">×</button>
        </div>
      </section>

      <!-- 搜索结果 -->
      <section v-if="globalSearchQuery && globalSearchResults.length > 0" class="search-results-section anim-2">
        <div class="section-header">
          <div class="section-seal">索</div>
          <h2 class="serif">搜索结果 <span class="result-count">{{ globalSearchResults.length }} 项</span></h2>
        </div>
        <div class="file-area list">
          <div
            v-for="file in globalSearchResults"
            :key="file.id + file.category"
            class="file-card list"
            :class="[file.category]"
          >
            <div class="file-icon-wrap">
              <FileIcon :filename="file.filename" />
            </div>
            <div class="file-body">
              <div class="file-name" :title="file.filename">{{ file.filename }}</div>
              <div class="file-meta">
                <span class="file-type-badge" :class="file.category">
                  {{ file.category === 'uploaded' ? '上传' : file.kind || '产出' }}
                </span>
                <span class="file-session-tag">← {{ file.session_title }}</span>
                <span class="file-time">{{ formatTime(file.created_at) }}</span>
              </div>
            </div>
            <div class="file-actions">
              <button type="button" class="action-btn" @click="viewUploadedFile(file)" v-if="file.category === 'uploaded'">查看</button>
              <button type="button" class="action-btn" @click="downloadProducedFile(file)" v-if="file.category === 'produced'">下载</button>
            </div>
          </div>
        </div>
      </section>
      <section v-else-if="globalSearchQuery" class="search-results-section anim-2">
        <div class="empty-file-state">未找到匹配的文件。</div>
      </section>

      <!-- 活动时间线 -->
      <section v-if="!globalSearchQuery && activityList.length > 0" class="timeline-section anim-1-5">
        <div class="section-header timeline-header">
          <div class="section-seal">动</div>
          <h2 class="serif">近期动态</h2>
          <button type="button" class="toggle-timeline" @click="timelineExpanded = !timelineExpanded">
            {{ timelineExpanded ? '收起' : '展开' }}
          </button>
        </div>
        <div v-if="timelineExpanded" class="timeline-list">
          <div v-for="(evt, i) in activityList" :key="i" class="timeline-item">
            <span class="timeline-dot" :class="evt.type"></span>
            <div class="timeline-body">
              <span class="timeline-event-type">
                {{ evt.type === 'session' ? '新建对话' : evt.type === 'uploaded' ? '上传文件' : '生成文件' }}
              </span>
              <span class="timeline-event-title">{{ evt.title }}</span>
              <span class="timeline-event-session" v-if="evt.type !== 'session'">← {{ evt.session_title }}</span>
            </div>
            <span class="timeline-time">{{ formatRelativeTime(evt.created_at) }}</span>
          </div>
        </div>
      </section>

      <!-- 会话选择器 -->
      <section class="session-selector-section anim-2">
        <div class="section-header">
          <div class="section-seal">选</div>
          <h2 class="serif">选择会话</h2>
        </div>
        <div class="selector-row">
          <el-select
            v-model="selectedSessionId"
            filterable
            placeholder="搜索或选择会话…"
            class="session-select"
            @change="onSessionChange"
            no-data-text="暂无会话"
          >
            <el-option
              v-for="s in sessionList"
              :key="s.id"
              :label="s.title || '未命名卷宗'"
              :value="s.id"
            >
              <div class="session-option">
                <span class="session-opt-title">{{ s.title || '未命名卷宗' }}</span>
                <span class="session-opt-meta">
                  <span class="progress-tag" :class="sessionStage(s)">{{ sessionStageLabel(s) }}</span>
                  <span v-if="s.is_pinned" class="pin-dot">置顶</span>
                  {{ s.uploaded_count + s.produced_count }} 个文件
                </span>
              </div>
            </el-option>
          </el-select>
          <div v-if="selectedSession" class="session-summary">
            <span class="progress-tag lg" :class="sessionStage(selectedSession)">{{ sessionStageLabel(selectedSession) }}</span>
            <span class="session-summary-time">更新于 {{ formatTime(selectedSession.updated_at) }}</span>
            <span class="session-summary-badge uploaded">{{ sessionFiles.uploaded_files.length }} 上传</span>
            <span class="session-summary-badge produced">{{ sessionFiles.produced_files.length }} 产出</span>
          </div>
        </div>
      </section>

      <!-- 文件浏览器 -->
      <section class="file-browser-section anim-3" v-if="selectedSessionId">
        <div class="browser-toolbar">
          <!-- 标签页 -->
          <div class="browser-tabs">
            <button
              v-for="tab in fileTabs"
              :key="tab.key"
              type="button"
              class="tab-btn"
              :class="{ active: activeFileTab === tab.key }"
              @click="activeFileTab = tab.key"
            >
              {{ tab.label }}
              <span class="tab-count">{{ tab.count }}</span>
            </button>
          </div>

          <!-- 工具栏 -->
          <div class="browser-controls">
            <button
              v-if="selectedFiles.length > 0"
              type="button"
              class="batch-download-btn"
              @click="batchDownload"
            >已选 {{ selectedFiles.length }} 项 · 批量下载</button>

            <el-select v-model="filterType" placeholder="类型" size="small" class="filter-select" clearable>
              <el-option label="全部类型" value="" />
              <el-option v-for="t in availableTypes" :key="t" :label="t" :value="t" />
            </el-select>

            <el-select v-model="sortBy" size="small" class="sort-select">
              <el-option label="时间 ↓" value="time-desc" />
              <el-option label="时间 ↑" value="time-asc" />
              <el-option label="名称 A→Z" value="name-asc" />
              <el-option label="名称 Z→A" value="name-desc" />
              <el-option label="大小 ↓" value="size-desc" />
              <el-option label="大小 ↑" value="size-asc" />
            </el-select>

            <div class="view-toggle">
              <button
                type="button"
                class="toggle-btn"
                :class="{ active: viewMode === 'grid' }"
                title="网格视图"
                @click="viewMode = 'grid'"
              >⊞</button>
              <button
                type="button"
                class="toggle-btn"
                :class="{ active: viewMode === 'list' }"
                title="列表视图"
                @click="viewMode = 'list'"
              >≡</button>
            </div>
          </div>
        </div>

        <!-- 文件列表 -->
        <div v-if="filteredFiles.length > 0" class="file-area" :class="[viewMode]">
          <div
            v-for="file in filteredFiles"
            :key="file.id"
            class="file-card"
            :class="[file.category, viewMode, { selected: isFileSelected(file) }]"
          >
            <label class="file-checkbox-wrap">
              <input type="checkbox" :checked="isFileSelected(file)" @change="toggleFileSelection(file)" />
            </label>
            <div class="file-icon-wrap">
              <FileIcon :filename="file.filename" />
            </div>
            <div class="file-body">
              <div class="file-name" :title="file.filename">{{ file.filename }}</div>
              <div class="file-meta">
                <span class="file-type-badge" :class="file.category">
                  {{ file.category === 'uploaded' ? '上传' : file.kind || '产出' }}
                </span>
                <span class="file-type-label">{{ getFileTypeLabel(file.filename) }}</span>
                <span v-if="file.file_size" class="file-size">{{ formatFileSize(file.file_size) }}</span>
                <span class="file-time">{{ formatTime(file.created_at) }}</span>
              </div>
            </div>
            <div class="file-actions">
              <button
                v-if="file.category === 'uploaded'"
                type="button"
                class="action-btn"
                title="查看原文件"
                @click="viewUploadedFile(file)"
              >查看</button>
              <button
                v-if="file.category === 'uploaded'"
                type="button"
                class="action-btn action-btn-secondary"
                title="查看解析摘要"
                @click="showContentSummary(file)"
              >摘要</button>
              <button
                v-if="file.category === 'produced'"
                type="button"
                class="action-btn action-btn-secondary"
                title="在课件工坊中查看"
                @click="viewInWorkshop()"
              >查看</button>
              <button
                v-if="file.category === 'produced' && file.has_versions"
                type="button"
                class="action-btn action-btn-secondary"
                title="版本历史"
                @click="openVersionDrawer(file)"
              >版本</button>
              <button
                v-if="file.category === 'produced'"
                type="button"
                class="action-btn"
                title="下载"
                @click="downloadProducedFile(file)"
              >下载</button>
            </div>
          </div>
        </div>

        <!-- 空状态 -->
        <div v-else class="empty-file-state">
          <EmptyStateArt size="sm" :show-image="false" description="该会话暂无文件。">
            <router-link :to="{ name: 'ChatSession', params: { sessionId: selectedSessionId } }" class="btn btn-sm btn-primary">
              继续对话
            </router-link>
          </EmptyStateArt>
        </div>
      </section>

      <!-- 未选择会话的引导 -->
      <section v-else class="empty-guide-section anim-3">
        <EmptyStateArt size="md" :show-image="false" description="请从列表中选择一个会话，查看其文件。">
          <router-link to="/chat" class="btn btn-sm btn-primary">开始新对话</router-link>
        </EmptyStateArt>
      </section>

      <!-- 版本树抽屉 -->
      <el-drawer
        v-model="versionDrawerVisible"
        title="版本历史"
        direction="rtl"
        size="360px"
        :append-to-body="true"
      >
        <FileVersionTree
          :nodes="drawerTreeNodes"
          :current-file-id="drawerSelectedFileId"
          @select="onDrawerFileSelect"
        />
        <FileAssetPanel
          v-if="drawerAssets.length > 0"
          :assets="drawerAssets"
          @download="downloadProducedFileById"
          style="margin-top: 16px"
        />
      </el-drawer>

      <!-- 快速功能 -->
      <section class="quick-nav-section anim-4">
        <div class="section-header">
          <div class="section-seal">路</div>
          <h2 class="serif">快速功能</h2>
        </div>
        <div class="quick-nav-grid">
          <router-link class="quick-nav-item" to="/chat">
            <div class="nav-icon-wrap"><span class="seal-mini">话</span></div>
            <div class="nav-info">
              <span class="nav-title serif">开始对话</span>
              <span class="nav-desc">多轮引导，明确教学需求</span>
            </div>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item" to="/knowledge">
            <div class="nav-icon-wrap"><span class="seal-mini">阁</span></div>
            <div class="nav-info">
              <span class="nav-title serif">管理知识库</span>
              <span class="nav-desc">上传资料，RAG 智能检索</span>
            </div>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item" to="/profile">
            <div class="nav-icon-wrap"><span class="seal-mini">师</span></div>
            <div class="nav-info">
              <span class="nav-title serif">个人设置</span>
              <span class="nav-desc">身份管理，数据概览</span>
            </div>
            <span class="nav-arrow">→</span>
          </router-link>
        </div>
      </section>
    </div>

    <!-- 摘要弹窗 -->
    <el-dialog
      v-model="summaryDialogVisible"
      :title="summaryDialogTitle"
      width="640px"
      class="summary-dialog"
      destroy-on-close
    >
      <div v-if="summaryLoading" class="summary-loading">正在加载摘要…</div>
      <div v-else class="summary-content">
        <pre class="summary-text">{{ summaryContent || '暂无解析内容。' }}</pre>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api, { workspaceApi, coursewareApi } from '../api'
import { formatFileSize, getFileTypeLabel } from '../utils/fileDisplay'
import FileIcon from '../components/FileIcon.vue'
import EmptyStateArt from '../components/EmptyStateArt.vue'
import FileVersionTree from '../components/generate/FileVersionTree.vue'
import FileAssetPanel from '../components/generate/FileAssetPanel.vue'
// ── 路由 ──
const router = useRouter()

// ── 状态 ──
const stats = ref({ total_sessions: 0, total_uploaded: 0, total_produced: 0 })
const sessionList = ref([])
const selectedSessionId = ref('')
const sessionFiles = ref({ uploaded_files: [], produced_files: [] })
const loadingFiles = ref(false)

// 文件浏览器
const activeFileTab = ref('all')
const filterType = ref('')
const sortBy = ref('time-desc')
const viewMode = ref('grid')

// 摘要弹窗
const summaryDialogVisible = ref(false)
const summaryDialogTitle = ref('')
const summaryContent = ref('')
const summaryLoading = ref(false)

// Phase 2: 全局搜索
const globalSearchQuery = ref('')
const globalSearchResults = ref([])
let searchTimer = null

// Phase 2: 活动时间线
const activityList = ref([])
const timelineExpanded = ref(false)

// Phase 2: 文件类型分布
const typeDistribution = computed(() => stats.value.type_distribution || [])
const donutColors = ['#d9480f', '#3d5a80', '#5b8c5a', '#e8a838', '#7b68ee', '#e06c75', '#56b6c2']
const donutSegments = computed(() => {
  const total = typeDistribution.value.reduce((s, d) => s + d.count, 0)
  if (!total) return []
  let offset = 25 // start from top
  return typeDistribution.value.map((item, i) => {
    const pct = (item.count / total) * 100
    const seg = { color: donutColors[i % donutColors.length], dash: `${pct} ${100 - pct}`, offset: String(offset) }
    offset = offset - pct
    return seg
  })
})

// Phase 2: 批量选择
const selectedFiles = ref([])

// 版本树抽屉
const versionDrawerVisible = ref(false)
const drawerTreeNodes = ref([])
const drawerSelectedFileId = ref('')
const drawerAssets = ref([])

// ── Computed ──
const selectedSession = computed(() =>
  sessionList.value.find(s => s.id === selectedSessionId.value) || null
)

const allFiles = computed(() => {
  const uploaded = (sessionFiles.value.uploaded_files || []).map(f => ({
    ...f, category: 'uploaded',
  }))
  const produced = (sessionFiles.value.produced_files || []).map(f => ({
    ...f, category: 'produced',
  }))
  return [...uploaded, ...produced]
})

const tabFilteredFiles = computed(() => {
  if (activeFileTab.value === 'uploaded') return allFiles.value.filter(f => f.category === 'uploaded')
  if (activeFileTab.value === 'produced') return allFiles.value.filter(f => f.category === 'produced')
  return allFiles.value
})

const availableTypes = computed(() => {
  const types = new Set()
  tabFilteredFiles.value.forEach(f => {
    types.add(getFileTypeLabel(f.filename))
  })
  return [...types].sort()
})

const filteredFiles = computed(() => {
  let files = [...tabFilteredFiles.value]

  // 类型筛选
  if (filterType.value) {
    files = files.filter(f => getFileTypeLabel(f.filename) === filterType.value)
  }

  // 排序
  const [field, dir] = sortBy.value.split('-')
  files.sort((a, b) => {
    let va, vb
    if (field === 'time') {
      va = new Date(a.created_at).getTime()
      vb = new Date(b.created_at).getTime()
    } else if (field === 'name') {
      va = (a.filename || '').toLowerCase()
      vb = (b.filename || '').toLowerCase()
      return dir === 'asc' ? va.localeCompare(vb) : vb.localeCompare(va)
    } else if (field === 'size') {
      va = a.file_size || 0
      vb = b.file_size || 0
    }
    return dir === 'asc' ? va - vb : vb - va
  })

  return files
})

const fileTabs = computed(() => {
  const uploaded = (sessionFiles.value.uploaded_files || []).length
  const produced = (sessionFiles.value.produced_files || []).length
  return [
    { key: 'all', label: '全部', count: uploaded + produced },
    { key: 'uploaded', label: '上传', count: uploaded },
    { key: 'produced', label: '产出', count: produced },
  ]
})

// ── Methods ──
const formatTime = (timeString) => {
  if (!timeString) return '未知时间'
  return new Date(timeString).toLocaleString('zh-CN')
}

const formatRelativeTime = (timeString) => {
  if (!timeString) return ''
  const diff = Date.now() - new Date(timeString).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return '刚刚'
  if (mins < 60) return `${mins} 分钟前`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days} 天前`
  return formatTime(timeString)
}

// Phase 2: 会话进度
const sessionStage = (s) => {
  if (!s) return 'chatting'
  if (s.produced_count > 0) return 'generated'
  if (s.uploaded_count > 0) return 'uploaded'
  return 'chatting'
}
const sessionStageLabel = (s) => {
  const stage = sessionStage(s)
  if (stage === 'generated') return '已生成'
  if (stage === 'uploaded') return '已上传'
  return '对话中'
}

// Phase 2: 全局搜索
const onGlobalSearch = () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(async () => {
    if (!globalSearchQuery.value.trim()) {
      globalSearchResults.value = []
      return
    }
    try {
      const { data } = await workspaceApi.searchFiles({ q: globalSearchQuery.value.trim() })
      globalSearchResults.value = data || []
    } catch {
      globalSearchResults.value = []
    }
  }, 300)
}
const clearGlobalSearch = () => {
  globalSearchQuery.value = ''
  globalSearchResults.value = []
}

// Phase 2: 活动时间线
const loadActivity = async () => {
  try {
    const { data } = await workspaceApi.getActivity(15)
    activityList.value = data || []
  } catch { /* non-critical */ }
}

// Phase 2: 批量选择
const isFileSelected = (file) => selectedFiles.value.some(f => f.id === file.id && f.category === file.category)
const toggleFileSelection = (file) => {
  const idx = selectedFiles.value.findIndex(f => f.id === file.id && f.category === file.category)
  if (idx >= 0) selectedFiles.value.splice(idx, 1)
  else selectedFiles.value.push({ id: file.id, category: file.category, filename: file.filename })
}
const batchDownload = async () => {
  if (selectedFiles.value.length === 0) return
  try {
    const response = await workspaceApi.batchDownload(selectedFiles.value)
    const blob = response.data
    const blobUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = blobUrl
    a.download = 'batch_download.zip'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(blobUrl)
    selectedFiles.value = []
    ElMessage.success('批量下载完成')
  } catch {
    ElMessage.error('批量下载失败，请重试。')
  }
}

const loadStats = async () => {
  try {
    const { data } = await workspaceApi.getStats()
    stats.value = data || { total_sessions: 0, total_uploaded: 0, total_produced: 0 }
  } catch {
    // 统计加载失败 — 非关键
  }
}

const loadSessions = async () => {
  try {
    const { data } = await workspaceApi.getSessions()
    sessionList.value = data || []
    // 默认选中最近的会话
    if (sessionList.value.length > 0 && !selectedSessionId.value) {
      selectedSessionId.value = sessionList.value[0].id
    }
  } catch {
    // 加载失败 — 非关键
  }
}

const loadSessionFiles = async (sessionId) => {
  if (!sessionId) {
    sessionFiles.value = { uploaded_files: [], produced_files: [] }
    return
  }
  loadingFiles.value = true
  try {
    const { data } = await workspaceApi.getSessionFiles(sessionId)
    sessionFiles.value = data || { uploaded_files: [], produced_files: [] }
  } catch {
    sessionFiles.value = { uploaded_files: [], produced_files: [] }
  } finally {
    loadingFiles.value = false
  }
}

const onSessionChange = (sessionId) => {
  activeFileTab.value = 'all'
  filterType.value = ''
  selectedFiles.value = []
  loadSessionFiles(sessionId)
}

const viewInWorkshop = () => {
  if (selectedSessionId.value) {
    router.push({ name: 'Generate', params: { sessionId: selectedSessionId.value } })
  }
}

const showContentSummary = async (file) => {
  summaryDialogTitle.value = `摘要 — ${file.filename}`
  summaryContent.value = ''
  summaryLoading.value = true
  summaryDialogVisible.value = true
  try {
    const { data } = await api.get(`/files/${file.id}/content`)
    summaryContent.value = data?.content || '暂无解析内容。'
  } catch {
    summaryContent.value = '加载失败，请重试。'
  } finally {
    summaryLoading.value = false
  }
}

const viewUploadedFile = async (file) => {
  try {
    const response = await api.get(`/files/${file.id}/download`, { responseType: 'blob' })
    const blob = response.data

    // 从 Content-Disposition 头提取文件名
    let downloadName = file.filename || 'download'
    const disposition = response.headers?.['content-disposition'] || ''
    const utf8Match = disposition.match(/filename\*=UTF-8''(.+)/i)
    if (utf8Match) {
      downloadName = decodeURIComponent(utf8Match[1])
    } else {
      const plainMatch = disposition.match(/filename="?([^";]+)"?/i)
      if (plainMatch) downloadName = plainMatch[1]
    }

    const blobUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = blobUrl
    a.download = downloadName
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(blobUrl)
  } catch {
    ElMessage.error('文件下载失败，请重试。')
  }
}

// ── 版本树抽屉操作 ──

const openVersionDrawer = async (file) => {
  if (!selectedSessionId.value || !file.kind) return
  versionDrawerVisible.value = true
  drawerSelectedFileId.value = file.id
  try {
    const resp = await coursewareApi.getFileTree(selectedSessionId.value, file.kind)
    drawerTreeNodes.value = resp.data || []
  } catch {
    drawerTreeNodes.value = []
  }
  // Load assets for the selected file
  try {
    const resp = await coursewareApi.getFileAssets(file.id)
    drawerAssets.value = resp.data || []
  } catch {
    drawerAssets.value = []
  }
}

const onDrawerFileSelect = async (fileId) => {
  drawerSelectedFileId.value = fileId
  try {
    const resp = await coursewareApi.getFileAssets(fileId)
    drawerAssets.value = resp.data || []
  } catch {
    drawerAssets.value = []
  }
}

const downloadProducedFileById = async (fileId) => {
  try {
    const response = await coursewareApi.downloadFileBlob(fileId)
    const blob = response.data
    const disposition = response.headers?.['content-disposition'] || ''
    const match = disposition.match(/filename\*?=(?:UTF-8'')?([^;\n]+)/i)
    const filename = match ? decodeURIComponent(match[1].replace(/"/g, '')) : 'download'
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('文件下载失败，请重试。')
  }
}

const downloadProducedFile = async (file) => {
  try {
    // download_url from backend is "/api/workspace/..." but axios baseURL is "/api"
    const apiPath = file.download_url?.replace(/^\/api/, '') || `/workspace/outputed-files/${file.id}/download`
    const response = await api.get(apiPath, { responseType: 'blob' })
    const blob = response.data

    // 从 Content-Disposition 头提取文件名（支持 RFC 5987 UTF-8 编码）
    let downloadName = file.filename || 'download'
    const disposition = response.headers?.['content-disposition'] || ''
    const utf8Match = disposition.match(/filename\*=UTF-8''(.+)/i)
    if (utf8Match) {
      downloadName = decodeURIComponent(utf8Match[1])
    } else {
      const plainMatch = disposition.match(/filename="?([^";]+)"?/i)
      if (plainMatch) downloadName = plainMatch[1]
    }

    const blobUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = blobUrl
    a.download = downloadName
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(blobUrl)
  } catch {
    ElMessage.error('文件下载失败，请重试。')
  }
}

// ── Lifecycle ──
onMounted(async () => {
  await Promise.all([loadStats(), loadSessions(), loadActivity()])
  if (selectedSessionId.value) {
    await loadSessionFiles(selectedSessionId.value)
  }
})
</script>

<style scoped>
/* ===== 基础布局 ===== */
.lobby-page {
  min-height: 100vh;
  background: var(--bg-body, #f8f9fa);
}

.page-container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 32px 36px 80px;
}

/* ===== 统计面板 ===== */
.stats-section {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 32px;
  margin-bottom: 48px;
  flex-wrap: wrap;
}

.stats-welcome {
  display: flex;
  align-items: center;
  gap: 16px;
}

.welcome-seal {
  width: 56px;
  height: 56px;
  border: 3px solid var(--cinnabar, #d9480f);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display, 'SimSun', serif);
  font-weight: 900;
  font-size: 26px;
  color: var(--cinnabar, #d9480f);
  transform: rotate(-2deg);
  flex-shrink: 0;
  position: relative;
}

.welcome-seal::before {
  content: '';
  position: absolute;
  inset: 3px;
  border: 1px solid var(--cinnabar, #d9480f);
  border-radius: 4px;
  opacity: 0.3;
}

.stats-title {
  font-size: 28px;
  font-weight: 900;
  letter-spacing: 3px;
  color: var(--ink-black, #212529);
  margin: 0 0 4px 0;
}

.stats-subtitle {
  font-size: 14px;
  color: var(--cinnabar, #d9480f);
  letter-spacing: 2px;
  margin: 0;
}

.stat-cards {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 24px;
  background: var(--bg-card, #ffffff);
  border: 1px solid var(--border-color, #e9ecef);
  border-radius: 14px;
  transition: all 0.3s ease;
  min-width: 140px;
}

.stat-card:hover {
  border-color: var(--cinnabar, #d9480f);
  box-shadow: 0 4px 20px rgba(217, 72, 15, 0.08);
  transform: translateY(-2px);
}

.stat-seal {
  width: 32px;
  height: 32px;
  border: 2px solid var(--cinnabar, #d9480f);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display, 'SimSun', serif);
  font-weight: 700;
  font-size: 14px;
  color: var(--cinnabar, #d9480f);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.stat-number {
  font-size: 24px;
  font-weight: 900;
  color: var(--ink-black, #212529);
  letter-spacing: 1px;
  line-height: 1.1;
}

.stat-label {
  font-size: 12px;
  color: var(--text-muted, #adb5bd);
  letter-spacing: 1px;
}

/* ===== 分区标题 ===== */
.section-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-color, #e9ecef);
}

.section-header h2 {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--ink-black, #212529);
  margin: 0;
}

.section-seal {
  width: 30px;
  height: 30px;
  border: 2px solid var(--cinnabar, #d9480f);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display, 'SimSun', serif);
  font-weight: 700;
  font-size: 13px;
  color: var(--cinnabar, #d9480f);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

/* ===== 会话选择器 ===== */
.session-selector-section {
  margin-bottom: 32px;
}

.selector-row {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.session-select {
  min-width: 360px;
  max-width: 500px;
}

.session-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.session-opt-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-opt-meta {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
  flex-shrink: 0;
  margin-left: 12px;
}

.pin-dot {
  font-size: 11px;
  margin-right: 2px;
}

.session-summary {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.session-summary-time {
  font-size: 12px;
  color: var(--text-muted, #adb5bd);
  letter-spacing: 1px;
}

.session-summary-badge {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 999px;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.session-summary-badge.uploaded {
  background: rgba(61, 90, 128, 0.1);
  color: rgba(61, 90, 128, 0.88);
}

.session-summary-badge.produced {
  background: rgba(91, 140, 90, 0.1);
  color: rgba(91, 140, 90, 0.88);
}

/* ===== 文件浏览器 ===== */
.file-browser-section {
  margin-bottom: 48px;
}

.browser-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.browser-tabs {
  display: flex;
  gap: 4px;
}

.tab-btn {
  border: 1px solid var(--border-color, #e9ecef);
  background: var(--bg-card, #ffffff);
  padding: 7px 18px;
  border-radius: 10px;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary, #6c757d);
  cursor: pointer;
  transition: all 0.25s ease;
  letter-spacing: 0.5px;
}

.tab-btn.active {
  background: var(--cinnabar, #d9480f);
  color: #fff;
  border-color: var(--cinnabar, #d9480f);
  box-shadow: 0 2px 10px rgba(217, 72, 15, 0.2);
}

.tab-btn:not(.active):hover {
  border-color: var(--cinnabar, #d9480f);
  color: var(--cinnabar, #d9480f);
}

.tab-count {
  display: inline-block;
  margin-left: 4px;
  min-width: 18px;
  height: 18px;
  line-height: 18px;
  text-align: center;
  font-size: 10px;
  font-weight: 700;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.08);
}

.tab-btn.active .tab-count {
  background: rgba(255, 255, 255, 0.3);
}

.browser-controls {
  display: flex;
  align-items: center;
  gap: 10px;
}

.filter-select {
  width: 120px;
}

.sort-select {
  width: 120px;
}

.view-toggle {
  display: flex;
  border: 1px solid var(--border-color, #e9ecef);
  border-radius: 8px;
  overflow: hidden;
}

.toggle-btn {
  border: none;
  background: var(--bg-card, #ffffff);
  padding: 5px 10px;
  font-size: 16px;
  cursor: pointer;
  color: var(--text-muted, #adb5bd);
  transition: all 0.2s ease;
  line-height: 1;
}

.toggle-btn.active {
  background: var(--cinnabar, #d9480f);
  color: #fff;
}

.toggle-btn:not(.active):hover {
  color: var(--cinnabar, #d9480f);
}

/* ── 文件网格/列表 ── */
.file-area.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 16px;
}

.file-area.list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* ── 文件卡片 ── */
.file-card {
  background: var(--bg-card, #ffffff);
  border: 1px solid var(--border-color, #e9ecef);
  border-radius: 14px;
  transition: all 0.28s ease;
  overflow: hidden;
  position: relative;
}

.file-card:hover {
  border-color: var(--border-strong, #adb5bd);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
  transform: translateY(-2px);
}

.file-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 3px;
  height: 100%;
  border-radius: 3px 0 0 3px;
  transition: background 0.3s ease;
}

.file-card.uploaded::before {
  background: linear-gradient(180deg, rgba(61, 90, 128, 0.6), rgba(61, 90, 128, 0.2));
}

.file-card.produced::before {
  background: linear-gradient(180deg, rgba(91, 140, 90, 0.6), rgba(91, 140, 90, 0.2));
}

/* 网格模式 */
.file-card.grid {
  padding: 20px 18px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.file-card.grid .file-icon-wrap {
  font-size: 32px;
  margin-bottom: 4px;
}

.file-card.grid .file-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-black, #212529);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: 0.5px;
}

.file-card.grid .file-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.file-card.grid .file-actions {
  margin-top: auto;
  padding-top: 10px;
  border-top: 1px solid var(--border-color, #e9ecef);
  display: flex;
  gap: 8px;
}

/* 列表模式 */
.file-card.list {
  padding: 14px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
}

.file-card.list .file-icon-wrap {
  font-size: 22px;
  flex-shrink: 0;
}

.file-card.list .file-body {
  flex: 1;
  min-width: 0;
}

.file-card.list .file-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-black, #212529);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 3px;
}

.file-card.list .file-meta {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.file-card.list .file-actions {
  flex-shrink: 0;
  display: flex;
  gap: 8px;
}

/* ── 文件元信息 ── */
.file-type-badge {
  font-size: 10px;
  padding: 1px 8px;
  border-radius: 999px;
  font-weight: 600;
}

.file-type-badge.uploaded {
  background: rgba(61, 90, 128, 0.1);
  color: rgba(61, 90, 128, 0.88);
}

.file-type-badge.produced {
  background: rgba(91, 140, 90, 0.1);
  color: rgba(91, 140, 90, 0.88);
}

.file-type-label {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
  letter-spacing: 0.5px;
}

.file-size {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
}

.file-time {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
}

.action-btn {
  font-size: 12px;
  padding: 4px 14px;
  border-radius: 6px;
  border: 1px solid var(--border-color, #e9ecef);
  color: var(--text-secondary, #6c757d);
  text-decoration: none;
  font-weight: 600;
  letter-spacing: 0.5px;
  transition: all 0.25s ease;
  background: transparent;
  cursor: pointer;
}

.action-btn:hover {
  color: var(--cinnabar, #d9480f);
  border-color: var(--cinnabar, #d9480f);
  background: rgba(217, 72, 15, 0.04);
}

.action-btn-secondary {
  border-color: rgba(61, 90, 128, 0.25);
  color: rgba(61, 90, 128, 0.78);
}

.action-btn-secondary:hover {
  color: rgba(61, 90, 128, 1);
  border-color: rgba(61, 90, 128, 0.6);
  background: rgba(61, 90, 128, 0.06);
}

/* ===== 摘要弹窗 ===== */
.summary-loading {
  text-align: center;
  padding: 32px 0;
  color: var(--text-muted, #adb5bd);
  font-size: 14px;
  letter-spacing: 1px;
}

.summary-content {
  max-height: 480px;
  overflow-y: auto;
}

.summary-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-primary, #343a40);
  margin: 0;
  padding: 8px 4px;
  background: transparent;
}

/* ===== 空状态 ===== */
.empty-file-state,
.empty-guide-section {
  text-align: center;
  padding: 48px 0;
}

/* ===== 快速功能 ===== */
.quick-nav-section {
  margin-bottom: 40px;
}

.quick-nav-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.quick-nav-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
  background: var(--bg-card, #ffffff);
  border: 1px solid var(--border-color, #e9ecef);
  border-radius: 14px;
  text-decoration: none;
  color: inherit;
  transition: all 0.3s ease;
}

.quick-nav-item:hover {
  border-color: var(--cinnabar, #d9480f);
  box-shadow: 0 4px 20px rgba(217, 72, 15, 0.08);
  transform: translateY(-3px);
}

.quick-nav-item:hover .seal-mini {
  background: var(--cinnabar, #d9480f);
  color: #fff;
  transform: rotate(0deg) scale(1.05);
}

.nav-icon-wrap {
  flex-shrink: 0;
}

.seal-mini {
  width: 36px;
  height: 36px;
  border: 2px solid var(--cinnabar, #d9480f);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display, 'SimSun', serif);
  font-weight: 700;
  font-size: 15px;
  color: var(--cinnabar, #d9480f);
  transform: rotate(-2deg);
  transition: all 0.3s ease;
}

.nav-info {
  flex: 1;
  min-width: 0;
}

.nav-title {
  display: block;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--ink-black, #212529);
  margin-bottom: 4px;
}

.nav-desc {
  display: block;
  font-size: 12px;
  color: var(--text-muted, #adb5bd);
  letter-spacing: 1px;
}

.nav-arrow {
  font-size: 20px;
  color: var(--cinnabar, #d9480f);
  transition: transform 0.3s ease;
  flex-shrink: 0;
}

.quick-nav-item:hover .nav-arrow {
  transform: translateX(4px);
}

/* ===== 按钮通用 ===== */
.btn {
  border: none;
  padding: 8px 24px;
  border-radius: 6px;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.3s ease;
  letter-spacing: 2px;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.btn-primary {
  background: var(--cinnabar, #d9480f);
  color: #fff;
}

.btn-primary:hover {
  background: var(--cinnabar-light, #e65a25);
  transform: translateY(-1px);
  box-shadow: 0 4px 16px rgba(217, 72, 15, 0.15);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
}

/* ===== Phase 2: 环形图 ===== */
.stat-card-chart {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 200px;
}

.donut-chart {
  width: 48px;
  height: 48px;
  flex-shrink: 0;
}

.donut-svg {
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.donut-segment {
  transition: stroke-dasharray 0.6s ease;
}

.donut-legend {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--text-secondary, #6c757d);
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.legend-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.legend-count {
  font-weight: 700;
  color: var(--ink-black, #212529);
}

/* ===== Phase 2: 全局搜索 ===== */
.global-search-section {
  margin-bottom: 24px;
}

.search-bar {
  position: relative;
  max-width: 600px;
}

.search-input {
  width: 100%;
  padding: 10px 40px 10px 16px;
  border: 1px solid var(--border-color, #e9ecef);
  border-radius: 12px;
  font-size: 14px;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  background: var(--bg-card, #ffffff);
  color: var(--ink-black, #212529);
  outline: none;
  transition: all 0.3s ease;
  letter-spacing: 0.5px;
}

.search-input:focus {
  border-color: var(--cinnabar, #d9480f);
  box-shadow: 0 0 0 3px rgba(217, 72, 15, 0.08);
}

.search-input::placeholder {
  color: var(--text-muted, #adb5bd);
}

.search-clear {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  background: none;
  font-size: 18px;
  color: var(--text-muted, #adb5bd);
  cursor: pointer;
  padding: 2px 6px;
  line-height: 1;
}

.search-clear:hover {
  color: var(--cinnabar, #d9480f);
}

.search-results-section {
  margin-bottom: 32px;
}

.result-count {
  font-size: 13px;
  font-weight: 400;
  color: var(--text-muted, #adb5bd);
  margin-left: 8px;
}

.file-session-tag {
  font-size: 11px;
  color: var(--cinnabar, #d9480f);
  letter-spacing: 0.5px;
  opacity: 0.7;
}

/* ===== Phase 2: 活动时间线 ===== */
.timeline-section {
  margin-bottom: 28px;
}

.timeline-header {
  position: relative;
}

.toggle-timeline {
  position: absolute;
  right: 0;
  top: 50%;
  transform: translateY(-50%);
  border: 1px solid var(--border-color, #e9ecef);
  background: var(--bg-card, #ffffff);
  padding: 3px 14px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--text-secondary, #6c757d);
  cursor: pointer;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  transition: all 0.2s ease;
}

.toggle-timeline:hover {
  border-color: var(--cinnabar, #d9480f);
  color: var(--cinnabar, #d9480f);
}

.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 0;
  padding-left: 16px;
  border-left: 2px solid var(--border-color, #e9ecef);
  margin-left: 6px;
}

.timeline-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 8px 0;
  position: relative;
}

.timeline-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
  margin-top: 4px;
  margin-left: -22px;
  border: 2px solid var(--bg-body, #f8f9fa);
}

.timeline-dot.session {
  background: var(--cinnabar, #d9480f);
}

.timeline-dot.uploaded {
  background: #3d5a80;
}

.timeline-dot.produced {
  background: #5b8c5a;
}

.timeline-body {
  flex: 1;
  min-width: 0;
  display: flex;
  gap: 6px;
  align-items: baseline;
  flex-wrap: wrap;
}

.timeline-event-type {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 8px;
  border-radius: 999px;
  letter-spacing: 0.5px;
}

.timeline-item:has(.timeline-dot.session) .timeline-event-type {
  background: rgba(217, 72, 15, 0.1);
  color: var(--cinnabar, #d9480f);
}

.timeline-item:has(.timeline-dot.uploaded) .timeline-event-type {
  background: rgba(61, 90, 128, 0.1);
  color: #3d5a80;
}

.timeline-item:has(.timeline-dot.produced) .timeline-event-type {
  background: rgba(91, 140, 90, 0.1);
  color: #5b8c5a;
}

.timeline-event-title {
  font-size: 13px;
  color: var(--ink-black, #212529);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 300px;
}

.timeline-event-session {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
}

.timeline-time {
  font-size: 11px;
  color: var(--text-muted, #adb5bd);
  white-space: nowrap;
  flex-shrink: 0;
}

/* ===== Phase 2: 进度标签 ===== */
.progress-tag {
  font-size: 10px;
  padding: 1px 7px;
  border-radius: 999px;
  font-weight: 600;
  letter-spacing: 0.5px;
  white-space: nowrap;
}

.progress-tag.lg {
  font-size: 11px;
  padding: 2px 10px;
}

.progress-tag.chatting {
  background: rgba(173, 181, 189, 0.15);
  color: #868e96;
}

.progress-tag.uploaded {
  background: rgba(61, 90, 128, 0.12);
  color: #3d5a80;
}

.progress-tag.generated {
  background: rgba(91, 140, 90, 0.12);
  color: #5b8c5a;
}

/* ===== Phase 2: 批量下载 ===== */
.batch-download-btn {
  border: 1px solid var(--cinnabar, #d9480f);
  background: rgba(217, 72, 15, 0.06);
  color: var(--cinnabar, #d9480f);
  padding: 5px 16px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  font-family: var(--font-body, 'PingFang SC', sans-serif);
  letter-spacing: 0.5px;
  transition: all 0.25s ease;
}

.batch-download-btn:hover {
  background: var(--cinnabar, #d9480f);
  color: #fff;
}

/* ===== Phase 2: 文件勾选 ===== */
.file-checkbox-wrap {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  cursor: pointer;
}

.file-checkbox-wrap input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: var(--cinnabar, #d9480f);
  cursor: pointer;
}

.file-card.selected {
  border-color: var(--cinnabar, #d9480f);
  background: rgba(217, 72, 15, 0.02);
}

.anim-1-5 { animation: fadeInUp 0.7s 0.1s ease both; }

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.7s 0.05s ease both; }
.anim-2 { animation: fadeInUp 0.7s 0.15s ease both; }
.anim-3 { animation: fadeInUp 0.7s 0.25s ease both; }
.anim-4 { animation: fadeInUp 0.7s 0.35s ease both; }

/* ===== 响应式 ===== */
@media (max-width: 768px) {
  .page-container {
    padding: 24px 16px 60px;
  }

  .stats-section {
    flex-direction: column;
    align-items: flex-start;
    gap: 20px;
  }

  .stat-cards {
    width: 100%;
  }

  .stat-card {
    flex: 1;
    min-width: 100px;
    padding: 12px 14px;
  }

  .stat-number {
    font-size: 18px;
  }

  .session-select {
    min-width: 100%;
  }

  .selector-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }

  .browser-toolbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .browser-controls {
    width: 100%;
    flex-wrap: wrap;
  }

  .quick-nav-grid {
    grid-template-columns: 1fr;
  }

  .file-area.grid {
    grid-template-columns: 1fr;
  }
}
</style>
