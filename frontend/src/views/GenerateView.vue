<template>
  <div class="generate-page">
    <section class="layout" :class="{ expanded: previewExpanded }">
      <div v-show="!previewExpanded" class="panel glass-card control-panel">
        <div class="ctrl-header">
          <h2>课件工作台</h2>
          <button class="back-link" @click="goBack">← 返回对话</button>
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

          <div class="ctrl-section" v-if="courseware.id && (activeTab === 'ppt' || activeTab === 'word')">
            <div class="ctrl-section-title">基于对话二次定稿({{ activeTab === 'ppt' ? 'PPT' : 'Word教案' }})</div>
            <textarea class="edit-textarea" v-model="editPrompt" rows="3" :placeholder="activeTab === 'ppt' ? '例如：将第一页幻灯片背景修改为蓝色并加粗标题...' : '例如：将教学重难点修改得更符合初学者的水平，并删去活动二...'" :disabled="editing"></textarea>
            <button class="primary-btn wide" style="margin-top: 8px; font-size: 13px; padding: 6px 0;" :disabled="editing || !editPrompt.trim()" @click="submitEdit">
              {{ editing ? '正在打补丁更新...' : '发送修改指令' }}
            </button>
          </div>
        </div>

        <div class="ctrl-footer">
          <button class="primary-btn" :disabled="!canGenerate" @click="startGenerate">
            {{ generating ? '正在生成...' : '开始生成' }}
          </button>
          <p v-if="!currentSessionId" class="hint compact">当前没有可用会话，无法发起生成。</p>
          <p v-else-if="generating" class="hint compact">生成后会自动加载预览。</p>

          <template v-if="courseware.id">
            <div class="export-grid">
              <button
                v-for="f in downloadableFiles"
                :key="f.id"
                class="ghost-btn wide"
                @click="downloadByFileId(f.id)"
              >
                下载 {{ kindLabel(f.kind) }}
              </button>
              <button class="ghost-btn wide" :disabled="generating" @click="startGenerate">重新生成</button>
            </div>
          </template>
        </div>
      </div>

      <div class="panel glass-card preview-panel">
        <div class="header preview-header">
          <div class="preview-title-group">
            <div>
              <h2>实时预览</h2>
              <p class="sub">{{ statusText }}</p>
            </div>
            
            <div v-if="versions.length > 0" class="version-selector" style="margin-left: 20px;">
              <el-select v-model="currentVersionId" size="small" style="width: 280px" @change="onVersionChange" placeholder="选择版本快照">
                <el-option
                  v-for="v in sortedVersions"
                  :key="v.id"
                  :value="v.id"
                  :label="'v' + v.version_num + ' [' + v.target_kind_label + '] - ' + v.user_prompt"
                ></el-option>
              </el-select>
            </div>

            <el-tabs v-if="previewableTabs.length" v-model="activeTab" class="header-tabs">
              <el-tab-pane
                v-for="tab in previewableTabs"
                :key="tab.name"
                :label="tab.label"
                :name="tab.name"
              />
            </el-tabs>
          </div>
          <button class="ghost-btn expand-btn" @click="togglePreviewExpanded">
            {{ previewExpanded ? '收起预览' : '展开预览' }}
          </button>
        </div>

        <div v-if="hydratingCourseware || (generating && !courseware.id)" class="state">
          正在加载课件预览...
        </div>
        <div v-else-if="!courseware.id" class="state">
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
            <div v-show="activeTab === 'ppt'" class="preview-shell">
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
            <div v-show="activeTab === 'word'" class="preview-shell">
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
            <div v-show="activeTab === 'game'" class="preview-shell">
              <div v-if="previewLoading.game" class="state">小游戏正在加载...</div>
              <div v-else-if="gameHtml" class="game-wrap">
                <iframe
                  class="game-frame"
                  :srcdoc="gameHtml"
                  title="小游戏预览"
                  sandbox="allow-scripts allow-same-origin"
                ></iframe>
                <button class="ghost-btn" @click="downloadFirstOfKind('game')">在新窗口打开</button>
              </div>
              <div v-else class="fallback">
                <p>{{ previewError.game || '小游戏预览不可用，可以直接下载查看。' }}</p>
              </div>
            </div>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import VueOfficeDocx from '@vue-office/docx'
