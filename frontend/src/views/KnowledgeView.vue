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

        <!-- 知识库类型切换 -->
        <div class="library-tabs">
          <button
            class="tab-btn"
            :class="{ active: activeTab === 'system' }"
            @click="switchTab('system')"
          >
            系统知识库
          </button>
          <button
            class="tab-btn"
            :class="{ active: activeTab === 'personal' }"
            @click="switchTab('personal')"
          >
            个人知识库
          </button>
        </div>

        <!-- 系统知识库 -->
        <template v-if="activeTab === 'system'">
          <!-- 上传区 -->
          <div class="upload-block">
            <h4 class="serif">投卷入阁</h4>
            <p class="desc">
              支持 PDF / Word / PPT / Markdown / HTML / JSON 等常用格式，将作为教学 RAG 的知识源泉。
            </p>
            <el-upload
              drag
              :show-file-list="false"
              :auto-upload="false"
              :on-change="handleSystemUploadChange"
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
            
            <div class="upload-form" style="margin-top: 12px;" v-if="systemUploadFile">
              <div style="font-size: 13px; font-weight: bold; margin-bottom: 6px; color: var(--ink-black);">已选典籍：{{ systemUploadFile.name }}</div>
              <el-input 
                v-model="systemUploadDescription" 
                placeholder="请输入典籍描述 (选填，有助于更精准的检索)" 
                clearable
              />
            </div>

            <button
              class="upload-btn"
              :class="{ disabled: !systemUploadFile || systemUploading }"
              :disabled="!systemUploadFile || systemUploading"
              @click="handleSystemUploadSubmit"
            >
              {{ systemUploading ? '入阁中…' : '开始入阁' }}
            </button>
          </div>

          <div class="ink-divider-h"></div>

          <!-- 系统文档列表 -->
          <div class="documents-block">
            <h4 class="serif">典籍列表</h4>
            <el-skeleton v-if="loadingSystemDocs" animated :rows="3" />
            <div v-else-if="systemDocuments.length === 0" class="empty-hint">
              暂无典籍，请上传文档。
            </div>
            <div v-else class="doc-list">
              <div v-for="doc in systemDocuments" :key="doc.id" class="doc-item">
                <div class="doc-info">
                  <div class="doc-name">{{ doc.filename }}</div>
                  <div class="doc-meta">
                    <span>{{ doc.indexed_chunk_count || 0 }}/{{ doc.chunk_count || 0 }} 个向量块 · {{ indexLabel(doc.index_status) }}</span>
                    <span v-if="doc.description"> · {{ doc.description }}</span>
                  </div>
                  <div v-if="doc.index_error" class="doc-meta">{{ doc.index_error }}</div>
                </div>
                <button v-if="auth.user?.is_admin && canReindex(doc)" class="doc-delete-btn"
                  :disabled="reindexing[doc.id]" @click="reindexDocument(doc, 'system')">
                  {{ reindexing[doc.id] ? '重建中…' : '重建索引' }}
                </button>
                <button class="doc-delete-btn" @click="deleteSystemDoc(doc.id)">
                  删除
                </button>
              </div>
            </div>
          </div>
        </template>

        <!-- 个人知识库 -->
        <template v-if="activeTab === 'personal'">
          <!-- 创建知识库 -->
          <div class="create-library-block">
            <h4 class="serif">创建知识库</h4>
            <div class="create-form">
              <el-input
                v-model="newLibraryName"
                placeholder="知识库名称"
                style="width: 200px;"
              />
              <el-input
                v-model="newLibraryDesc"
                placeholder="描述（选填）"
                style="flex: 1;"
              />
              <button
                class="create-btn"
                :disabled="!newLibraryName.trim() || creatingLibrary"
                @click="createLibrary"
              >
                {{ creatingLibrary ? '创建中…' : '创建' }}
              </button>
              <button
                class="import-btn"
                @click="importDialogVisible = true"
              >
                导入
              </button>
            </div>
          </div>

          <div class="ink-divider-h"></div>

          <!-- 知识库列表 -->
          <div class="libraries-block">
            <h4 class="serif">我的知识库</h4>
            <el-skeleton v-if="loadingLibraries" animated :rows="3" />
            <div v-else-if="libraries.length === 0" class="empty-hint">
              暂无知识库，请先创建一个。
            </div>
            <div v-else class="library-list">
              <div
                v-for="lib in libraries"
                :key="lib.id"
                class="library-item"
                :class="{ active: selectedLibrary?.id === lib.id }"
                @click="selectLibrary(lib)"
              >
                <div class="library-info">
                  <div class="library-name">
                    {{ lib.name }}
                    <span v-if="lib.is_default" class="default-badge">默认</span>
                  </div>
                  <div class="library-meta">
                    {{ lib.document_count || 0 }} 篇文档
                    <span v-if="lib.description"> · {{ lib.description }}</span>
                  </div>
                </div>
                <div class="library-actions">
                  <button class="action-btn" @click.stop="renameLibrary(lib)">重命名</button>
                  <button class="action-btn" @click.stop="openUploadDialog(lib)">上传</button>
                  <button class="action-btn" @click.stop="openShareDialog(lib)">分享</button>
                  <button class="action-btn danger" @click.stop="deleteLibrary(lib.id)">删除</button>
                </div>
              </div>
            </div>
          </div>

          <!-- 选中知识库的文档列表 -->
          <template v-if="selectedLibrary">
            <div class="ink-divider-h"></div>
            <div class="documents-block">
              <h4 class="serif">{{ selectedLibrary.name }} - 文档列表</h4>
              <el-skeleton v-if="loadingPersonalDocs" animated :rows="3" />
              <div v-else-if="personalDocuments.length === 0" class="empty-hint">
                该知识库暂无文档，点击"上传"添加。
              </div>
              <div v-else class="doc-list">
                <div v-for="doc in personalDocuments" :key="doc.id" class="doc-item">
                  <div class="doc-info">
                    <div class="doc-name">{{ doc.filename }}</div>
                    <div class="doc-meta">
                      <span>{{ doc.indexed_chunk_count || 0 }}/{{ doc.chunk_count || 0 }} 个向量块 · {{ indexLabel(doc.index_status) }}</span>
                      <span v-if="doc.description"> · {{ doc.description }}</span>
                    </div>
                    <div v-if="doc.index_error" class="doc-meta">{{ doc.index_error }}</div>
                  </div>
                  <button v-if="canReindex(doc)" class="doc-delete-btn"
                    :disabled="reindexing[doc.id]" @click="reindexDocument(doc, 'personal')">
                    {{ reindexing[doc.id] ? '重建中…' : '重建索引' }}
                  </button>
                  <button class="doc-delete-btn" @click="deletePersonalDoc(doc.id)">
                    删除
                  </button>
                </div>
              </div>
            </div>
          </template>
        </template>

        <div class="ink-divider-h"></div>

        <!-- 检索区 -->
        <div class="search-block">
          <h4 class="serif">查阅典籍</h4>
          <p class="desc">输入查询问题，查看 RAG 能够检索到的知识片段。</p>
          <div class="search-options" v-if="activeTab === 'personal'">
            <label class="checkbox-label">
              <input type="checkbox" v-model="searchIncludeSystem" />
              包含系统知识库
            </label>
          </div>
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
                <span class="result-title">{{ item.filename || item.metadata?.filename || '知识片段' }}</span>
                <span v-if="item.library_name" class="result-library">{{ item.library_name }}</span>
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
            <div class="stat-icon-seal">系</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ stats.system?.total_documents ?? '—' }}</div>
              <div class="stat-label">系统典籍</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon-seal">个</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ stats.personal?.total_libraries ?? '—' }}</div>
              <div class="stat-label">个人知识库</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon-seal">籍</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ stats.personal?.total_documents ?? '—' }}</div>
              <div class="stat-label">个人典籍</div>
            </div>
          </div>
          <div class="stat-card">
            <div class="stat-icon-seal">向</div>
            <div class="stat-info">
              <div class="stat-value serif">{{ (stats.system?.total_chunks || 0) + (stats.personal?.total_chunks || 0) }}</div>
              <div class="stat-label">向量条目</div>
            </div>
          </div>
        </div>

        <div class="tip-card">
          <h4 class="serif">治学之道</h4>
          <ul>
            <li>系统知识库由管理员维护，所有用户共享。</li>
            <li>个人知识库可创建多个，按主题分类管理。</li>
            <li>按章节拆分文档，有利于更精准的检索。</li>
          </ul>
        </div>
      </aside>
    </section>

    <!-- 上传文档对话框 -->
    <el-dialog
      v-model="uploadDialogVisible"
      title="上传文档到知识库"
      width="500px"
    >
      <div class="dialog-content">
        <p style="margin-bottom: 12px;">上传到：<strong>{{ uploadTargetLibrary?.name }}</strong></p>
        <el-upload
          drag
          :show-file-list="false"
          :auto-upload="false"
          :on-change="handlePersonalUploadChange"
          class="upload-area"
        >
          <div class="upload-inner">
            <div class="upload-stamp">卷</div>
            <div class="upload-text">
              拖拽文档至此，或 <em>点击选择</em>
            </div>
          </div>
        </el-upload>
        <div v-if="personalUploadFile" style="margin-top: 12px;">
          <div style="font-size: 13px; margin-bottom: 6px;">已选：{{ personalUploadFile.name }}</div>
          <el-input
            v-model="personalUploadDescription"
            placeholder="文档描述（选填）"
          />
        </div>
      </div>
      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="personalUploading"
          :disabled="!personalUploadFile"
          @click="handlePersonalUploadSubmit"
        >
          上传
        </el-button>
      </template>
    </el-dialog>

    <!-- 分享对话框 -->
    <el-dialog
      v-model="shareDialogVisible"
      title="分享知识库"
      width="480px"
      class="share-dialog"
    >
      <div class="share-dialog-content">
        <div class="share-library-info">
          <div class="share-library-icon">卷</div>
          <div class="share-library-name">{{ shareTargetLibrary?.name }}</div>
        </div>
        
        <div v-if="!currentShareCode" class="share-empty">
          <div class="share-empty-icon">🔗</div>
          <div class="share-empty-text">生成分享码后，其他人可以导入您的知识库副本</div>
          <el-button type="primary" :loading="generatingShareCode" @click="generateShareCode">
            生成分享码
          </el-button>
        </div>
        
        <div v-else class="share-code-section">
          <div class="share-code-label">您的分享码</div>
          <div class="share-code-card">
            <div class="share-code-stamp">享</div>
            <div class="share-code-main">
              <div class="share-code-text">{{ currentShareCode }}</div>
              <div class="share-code-hint">将此码分享给他人即可导入</div>
            </div>
          </div>
          <div class="share-actions">
            <el-button type="primary" @click="copyShareCode">
              <span>📋</span> 复制分享码
            </el-button>
            <el-button type="danger" plain @click="revokeShareCode">
              撤销分享
            </el-button>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="shareDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 导入对话框 -->
    <el-dialog
      v-model="importDialogVisible"
      title="导入知识库"
      width="520px"
      @keydown.enter="handleImportDialogEnter"
    >
      <div class="import-dialog-content">
        <div class="import-input-section">
          <div class="import-input-label">输入分享码</div>
          <div class="import-input-row">
            <el-input
              v-model="importShareCode"
              placeholder="请输入8位分享码"
              style="flex: 1;"
              maxlength="8"
            />
            <el-button type="primary" :loading="previewLoading" @click="previewSharedLibrary">
              预览
            </el-button>
          </div>
        </div>
        
        <div v-if="importPreview" class="import-preview-section">
          <div class="preview-card">
            <div class="preview-header">
              <div class="preview-icon">📚</div>
              <div class="preview-info">
                <div class="preview-name">{{ importPreview.name }}</div>
                <div class="preview-meta">共 {{ importPreview.document_count }} 篇文档</div>
              </div>
            </div>
            <div v-if="importPreview.documents?.length" class="preview-docs">
              <div v-for="doc in importPreview.documents" :key="doc.id" class="preview-doc-item">
                <span class="doc-icon">📄</span>
                <span class="doc-name">{{ doc.filename }}</span>
                <span class="doc-chunks">{{ doc.chunk_count }} 块</span>
              </div>
            </div>
          </div>
          <div class="import-name-section">
            <div class="import-name-label">自定义名称（选填）</div>
            <el-input
              v-model="importLibraryName"
              placeholder="留空则使用原名称 + （导入）"
            />
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="importLoading"
          :disabled="!importPreview"
          @click="importSharedLibrary"
        >
          确认导入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { knowledgeApi } from '../api'
