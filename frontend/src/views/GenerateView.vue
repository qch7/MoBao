<template>
  <div class="generate-page">
    <RuntimeStatus />
    <section class="layout" :class="{ expanded: previewExpanded }">
      <GenerateControlPanel
        ref="controlPanelRef"
        :intent-tags="intentTags"
        :courseware-id="courseware.id || ''"
        :active-tab="activeTab"
        :generating="generating"
        :generation-task="generationTask"
        :task-connection-error="taskConnectionError"
        :editing="editing"
        :can-generate="canGenerate"
        :current-session-id="currentSessionId"
        :downloadable-files="downloadableFiles"
        :preview-expanded="previewExpanded"
        @go-back="goBack"
        @generate="startGenerate"
        @retry="retryGeneration"
        @submit-edit="submitEdit"
        @download="downloadByFileId"
      />

      <GeneratePreview
        :courseware="courseware"
        :courseware-id="courseware.id || ''"
        :generating="generating"
        :hydrating-courseware="hydratingCourseware"
        :preview-expanded="previewExpanded"
        :status-text="statusText"
        :previewable-tabs="previewableTabs"
        :file-tree-nodes="activeTreeNodes"
        :active-tab="activeTab"
        :current-file-id="currentFileId"
        :file-assets="currentAssets"
        :ppt-pdf-url="pptPdfUrl"
        :ppt-data="pptData"
        :word-data="wordData"
        :game-html="gameHtml"
        :preview-loading="previewLoading"
        :preview-error="previewError"
        :ppt-outline-slides="pptOutlineSlides"
        :ppt-quality-warnings="pptQualityWarnings"
        :lesson-plan-fallback-text="lessonPlanFallbackText"
        @toggle-expand="togglePreviewExpanded"
        @file-select="onFileSelect"
        @file-branch="onFileBranch"
        @tab-change="onTabChange"
        @download-kind="downloadFirstOfKind"
        @download-asset="downloadByFileId"
        @ppt-error="onPptError"
        @word-error="onWordError"
      />
    </section>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { chatApi, coursewareApi } from '../api'
import GenerateControlPanel from '../components/generate/GenerateControlPanel.vue'
import GeneratePreview from '../components/generate/GeneratePreview.vue'
import RuntimeStatus from '../components/generate/RuntimeStatus.vue'
import { useGenerationTask } from '../composables/useGenerationTask'

const route = useRoute()
const router = useRouter()

const controlPanelRef = ref(null)
const {
  task: generationTask, busy: generating, connectionError: taskConnectionError,
  restore: restoreGenerationTask, submit: submitGenerationTask, retry: retryGenerationTask,
  stop: stopGenerationPolling,
} = useGenerationTask((task) => {
  if (task.session_id === currentSessionId.value) {
    return loadCourseware(task.courseware_id, { silent: true })
  }
})
const hydratingCourseware = ref(false)
const previewExpanded = ref(false)
const editing = ref(false)

const intentData = ref(null)
const courseware = ref({})
const coursewareFiles = ref([])
const fileTree = ref({ ppt: [], word: [], game: [] })
const currentFileId = ref('')
const currentAssets = ref([])
const activeTab = ref('ppt')
const resolvedSessionId = ref('')
let pageRevision = 0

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
  const params = controlPanelRef.value?.getGenerateParams?.() || {}
  const hasContent = params.generate_ppt || params.generate_word || params.generate_game
  return Boolean(currentSessionId.value) && !generating.value && !editing.value && hasContent
})