import '@vue-office/docx/lib/index.css'
import VueOfficePptx from '@vue-office/pptx'
import { chatApi, coursewareApi } from '../api'

const route = useRoute()
const router = useRouter()

const mode = ref('fast')
const enableWebSearch = ref(false)
const enableAiImage = ref(false)
const generatePpt = ref(true)
const generateWord = ref(true)
const generateGame = ref(false)
const gameType = ref('quiz')
const generating = ref(false)
const hydratingCourseware = ref(false)
const previewExpanded = ref(false)

const editing = ref(false)
const editPrompt = ref('')

const intentData = ref(null)
const courseware = ref({})
const coursewareFiles = ref([])  // 产出文件列表
const versions = ref([])
const currentVersionId = ref('')
const activeTab = ref('ppt')
const resolvedSessionId = ref('')

const pptPdfUrl = ref('')
const pptData = ref(null)
const wordData = ref(null)
const gameHtml = ref('')

const previewLoading = ref({ ppt: false, word: false, game: false })
const previewError = ref({ ppt: '', word: '', game: '' })

// ── Computed ──

const routeCoursewareId = computed(() => {
  const queryId = typeof route.query.coursewareId === 'string' ? route.query.coursewareId : ''
  const paramId = typeof route.params.coursewareId === 'string' ? route.params.coursewareId : ''
  return queryId || paramId
})

const currentSessionId = computed(() => {
  const routeSessionId = typeof route.params.sessionId === 'string' ? route.params.sessionId : ''
  return routeSessionId || resolvedSessionId.value || courseware.value.session_id || ''
})

const canGenerate = computed(() => {
  return Boolean(currentSessionId.value) && !generating.value && (generatePpt.value || generateWord.value || generateGame.value)
})

const statusText = computed(() => {
  if (!courseware.value.id) return '等待生成'
  if (previewLoading.value.ppt || previewLoading.value.word || previewLoading.value.game) return '预览加载中'
  return '预览已就绪'
})

const intentTags = computed(() => {
  if (!intentData.value) return []
  const tags = []
  if (intentData.value.subject) tags.push({ label: '学科', value: intentData.value.subject })
  if (intentData.value.topic) tags.push({ label: '主题', value: intentData.value.topic })
  if (intentData.value.grade_level) tags.push({ label: '学段', value: intentData.value.grade_level })
  if (intentData.value.duration) tags.push({ label: '时长', value: intentData.value.duration })
  return tags
})

// 从文件列表中找到各 kind 的文件
const filesByKind = computed(() => {
  const map = {}
  for (const f of coursewareFiles.value) {
    if (!map[f.kind]) map[f.kind] = []
    map[f.kind].push(f)
  }
  return map
})

// 仅对于 PPT 加入按版本选择的逻辑（使用 file_id 而非文件名）
const activePptFile = computed(() => {
  const pptFiles = filesByKind.value.ppt || []
  if (!currentVersionId.value) return pptFiles[0] // 默认最新
  
  const v = versions.value.find(v => v.id === currentVersionId.value)
  if (!v || !v.ppt_file_id) return pptFiles[0]
  
  return pptFiles.find(f => f.id === v.ppt_file_id) || pptFiles[0]
})

const activeWordFile = computed(() => {
  const wordFiles = filesByKind.value.word || []
  if (!currentVersionId.value) return wordFiles[0] // 默认最新
  
  const v = versions.value.find(v => v.id === currentVersionId.value)
  if (!v || !v.word_file_id) return wordFiles[0]
  
  return wordFiles.find(f => f.id === v.word_file_id) || wordFiles[0]
})