import { useAuthStore } from '../stores/auth'
import EmptyStateArt from '../components/EmptyStateArt.vue'

const activeTab = ref('system')
const auth = useAuthStore()
onMounted(() => {
  if (auth.user?.is_admin === undefined) auth.fetchMe()
})
const reindexing = ref({})
const indexLabel = (status) => ({ ready: '索引可用', failed: '索引未完成', needs_rebuild: '需要重建', pending: '正在建立索引' }[status] || '待索引')
const canReindex = (doc) => ['failed', 'needs_rebuild'].includes(doc.index_status)

const reindexDocument = async (document, kind) => {
  reindexing.value[document.id] = true
  try {
    const response = kind === 'system'
      ? await knowledgeApi.reindexSystem(document.id)
      : await knowledgeApi.reindexPersonal(document.id)
    Object.assign(document, response.data)
    if (document.index_status === 'pending') ElMessage.success('已开始重建索引')
    else if (document.index_status === 'ready') ElMessage.success('索引已恢复')
    else ElMessage.warning(document.index_error || '索引未完成，请检查向量服务配置')
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '索引重建失败')
  } finally {
    delete reindexing.value[document.id]
  }
}

const systemUploadFile = ref(null)
const systemUploadDescription = ref('')
const systemUploading = ref(false)
const systemDocuments = ref([])
const loadingSystemDocs = ref(false)