const statusText = computed(() => {
  if (generationTask.value) return generationTask.value.stage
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

const filesByKind = computed(() => {
  const map = {}
  for (const f of coursewareFiles.value) {
    if (!map[f.kind]) map[f.kind] = []
    map[f.kind].push(f)
  }
  return map
})

const activeTreeNodes = computed(() => {
  return fileTree.value[activeTab.value] || []
})

const activePptFile = computed(() => {
  const pptFiles = filesByKind.value.ppt || []
  if (currentFileId.value && activeTab.value === 'ppt') {
    return pptFiles.find(f => f.id === currentFileId.value) || pptFiles[0]
  }
  return pptFiles[0]
})

const activeWordFile = computed(() => {
  const wordFiles = filesByKind.value.word || []
  if (currentFileId.value && activeTab.value === 'word') {
    return wordFiles.find(f => f.id === currentFileId.value) || wordFiles[0]
  }
  return wordFiles[0]
})

const activeGameFile = computed(() => {
  const gameFiles = filesByKind.value.game || []
  if (currentFileId.value && activeTab.value === 'game') {
    return gameFiles.find(f => f.id === currentFileId.value) || gameFiles[0]
  }
  return gameFiles[0]
})

const downloadableFiles = computed(() => {
  const result = []
  if (activePptFile.value) result.push(activePptFile.value)
  if (activeWordFile.value) result.push(activeWordFile.value)
  if (activeGameFile.value) result.push(activeGameFile.value)
  return result
})

const previewableTabs = computed(() => {
  const tabs = []
  if (filesByKind.value.ppt) tabs.push({ name: 'ppt', label: 'PPT 预览' })
  if (filesByKind.value.word) tabs.push({ name: 'word', label: 'Word 预览' })
  if (filesByKind.value.game) tabs.push({ name: 'game', label: '小游戏预览' })
  return tabs
})

const pptQualityWarnings = computed(() => {
  const metadata = activePptFile.value?.metadata || {}
  const quality = metadata.quality
  const warnings = []
  if (metadata.fallback_from) warnings.push('原引擎生成未完成，已使用模板回退生成。' + (metadata.fallback_reason || ''))
  if (quality?.review?.status === 'failed') warnings.push('内容审查未通过，请核对课件后使用。')
  if (quality?.review?.status === 'skipped') warnings.push('内容审查已跳过，请人工核对课件内容。')
  if (quality?.layout_issue_count) warnings.push(`课件有 ${quality.layout_issue_count} 项布局检查提示，请核对预览。`)
  if (quality?.dropped_pages?.length) warnings.push(`有 ${quality.dropped_pages.length} 页构建失败，请核对课件完整性。`)
  return warnings
})

const pptOutlineSlides = computed(() => {
  return activePptFile.value?.metadata?.slides || []
})

const lessonPlanFallbackText = computed(() => {
  const plan = activeWordFile.value?.metadata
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

const onPptError = () => {
  previewError.value.ppt = '渲染时发生错误，可能是该幻灯片包含不支持的格式结构。'
  pptData.value = null
}

const onWordError = () => {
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

// ── Preview Loading ──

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
    previewError.value.game = '小游戏文件已生成，但嵌入预览加载失败。'
  } finally {
    if (!signal?.aborted) previewLoading.value.game = false
  }
}

const loadPreviewAssets = async () => {
  if (previewAbortController) previewAbortController.abort()
  const controller = new AbortController()
  previewAbortController = controller
  const signal = controller.signal

  revokePreviewUrls()
  resetPreviewFlags()
  const tasks = []

  const pptFile = activePptFile.value
  const wordFile = activeWordFile.value
  const gameFile = activeGameFile.value

  if (pptFile) tasks.push(loadPptPreview(pptFile.id, signal))
  if (wordFile) tasks.push(loadWordPreview(wordFile.id, signal))
  if (gameFile) tasks.push(loadGamePreview(gameFile.id, signal))
  if (tasks.length) await Promise.allSettled(tasks)
}

// ── Data Fetching ──

const fetchIntent = async (sessionId) => {
  if (!sessionId) {
    intentData.value = null
    return
  }
  try {
    const response = await chatApi.getIntent(sessionId)
    if (sessionId !== currentSessionId.value) return
    intentData.value = response.data || null
  } catch (error) {
    intentData.value = null
  }
}

const loadCourseware = async (coursewareId, options = {}) => {
  const { silent = false } = options
  const expectedRevision = pageRevision
  if (!coursewareId) {
    clearGeneratedResult()
    return
  }

  hydratingCourseware.value = true
  try {
    const detail = await coursewareApi.get(coursewareId)
    if (expectedRevision !== pageRevision) return
    courseware.value = detail.data || {}
    coursewareFiles.value = courseware.value.files || []
    chooseFirstTab()
    if (courseware.value.session_id) {
      resolvedSessionId.value = courseware.value.session_id
      await fetchFileTrees(resolvedSessionId.value)
    }
    await loadPreviewAssets()
  } catch (error) {
    if (expectedRevision !== pageRevision) return
    clearGeneratedResult()
    if (!silent) ElMessage.error('加载课件预览失败，请稍后重试。')
  } finally {
    if (expectedRevision === pageRevision) hydratingCourseware.value = false
  }
}

const initializePage = async () => {
  const expectedRevision = ++pageRevision
  stopGenerationPolling()
  const sessionIdAtStart = route.params.sessionId
  const previewId = routeCoursewareId.value
  const routeSessionId = typeof route.params.sessionId === 'string' ? route.params.sessionId : ''

  resolvedSessionId.value = routeSessionId || ''

  if (previewId) {
    await loadCourseware(previewId, { silent: true })
    if (expectedRevision !== pageRevision) return
    await fetchIntent(currentSessionId.value)
    if (route.params.sessionId === sessionIdAtStart) await restoreGenerationTask(currentSessionId.value)
    return
  }

  clearGeneratedResult()
  await fetchIntent(routeSessionId)
  if (expectedRevision !== pageRevision) return

  if (routeSessionId) {
    try {
      const dbResp = await coursewareApi.getBySessionId(routeSessionId)
      if (expectedRevision !== pageRevision) return
      if (dbResp.data && dbResp.data.id) {
        await loadCourseware(dbResp.data.id, { silent: true })
      }
    } catch (e) {
      if (e.response?.status !== 404) {
        // Failed to check existing courseware — non-critical
      }
    }
  }
  if (route.params.sessionId === sessionIdAtStart) await restoreGenerationTask(currentSessionId.value)
}

// ── Actions ──

const startGenerate = async () => {
  if (!canGenerate.value) return

  try {
    const params = controlPanelRef.value?.getGenerateParams?.() || {}
    await submitGenerationTask({
      session_id: currentSessionId.value,
      ...params,
    })
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '提交结果暂时无法确认，正在恢复服务端任务状态。')
  }
}

const retryGeneration = async () => {
  try {
    await retryGenerationTask()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '重试提交失败，请稍后再试。')
  }
}

const submitEdit = async (modification) => {
  if (!modification || editing.value || generating.value) return
  editing.value = true

  try {
    await coursewareApi.edit({
      session_id: currentSessionId.value,
      courseware_id: courseware.value.id,
      target_file_id: currentFileId.value || undefined,
      target_kind: activeTab.value,
      modification,
    })

    ElMessage.success('局部补丁已应用，正在重载预览...')
    controlPanelRef.value?.clearEditPrompt?.()
    await loadCourseware(courseware.value.id, { silent: true })
  } catch (error) {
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
    ElMessage.error('文件下载失败，请重试。')
  }
}

const downloadFirstOfKind = (kind) => {
  let file = null
  if (kind === 'ppt') file = activePptFile.value
  else if (kind === 'word') file = activeWordFile.value
  else if (kind === 'game') file = activeGameFile.value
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

const fetchFileTrees = async (sessionId) => {
  const kinds = ['ppt', 'word', 'game']
  const results = await Promise.allSettled(
    kinds.map(k => coursewareApi.getFileTree(sessionId, k))
  )
  for (let i = 0; i < kinds.length; i++) {
    fileTree.value[kinds[i]] = results[i].status === 'fulfilled' ? (results[i].value.data || []) : []
  }
  // Auto-select the latest node for the active tab
  const activeNodes = fileTree.value[activeTab.value] || []
  if (activeNodes.length > 0) {
    const latest = activeNodes[activeNodes.length - 1]
    currentFileId.value = latest.id
    await fetchAssets(latest.id)
  }
}

const fetchAssets = async (fileId) => {
  if (!fileId) { currentAssets.value = []; return }
  try {
    const resp = await coursewareApi.getFileAssets(fileId)
    currentAssets.value = resp.data || []
  } catch {
    currentAssets.value = []
  }
}

const onFileSelect = async (fileId) => {
  currentFileId.value = fileId
  await fetchAssets(fileId)
  loadPreviewAssets()
}

const onFileBranch = (fileId) => {
  // Pre-select this node so the edit targets it
  currentFileId.value = fileId
  controlPanelRef.value?.focusEditPrompt?.()
}

const onTabChange = async (tab) => {
  activeTab.value = tab
  // Auto-select the latest node for the new tab
  const nodes = fileTree.value[tab] || []
  if (nodes.length > 0) {
    const latest = nodes[nodes.length - 1]
    currentFileId.value = latest.id
    await fetchAssets(latest.id)
  } else {
    currentFileId.value = ''
    currentAssets.value = []
  }
  loadPreviewAssets()
}

// ── Lifecycle ──

watch(
  () => [route.params.sessionId, route.params.coursewareId, route.query.coursewareId],
  () => { initializePage() },
  { immediate: true }
)

onUnmounted(() => {
  if (previewAbortController) previewAbortController.abort()
  revokePreviewUrls()
})
</script>

<style scoped>
.generate-page {
  min-height: 100vh;
  padding: 20px 28px;
}

.layout {
  display: grid;
  grid-template-columns: 360px 1fr;
  gap: 20px;
  max-width: 1500px;
  margin: 0 auto;
  align-items: stretch;
}

.layout.expanded {
  grid-template-columns: minmax(0, 1fr);
  max-width: none;
}

.panel {
  height: calc(100vh - 40px);
  background: var(--bg-card, rgba(255, 252, 245, 0.85));
  backdrop-filter: blur(var(--blur-glass, 12px));
  -webkit-backdrop-filter: blur(var(--blur-glass, 12px));
  border: 1px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: var(--radius-lg, 16px);
  box-shadow: var(--shadow-md, 0 4px 20px rgba(44,44,44,0.08));
  display: flex;
  flex-direction: column;
  transition: var(--transition-normal, all 0.3s ease);
}

.layout.expanded .preview-panel {
  width: 100%;
  height: calc(100vh - 40px);
}

.layout.expanded .preview-shell {
  min-height: calc(100vh - 200px);
}

@media (max-width: 1200px) {
  .generate-page {
    padding: 16px;
  }
  .layout {
    grid-template-columns: 320px 1fr;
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
}

@media (max-width: 768px) {
  .generate-page {
    padding: 12px;
  }
}
</style>