const downloadableFiles = computed(() => {
  const result = []
  if (activePptFile.value) result.push(activePptFile.value)
  if (activeWordFile.value) result.push(activeWordFile.value)
  const gameFile = (filesByKind.value.game || [])[0]
  if (gameFile) result.push(gameFile)
  return result
})

// 预览标签页
const previewableTabs = computed(() => {
  const tabs = []
  if (filesByKind.value.ppt) tabs.push({ name: 'ppt', label: 'PPT 预览' })
  if (filesByKind.value.word) tabs.push({ name: 'word', label: 'Word 预览' })
  if (filesByKind.value.game) tabs.push({ name: 'game', label: '小游戏预览' })
  return tabs
})

const augmentedVersions = computed(() => {
  return versions.value.map(v => {
    let target = '全局'
    if (v.parent_version_id) {
      const parent = versions.value.find(p => p.id === v.parent_version_id)
      if (parent) {
        if (v.word_file_id && v.word_file_id !== parent.word_file_id) {
          target = 'Word'
        } else if (v.ppt_file_id && v.ppt_file_id !== parent.ppt_file_id) {
          target = 'PPT'
        }
      }
    }
    return { ...v, target_kind_label: target }
  })
})

const sortedVersions = computed(() => {
  return [...augmentedVersions.value].sort((a, b) => b.version_num - a.version_num)
})

// 从文件 metadata 中获取 outline
const pptOutlineSlides = computed(() => {
  const pptFile = activePptFile.value
  return pptFile?.metadata?.slides || []
})

// 从文件 metadata 中获取 lesson plan fallback
const lessonPlanFallbackText = computed(() => {
  const wordFile = activeWordFile.value
  const plan = wordFile?.metadata
  if (!plan) return '当前没有可展示的教案摘要信息。'
  const lines = []
  if (plan.title) lines.push(`标题：${plan.title}`)
  if (plan.subject) lines.push(`学科：${plan.subject}`)
  if (plan.grade_level) lines.push(`学段：${plan.grade_level}`)
  if (plan.duration) lines.push(`课时：${plan.duration}`)
  if (plan.teaching_goals?.length) lines.push(`教学目标：${plan.teaching_goals.join('；')}`)
  if (plan.teaching_focus) lines.push(`教学重点：${plan.teaching_focus}`)
  if (plan.teaching_difficulty) lines.push(`教学难点：${plan.teaching_difficulty}`)
  if (plan.homework?.length) lines.push(`课后作业：${plan.homework.join('；')}`)
  return lines.join('\n\n') || '当前没有可展示的教案摘要信息。'
})

// ── Methods ──

const kindLabel = (kind) => {
  const labels = { ppt: 'PPT', word: 'Word', game: '游戏' }
  return labels[kind] || kind
}

const selectMode = (selectedMode) => {
  mode.value = selectedMode
  if (selectedMode === 'fast') {
    enableWebSearch.value = false
    enableAiImage.value = false
  } else {
    enableWebSearch.value = true
  }
}

const resetPreviewFlags = () => {
  previewLoading.value = { ppt: false, word: false, game: false }
  previewError.value = { ppt: '', word: '', game: '' }
  gameHtml.value = ''
}

const revokePreviewUrls = () => {
  if (pptPdfUrl.value) URL.revokeObjectURL(pptPdfUrl.value)
  pptPdfUrl.value = ''
  pptData.value = null
  wordData.value = null
}

const onPptRendered = () => console.log('PPT 渲染成功')
const onPptError = (e) => {
  console.error('PPT 渲染失败', e)
  previewError.value.ppt = '渲染时发生错误，可能是该幻灯片包含不支持的格式结构。'
  pptData.value = null
}

const onWordRendered = () => console.log('Word 渲染成功')
const onWordError = (e) => {
  console.error('Word 渲染失败', e)
  previewError.value.word = '渲染时发生错误。'
  wordData.value = null
}