const libraries = ref([])
const loadingLibraries = ref(false)
const selectedLibrary = ref(null)
const personalDocuments = ref([])
const loadingPersonalDocs = ref(false)

const newLibraryName = ref('')
const newLibraryDesc = ref('')
const creatingLibrary = ref(false)

const uploadDialogVisible = ref(false)
const uploadTargetLibrary = ref(null)
const personalUploadFile = ref(null)
const personalUploadDescription = ref('')
const personalUploading = ref(false)

const query = ref('')
const searching = ref(false)
const results = ref([])
const searchIncludeSystem = ref(true)

const stats = ref({})
const loadingStats = ref(false)

const shareDialogVisible = ref(false)
const shareTargetLibrary = ref(null)
const currentShareCode = ref('')
const generatingShareCode = ref(false)

const importDialogVisible = ref(false)
const importShareCode = ref('')
const importLibraryName = ref('')
const importPreview = ref(null)
const previewLoading = ref(false)
const importLoading = ref(false)

const toChineseNum = (n) => {
  const nums = ['零', '壹', '贰', '叁', '肆', '伍', '陆', '柒', '捌', '玖', '拾']
  return nums[n] || n
}

const switchTab = (tab) => {
  activeTab.value = tab
  if (tab === 'system') {
    fetchSystemDocuments()
  } else {
    fetchLibraries()
  }
}

