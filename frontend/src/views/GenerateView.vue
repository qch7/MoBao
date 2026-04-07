<template>
  <div class="generate-page">
    <section class="layout" :class="{ expanded: previewExpanded }">
      <GenerateControlPanel
        ref="controlPanelRef"
        :intent-tags="intentTags"
        :courseware-id="courseware.id || ''"
        :active-tab="activeTab"
        :generating="generating"
        :editing="editing"
        :can-generate="canGenerate"
        :current-session-id="currentSessionId"
        :downloadable-files="downloadableFiles"
        :preview-expanded="previewExpanded"
        @go-back="goBack"
        @generate="startGenerate"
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
        :sorted-versions="sortedVersions"
        :active-tab="activeTab"
        :current-version-id="currentVersionId"
        :ppt-pdf-url="pptPdfUrl"
        :ppt-data="pptData"
        :word-data="wordData"
        :game-html="gameHtml"
        :preview-loading="previewLoading"
        :preview-error="previewError"
        :ppt-outline-slides="pptOutlineSlides"
        :lesson-plan-fallback-text="lessonPlanFallbackText"
        @toggle-expand="togglePreviewExpanded"
        @version-change="onVersionChange"
        @tab-change="(tab) => activeTab = tab"
        @download-kind="downloadFirstOfKind"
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

const route = useRoute()
const router = useRouter()

const controlPanelRef = ref(null)
const generating = ref(false)
const hydratingCourseware = ref(false)
const previewExpanded = ref(false)
const editing = ref(false)

const intentData = ref(null)
const courseware = ref({})
const coursewareFiles = ref([])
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
  const params = controlPanelRef.value?.getGenerateParams?.() || {}
  const hasContent = params.generate_ppt || params.generate_word || params.generate_game
  return Boolean(currentSessionId.value) && !generating.value && hasContent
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

const filesByKind = computed(() => {
  const map = {}
  for (const f of coursewareFiles.value) {
    if (!map[f.kind]) map[f.kind] = []
    map[f.kind].push(f)
  }
  return map
})

const activePptFile = computed(() => {
  const pptFiles = filesByKind.value.ppt || []
  if (!currentVersionId.value) return pptFiles[0]
  const v = versions.value.find(v => v.id === currentVersionId.value)
  if (!v || !v.ppt_file_id) return pptFiles[0]
  return pptFiles.find(f => f.id === v.ppt_file_id) || pptFiles[0]
})

const activeWordFile = computed(() => {
  const wordFiles = filesByKind.value.word || []
  if (!currentVersionId.value) return wordFiles[0]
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
        if (v.word_file_id && v.word_file_id !== parent.word_file_id) target = 'Word'
        else if (v.ppt_file_id && v.ppt_file_id !== parent.ppt_file_id) target = 'PPT'
      }
    }
    return { ...v, target_kind_label: target }
  })
})

const sortedVersions = computed(() => {
  return [...augmentedVersions.value].sort((a, b) => b.version_num - a.version_num)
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
  const gameFile = (filesByKind.value.game || [])[0]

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
    intentData.value = response.data || null
  } catch (error) {
    intentData.value = null
  }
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
        // fetch versions failed — non-critical
      }
    }
    chooseFirstTab()
    await loadPreviewAssets()
  } catch (error) {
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
        // Failed to check existing courseware — non-critical
      }
    }
  }
}

// ── Actions ──

const startGenerate = async () => {
  if (!canGenerate.value) return
  generating.value = true
  clearGeneratedResult()

  try {
    const params = controlPanelRef.value?.getGenerateParams?.() || {}
    const response = await coursewareApi.generate({
      session_id: currentSessionId.value,
      ...params,
    })

    const generatedId = response.data?.id
    if (!generatedId) {
      ElMessage.warning('生成接口没有返回课件 ID。')
      return
    }

    await loadCourseware(generatedId)
    ElMessage.success('课件生成完成，预览已更新。')
  } catch (error) {
    ElMessage.error('课件生成失败，请检查后端服务后重试。')
  } finally {
    generating.value = false
  }
}

const submitEdit = async (modification) => {
  if (!modification || editing.value) return
  editing.value = true

  try {
    await coursewareApi.edit({
      session_id: currentSessionId.value,
      courseware_id: courseware.value.id,
      target_version_id: currentVersionId.value,
      target_kind: activeTab.value,
      modification,
    })

    ElMessage.success('局部补丁已应用，正在重载预览...')
    controlPanelRef.value?.clearEditPrompt?.()
    currentVersionId.value = ''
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

const onVersionChange = (versionId) => {
  currentVersionId.value = versionId
  if (activeTab.value === 'ppt' || activeTab.value === 'word') {
    loadPreviewAssets()
  }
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
  padding: 24px 32px;
  background-color: var(--bg-body, #faf9f6);
  background-image: radial-gradient(circle at top left, rgba(197, 61, 67, 0.03), transparent 40%),
                    radial-gradient(circle at bottom right, rgba(91, 140, 90, 0.04), transparent 50%);
}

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

.layout.expanded .preview-panel {
  width: 100%;
  height: calc(100vh - 48px);
}

.layout.expanded .preview-shell {
  min-height: calc(100vh - 210px);
}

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
}

@media (max-width: 768px) {
  .generate-page {
    padding: 12px;
  }
}
</style>