const clearGeneratedResult = () => {
  courseware.value = {}
  coursewareFiles.value = []
  activeTab.value = 'ppt'
  resetPreviewFlags()
  revokePreviewUrls()
}

const chooseFirstTab = () => {
  if (filesByKind.value.ppt) activeTab.value = 'ppt'
  else if (filesByKind.value.word) activeTab.value = 'word'
  else if (filesByKind.value.game) activeTab.value = 'game'
}

const formatSlideContent = (content) => {
  if (!Array.isArray(content) || content.length === 0) return '暂无内容摘要。'
  return content.join('；')
}

const fetchIntent = async (sessionId) => {
  if (!sessionId) {
    intentData.value = null
    return
  }
  try {
    const response = await chatApi.getIntent(sessionId)
    intentData.value = response.data || null
  } catch (error) {
    console.warn('fetchIntent failed', error)
    intentData.value = null
  }
}

// ── 基于文件列表的预览加载 ──

let previewAbortController = null

const loadPptPreview = async (fileId, signal) => {
  previewLoading.value.ppt = true
  previewError.value.ppt = ''
  try {
    const response = await coursewareApi.previewFileBlob(fileId, { signal })
    if (signal?.aborted) return
    pptPdfUrl.value = URL.createObjectURL(response.data)
  } catch (error) {
    if (error?.name === 'CanceledError' || signal?.aborted) return
    console.error('loadPptPreview failed', error)
    previewError.value.ppt = 'PPT 文件已生成，但加载失败。'
  } finally {
    if (!signal?.aborted) previewLoading.value.ppt = false
  }
}

const loadWordPreview = async (fileId, signal) => {
  previewLoading.value.word = true
  previewError.value.word = ''
  try {
    const response = await coursewareApi.previewFileBuffer(fileId, { signal })
    if (signal?.aborted) return
    wordData.value = response.data
  } catch (error) {
    if (error?.name === 'CanceledError' || signal?.aborted) return
    console.error('loadWordPreview failed', error)
    previewError.value.word = 'Word 文件已生成，但加载失败。'
  } finally {
    if (!signal?.aborted) previewLoading.value.word = false
  }
}

const loadGamePreview = async (fileId, signal) => {
  previewLoading.value.game = true
  previewError.value.game = ''
  try {
    const response = await coursewareApi.previewFile(fileId, { signal })
    if (signal?.aborted) return
    gameHtml.value = response.data?.html || ''
    if (!gameHtml.value) previewError.value.game = '没有获取到可嵌入的游戏 HTML。'
  } catch (error) {
    if (error?.name === 'CanceledError' || signal?.aborted) return
    console.error('loadGamePreview failed', error)
    previewError.value.game = '小游戏文件已生成，但嵌入预览加载失败。'
  } finally {
    if (!signal?.aborted) previewLoading.value.game = false
  }
}

const loadPreviewAssets = async () => {
  // 取消上一次未完成的请求，防止竞态
  if (previewAbortController) previewAbortController.abort()
  const controller = new AbortController()
  previewAbortController = controller
  const signal = controller.signal

  revokePreviewUrls()
  resetPreviewFlags()
  const tasks = []

  const pptFile = activePptFile.value
  const wordFile = activeWordFile.value
  const gameFile = (filesByKind.value.game || [])[0]

  if (pptFile) tasks.push(loadPptPreview(pptFile.id, signal))
  if (wordFile) tasks.push(loadWordPreview(wordFile.id, signal))
  if (gameFile) tasks.push(loadGamePreview(gameFile.id, signal))
  if (tasks.length) await Promise.allSettled(tasks)
}