const handleSystemUploadChange = (file) => {
  systemUploadFile.value = file.raw
}

const handleSystemUploadSubmit = async () => {
  if (!systemUploadFile.value) return
  systemUploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', systemUploadFile.value)
    if (systemUploadDescription.value.trim()) {
      fd.append('description', systemUploadDescription.value.trim())
    }
    const response = await knowledgeApi.uploadSystem(fd)
    if (['ready', 'pending'].includes(response.data.index_status)) ElMessage.success(response.data.message)
    else ElMessage.warning(response.data.message)
    systemUploadFile.value = null
    systemUploadDescription.value = ''
    fetchSystemDocuments()
    fetchStats()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '入阁失败，请检查后端服务')
  } finally {
    systemUploading.value = false
  }
}

const fetchSystemDocuments = async () => {
  loadingSystemDocs.value = true
  try {
    const res = await knowledgeApi.getSystemDocuments()
    systemDocuments.value = res.data?.documents || []
  } catch {
    systemDocuments.value = []
  } finally {
    loadingSystemDocs.value = false
  }
}

// 有文档正在建立索引时定时刷新进度；不显示加载状态，避免列表闪烁
const refreshPendingDocuments = async () => {
  const isPending = (doc) => doc.index_status === 'pending'
  const merge = (target, fresh) => {
    const byId = new Map(fresh.map((doc) => [doc.id, doc]))
    target.forEach((doc) => Object.assign(doc, byId.get(doc.id) || {}))
  }
  try {
    if (systemDocuments.value.some(isPending)) {
      const res = await knowledgeApi.getSystemDocuments()
      merge(systemDocuments.value, res.data?.documents || [])
    }
    const library = selectedLibrary.value
    if (library && personalDocuments.value.some(isPending)) {
      const res = await knowledgeApi.getPersonalDocuments(library.id)
      if (selectedLibrary.value?.id === library.id) merge(personalDocuments.value, res.data?.documents || [])
    }
  } catch {
    // 下次继续
  }
  if (!unmounted) indexTimer = setTimeout(refreshPendingDocuments, 3000)
}
let unmounted = false
let indexTimer = setTimeout(refreshPendingDocuments, 3000)
onUnmounted(() => {
  unmounted = true
  clearTimeout(indexTimer)
})