const loadCourseware = async (coursewareId, options = {}) => {
  const { silent = false } = options
  if (!coursewareId) {
    clearGeneratedResult()
    return
  }

  hydratingCourseware.value = true
  try {
    const detail = await coursewareApi.get(coursewareId)
    courseware.value = detail.data || {}
    coursewareFiles.value = courseware.value.files || []
    if (courseware.value.session_id) {
       resolvedSessionId.value = courseware.value.session_id
       try {
         const vResp = await coursewareApi.getVersions(resolvedSessionId.value)
         versions.value = vResp.data || []
         if (!currentVersionId.value && versions.value.length > 0) {
           currentVersionId.value = sortedVersions.value[0].id
         } else if (currentVersionId.value && !versions.value.find(v => v.id === currentVersionId.value)) {
           currentVersionId.value = sortedVersions.value[0].id
         }
       } catch (ve) {
         console.warn("fetch versions failed", ve)
       }
    }
    chooseFirstTab()
    await loadPreviewAssets()
  } catch (error) {
    console.error('loadCourseware failed', error)
    clearGeneratedResult()
    if (!silent) ElMessage.error('加载课件预览失败，请稍后重试。')
  } finally {
    hydratingCourseware.value = false
  }
}

const initializePage = async () => {
  const previewId = routeCoursewareId.value
  const routeSessionId = typeof route.params.sessionId === 'string' ? route.params.sessionId : ''

  resolvedSessionId.value = routeSessionId || ''

  if (previewId) {
    await loadCourseware(previewId, { silent: true })
    await fetchIntent(currentSessionId.value)
    return
  }

  clearGeneratedResult()
  await fetchIntent(routeSessionId)

  if (routeSessionId) {
    try {
      const dbResp = await coursewareApi.getBySessionId(routeSessionId)
      if (dbResp.data && dbResp.data.id) {
        await loadCourseware(dbResp.data.id, { silent: true })
      }
    } catch (e) {
      if (e.response?.status !== 404) {
        console.warn('Failed to check existing courseware', e)
      }
    }
  }
}

const startGenerate = async () => {
  if (!canGenerate.value) return
  generating.value = true
  clearGeneratedResult()

  try {
    const response = await coursewareApi.generate({
      session_id: currentSessionId.value,
      generate_ppt: generatePpt.value,
      generate_word: generateWord.value,
      generate_game: generateGame.value,
      game_type: gameType.value,
      mode: mode.value,
      enable_web_search: enableWebSearch.value,
      enable_ai_image: enableAiImage.value,
    })

    const generatedId = response.data?.id
    if (!generatedId) {
      ElMessage.warning('生成接口没有返回课件 ID。')
      return
    }

    await loadCourseware(generatedId)
    ElMessage.success('课件生成完成，预览已更新。')
  } catch (error) {
    console.error('startGenerate failed', error)
    ElMessage.error('课件生成失败，请检查后端服务后重试。')
  } finally {
    generating.value = false
  }
}

const submitEdit = async () => {
  if (!editPrompt.value.trim() || editing.value) return
  editing.value = true
  
  try {
    await coursewareApi.edit({
      session_id: currentSessionId.value,
      courseware_id: courseware.value.id,
      target_version_id: currentVersionId.value,
      target_kind: activeTab.value,
      modification: editPrompt.value.trim()
    })
    
    ElMessage.success('局部补丁已应用，正在重载预览...')
    editPrompt.value = ''
    
    // 清除选择，会自动选择最新版
    currentVersionId.value = ''
    await loadCourseware(courseware.value.id, { silent: true })
  } catch (error) {
    console.error('submitEdit failed', error)
    ElMessage.error(error.response?.data?.detail || '对话修改失败，请重试。')
  } finally {
    editing.value = false
  }
}

const downloadByFileId = async (fileId) => {
  try {
    const response = await coursewareApi.downloadFileBlob(fileId)
    const blob = response.data
    const disposition = response.headers['content-disposition'] || ''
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
  } catch (error) {
    console.error('下载失败', error)
    ElMessage.error('文件下载失败，请重试。')
  }
}

const downloadFirstOfKind = (kind) => {
  let file = null
  if (kind === 'ppt') file = activePptFile.value
  else if (kind === 'word') file = activeWordFile.value
  else file = (filesByKind.value[kind] || [])[0]
  
  if (file) downloadByFileId(file.id)
}