const deleteSystemDoc = async (docId) => {
  try {
    await ElMessageBox.confirm('确定要删除此文档吗？', '确认删除', {
      type: 'warning',
    })
    await knowledgeApi.deleteSystemDocument(docId)
    ElMessage.success('删除成功')
    fetchSystemDocuments()
    fetchStats()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '删除失败')
    }
  }
}

const fetchLibraries = async () => {
  loadingLibraries.value = true
  try {
    const res = await knowledgeApi.getLibraries()
    libraries.value = res.data?.libraries || []
    if (selectedLibrary.value?.id) {
      const refreshed = libraries.value.find((lib) => lib.id === selectedLibrary.value.id)
      selectedLibrary.value = refreshed || null
    }
  } catch {
    libraries.value = []
  } finally {
    loadingLibraries.value = false
  }
}

const createLibrary = async () => {
  if (!newLibraryName.value.trim()) return
  creatingLibrary.value = true
  try {
    const fd = new FormData()
    fd.append('name', newLibraryName.value.trim())
    if (newLibraryDesc.value.trim()) {
      fd.append('description', newLibraryDesc.value.trim())
    }
    await knowledgeApi.createLibrary(fd)
    ElMessage.success('知识库创建成功')
    newLibraryName.value = ''
    newLibraryDesc.value = ''
    fetchLibraries()
    fetchStats()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '创建失败')
  } finally {
    creatingLibrary.value = false
  }
}

const selectLibrary = async (lib) => {
  selectedLibrary.value = lib
  await fetchPersonalDocuments(lib.id)
}

const fetchPersonalDocuments = async (libraryId) => {
  loadingPersonalDocs.value = true
  try {
    const res = await knowledgeApi.getPersonalDocuments(libraryId)
    personalDocuments.value = res.data?.documents || []
  } catch {
    personalDocuments.value = []
  } finally {
    loadingPersonalDocs.value = false
  }
}

const openUploadDialog = (lib) => {
  uploadTargetLibrary.value = lib
  personalUploadFile.value = null
  personalUploadDescription.value = ''
  uploadDialogVisible.value = true
}

const renameLibrary = async (lib) => {
  if (!lib?.id) return
  try {
    const { value } = await ElMessageBox.prompt(
      '请输入新的知识库名称',
      '重命名知识库',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputValue: lib.name || '',
        inputValidator: (val) => (val && val.trim().length > 0) || '名称不能为空',
      }
    )

    const nextName = value?.trim()
    if (!nextName || nextName === lib.name) return

    const fd = new FormData()
    fd.append('name', nextName)
    await knowledgeApi.updateLibrary(lib.id, fd)

    ElMessage.success('知识库已重命名')
    await fetchLibraries()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '重命名失败')
    }
  }
}

const handlePersonalUploadChange = (file) => {
  personalUploadFile.value = file.raw
}

const handlePersonalUploadSubmit = async () => {
  if (!personalUploadFile.value || !uploadTargetLibrary.value) return
  personalUploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', personalUploadFile.value)
    if (personalUploadDescription.value.trim()) {
      fd.append('description', personalUploadDescription.value.trim())
    }
    const response = await knowledgeApi.uploadPersonalDocument(uploadTargetLibrary.value.id, fd)
    if (['ready', 'pending'].includes(response.data.index_status)) ElMessage.success(response.data.message)
    else ElMessage.warning(response.data.message)
    uploadDialogVisible.value = false
    personalUploadFile.value = null
    personalUploadDescription.value = ''
    fetchLibraries()
    if (selectedLibrary.value?.id === uploadTargetLibrary.value.id) {
      fetchPersonalDocuments(uploadTargetLibrary.value.id)
    }
    fetchStats()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '上传失败')
  } finally {
    personalUploading.value = false
  }
}

const deleteLibrary = async (libraryId) => {
  try {
    await ElMessageBox.confirm('确定要删除此知识库吗？所有文档将被删除。', '确认删除', {
      type: 'warning',
    })
    await knowledgeApi.deleteLibrary(libraryId)
    ElMessage.success('删除成功')
    if (selectedLibrary.value?.id === libraryId) {
      selectedLibrary.value = null
      personalDocuments.value = []
    }
    fetchLibraries()
    fetchStats()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '删除失败')
    }
  }
}

const deletePersonalDoc = async (docId) => {
  try {
    await ElMessageBox.confirm('确定要删除此文档吗？', '确认删除', {
      type: 'warning',
    })
    await knowledgeApi.deletePersonalDocument(docId)
    ElMessage.success('删除成功')
    if (selectedLibrary.value) {
      fetchPersonalDocuments(selectedLibrary.value.id)
    }
    fetchLibraries()
    fetchStats()
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error(e.response?.data?.detail || '删除失败')
    }
  }
}

const handleSearch = async () => {
  if (!query.value.trim()) return
  searching.value = true
  results.value = []
  try {
    const params = {
      top_k: 5,
      include_system: activeTab.value === 'system' || searchIncludeSystem.value,
      include_personal: activeTab.value === 'personal',
    }
    if (selectedLibrary.value && activeTab.value === 'personal') {
      params.library_id = selectedLibrary.value.id
    }
    const res = await knowledgeApi.search(query.value, params)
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

const openShareDialog = (lib) => {
  shareTargetLibrary.value = lib
  currentShareCode.value = lib.share_code || ''
  shareDialogVisible.value = true
}

const generateShareCode = async () => {
  if (!shareTargetLibrary.value) return
  generatingShareCode.value = true
  try {
    const res = await knowledgeApi.generateShareCode(shareTargetLibrary.value.id)
    currentShareCode.value = res.data.share_code
    shareTargetLibrary.value.share_code = currentShareCode.value
    ElMessage.success('分享码已生成')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '生成分享码失败')
  } finally {
    generatingShareCode.value = false
  }
}

const revokeShareCode = async () => {
  if (!shareTargetLibrary.value) return
  try {
    await knowledgeApi.revokeShareCode(shareTargetLibrary.value.id)
    currentShareCode.value = ''
    shareTargetLibrary.value.share_code = null
    ElMessage.success('分享码已撤销')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '撤销分享码失败')
  }
}