const goBack = () => {
  if (currentSessionId.value) {
    router.push({ name: 'ChatSession', params: { sessionId: currentSessionId.value } })
    return
  }
  router.push({ name: 'Chat' })
}

const togglePreviewExpanded = () => {
  previewExpanded.value = !previewExpanded.value
}

const onVersionChange = () => {
  if (activeTab.value === 'ppt' || activeTab.value === 'word') {
    loadPreviewAssets()
  }
}

watch(
  () => [route.params.sessionId, route.params.coursewareId, route.query.coursewareId],
  () => {
    initializePage()
  },
  { immediate: true }
)

onUnmounted(() => {
  if (previewAbortController) previewAbortController.abort()
  revokePreviewUrls()
})
</script>

<style scoped>
/* Base Page Style */
.generate-page {
  min-height: 100vh;
  padding: 24px 32px;
  background-color: var(--bg-body, #faf9f6);
  background-image: radial-gradient(circle at top left, rgba(197, 61, 67, 0.03), transparent 40%),
                    radial-gradient(circle at bottom right, rgba(91, 140, 90, 0.04), transparent 50%);
}

/* Layout */
.layout {
  display: grid;
  grid-template-columns: 340px 1fr;
  gap: 20px;
  max-width: 1440px;
  margin: 0 auto;
  align-items: stretch;
}

.layout.expanded {
  grid-template-columns: minmax(0, 1fr);
  max-width: none;
}

/* Glass Panels */
.panel {
  height: calc(100vh - 48px);
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  border: 1px solid rgba(255, 255, 255, 0.6);
  border-radius: 20px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.04), 0 2px 8px rgba(0, 0, 0, 0.02);
  display: flex;
  flex-direction: column;
  transition: all 0.3s ease;
}

.preview-panel {
  padding: 24px;
  min-height: 0;
  overflow: hidden;
}

.layout.expanded .preview-panel {
  width: 100%;
  height: calc(100vh - 48px);
}

/* Control panel – no scroll, content fits */
.control-panel {
  overflow: hidden;
  padding: 0;
  background: linear-gradient(165deg, rgba(255,255,255,0.92) 0%, rgba(252,248,243,0.95) 100%);
  border: 1px solid rgba(197, 61, 67, 0.08);
}

/* ───── Control Panel Internal Layout ───── */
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
  text-transform: none;
}
.sec-badge {
  display: inline-flex;
  justify-content: center;
  align-items: center;
  width: 20px;
  height: 20px;
  border-radius: 6px;
  background: linear-gradient(135deg, #d35054, #ac373b);
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
  box-shadow: 0 2px 6px rgba(197,61,67,0.25);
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

/* ───── Preview Panel Header ───── */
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

/* Inline header tabs */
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

/* Tab content area */
.tab-content-area {
  flex: 1;
  min-height: 0;
  overflow: hidden;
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

/* Tags & Badges */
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

/* Buttons & Selectable Cards */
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

/* Forms & Toggles */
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

/* Right Panel states */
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

.preview-panel > .tags {
  display: none;
}

/* Previews container */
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

.layout.expanded .preview-shell {
  min-height: calc(100vh - 210px);
}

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

/* Outline fallback styling */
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

/* Game Preview */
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

/* Responsive */
@media (max-width: 1200px) {
  .generate-page {
    padding: 16px;
  }
  .layout {
    grid-template-columns: 300px 1fr;
    gap: 16px;
  }
}

@media (max-width: 992px) {
  .layout {
    grid-template-columns: 1fr;
  }
  .layout.expanded {
    grid-template-columns: 1fr;
  }
  .panel {
    height: auto;
    min-height: auto;
  }
  .preview-panel,
  .layout.expanded .preview-panel {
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
  .generate-page {
    padding: 12px;
  }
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
  .expand-btn {
    width: 100%;
  }
  .preview-header {
    flex-wrap: wrap;
  }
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
</style>