const copyShareCode = async () => {
  try {
    await navigator.clipboard.writeText(currentShareCode.value)
    ElMessage.success('分享码已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败')
  }
}

const previewSharedLibrary = async () => {
  if (!importShareCode.value.trim()) return
  previewLoading.value = true
  try {
    const res = await knowledgeApi.previewSharedLibrary(importShareCode.value.trim())
    importPreview.value = res.data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '预览失败')
    importPreview.value = null
  } finally {
    previewLoading.value = false
  }
}

const importSharedLibrary = async () => {
  if (!importShareCode.value.trim()) return
  importLoading.value = true
  try {
    const name = importLibraryName.value.trim() || null
    const res = await knowledgeApi.importSharedLibrary(importShareCode.value.trim(), name)
    ElMessage.success(res.data.message || '导入成功')
    importDialogVisible.value = false
    importPreview.value = null
    importShareCode.value = ''
    importLibraryName.value = ''
    fetchLibraries()
    fetchStats()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '导入失败')
  } finally {
    importLoading.value = false
  }
}

const handleImportDialogEnter = () => {
  if (importPreview.value) {
    importSharedLibrary()
  } else {
    previewSharedLibrary()
  }
}

onMounted(() => {
  fetchStats()
  fetchSystemDocuments()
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

/* ── Tabs ── */
.library-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}

.tab-btn {
  padding: 8px 20px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-overlay);
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition);
}

.tab-btn:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
}

.tab-btn.active {
  background: var(--cinnabar);
  border-color: var(--cinnabar);
  color: #fff;
}

/* ── Upload ── */
.upload-block h4,
.search-block h4,
.documents-block h4,
.libraries-block h4,
.create-library-block h4 {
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

.upload-btn,
.create-btn,
.search-btn {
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

.upload-btn:hover:not(.disabled),
.create-btn:hover:not(:disabled),
.search-btn:hover {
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

/* ── Create Library ── */
.create-form {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-top: 12px;
}

.create-btn {
  letter-spacing: 1px;
}

.import-btn {
  background: transparent;
  border: 1px solid var(--cinnabar);
  color: var(--cinnabar);
  padding: 8px 24px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 1px;
}

.import-btn:hover {
  background: var(--cinnabar);
  color: #fff;
}

/* ── Share Dialog ── */
.share-dialog-content {
  padding: 8px 0;
}

.share-library-info {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.share-library-icon {
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--cinnabar);
  color: #fff;
  font-size: 20px;
  font-weight: 700;
  border-radius: var(--radius-sm);
  font-family: var(--font-serif);
}

.share-library-name {
  font-size: 18px;
  font-weight: 600;
  color: var(--ink-black);
}

.share-empty {
  text-align: center;
  padding: 32px 16px;
}

.share-empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.share-empty-text {
  font-size: 14px;
  color: var(--text-secondary);
  margin-bottom: 20px;
  line-height: 1.6;
}

.share-code-section {
  text-align: center;
}

.share-code-label {
  font-size: 13px;
  color: var(--text-muted);
  margin-bottom: 12px;
}

.share-code-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
  background: linear-gradient(135deg, var(--bg-card) 0%, var(--bg-overlay) 100%);
  border: 2px solid var(--cinnabar);
  border-radius: var(--radius-md);
  margin-bottom: 20px;
  position: relative;
  overflow: hidden;
}

.share-code-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 4px;
  background: linear-gradient(90deg, var(--cinnabar), var(--gold-accent), var(--cinnabar));
}

.share-code-stamp {
  width: 56px;
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--cinnabar);
  color: #fff;
  font-size: 24px;
  font-weight: 700;
  border-radius: 50%;
  font-family: var(--font-serif);
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(197, 61, 67, 0.3);
}

.share-code-main {
  flex: 1;
  text-align: left;
}

.share-code-text {
  font-size: 32px;
  font-weight: 700;
  font-family: monospace;
  letter-spacing: 6px;
  color: var(--cinnabar);
  margin-bottom: 4px;
}

.share-code-hint {
  font-size: 12px;
  color: var(--text-muted);
}

.share-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
}

/* ── Import Dialog ── */
.import-dialog-content {
  padding: 8px 0;
}

.import-input-section {
  margin-bottom: 20px;
}

.import-input-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 8px;
}

.import-input-row {
  display: flex;
  gap: 8px;
}

.import-preview-section {
  margin-top: 16px;
}

.preview-card {
  padding: 16px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  margin-bottom: 16px;
}

.preview-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-color);
}

.preview-icon {
  font-size: 32px;
}

.preview-info {
  flex: 1;
}

.preview-name {
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-black);
  margin-bottom: 4px;
}

.preview-meta {
  font-size: 12px;
  color: var(--text-muted);
}

.preview-docs {
  max-height: 180px;
  overflow-y: auto;
}

.preview-doc-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: var(--bg-overlay);
  border-radius: var(--radius-sm);
  margin-bottom: 6px;
  font-size: 13px;
}

.preview-doc-item:last-child {
  margin-bottom: 0;
}

.doc-icon {
  font-size: 14px;
}

.doc-name {
  flex: 1;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-chunks {
  font-size: 11px;
  color: var(--text-muted);
  background: var(--indigo-glow);
  color: var(--indigo);
  padding: 2px 6px;
  border-radius: 3px;
}

.import-name-section {
  margin-top: 16px;
}

.import-name-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 8px;
}

/* ── Library List ── */
.library-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.library-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-overlay);
  cursor: pointer;
  transition: var(--transition);
}

.library-item:hover {
  border-color: var(--border-strong);
}

.library-item.active {
  border-color: var(--cinnabar);
  background: rgba(200, 80, 70, 0.05);
}

.library-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-black);
}

.default-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 3px;
  background: var(--jade);
  color: #fff;
  margin-left: 6px;
}

.library-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.library-actions {
  display: flex;
  gap: 6px;
}

.action-btn {
  padding: 4px 10px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: var(--transition);
}

.action-btn:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
}

.action-btn.danger:hover {
  border-color: #f56c6c;
  color: #f56c6c;
}

/* ── Document List ── */
.doc-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.doc-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-color);
  background: var(--bg-overlay);
}

.doc-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-black);
}

.doc-meta {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 2px;
}

.doc-delete-btn {
  padding: 4px 10px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: var(--transition);
}

.doc-delete-btn:hover {
  border-color: #f56c6c;
  color: #f56c6c;
}

.empty-hint {
  text-align: center;
  padding: 24px;
  color: var(--text-muted);
  font-size: 13px;
}

/* ── Search ── */
.search-options {
  margin-bottom: 10px;
}

.checkbox-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-secondary);
  cursor: pointer;
}

.search-row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.search-btn {
  white-space: nowrap;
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

.result-library {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(91, 140, 90, 0.1);
  color: var(--jade);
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

/* ── Dialog ── */
.dialog-content {
  padding: 10px 0;
}

@media (max-width: 1100px) {
  .knowledge-layout {
    grid-template-columns: 1fr;
  }
}
</style>
