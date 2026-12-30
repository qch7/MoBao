import { computed, onUnmounted, ref } from 'vue'
import { coursewareApi } from '../api'

const isActive = (task) => ['queued', 'running'].includes(task?.status)

export function useGenerationTask(onFilesChanged) {
  const task = ref(null)
  const submitting = ref(false)
  const restoring = ref(false)
  const connectionError = ref('')
  const busy = computed(() => submitting.value || restoring.value || isActive(task.value))
  let timer = null
  let controller = null
  let revision = 0
  let fileSignature = ''

  const stop = () => {
    revision += 1
    clearTimeout(timer)
    controller?.abort()
    controller = null
    submitting.value = false
    restoring.value = false
  }

  const applyTask = (data, currentRevision) => {
    if (revision !== currentRevision) return
    clearTimeout(timer)
    task.value = data
    connectionError.value = ''
    const signature = Object.values(data?.steps || {}).flatMap(step => step.file_ids || []).sort().join(',')
    if (data && signature && signature !== fileSignature) {
      fileSignature = signature
      Promise.resolve(onFilesChanged(data)).catch(() => {
        if (revision === currentRevision) connectionError.value = '产物已保存，预览加载失败，可刷新页面重试。'
      })
    }
    if (isActive(data)) timer = setTimeout(() => poll(currentRevision), 2000)
  }

  const poll = async (currentRevision) => {
    if (revision !== currentRevision || !task.value) return
    controller = new AbortController()
    try {
      const response = await coursewareApi.getTask(task.value.id, controller.signal)
      applyTask(response.data, currentRevision)
    } catch (error) {
      if (revision !== currentRevision) return
      if ([401, 403, 404].includes(error.response?.status)) {
        connectionError.value = '任务暂时无法访问，请检查登录状态或重新打开会话。'
        task.value = null
        return
      }
      connectionError.value = '进度连接中断，正在自动重连，任务仍在后台执行。'
      timer = setTimeout(() => poll(currentRevision), 4000)
    }
  }

  const restore = async (sessionId) => {
    stop()
    task.value = null
    connectionError.value = ''
    fileSignature = ''
    if (!sessionId) return
    const currentRevision = revision
    restoring.value = true
    let retryScheduled = false
    controller = new AbortController()
    try {
      const response = await coursewareApi.latestTask(sessionId, controller.signal)
      applyTask(response.data, currentRevision)
    } catch (error) {
      if (revision !== currentRevision) return
      if ([401, 403, 404].includes(error.response?.status)) {
        connectionError.value = '任务暂时无法访问，请检查登录状态或重新打开会话。'
        return
      }
      connectionError.value = '任务状态连接中断，正在自动恢复连接。'
      timer = setTimeout(() => {
        if (revision === currentRevision) restore(sessionId)
      }, 4000)
      retryScheduled = true
    } finally {
      if (revision === currentRevision && !retryScheduled) restoring.value = false
    }
  }

  const submitWith = async (create, request) => {
    if (busy.value) return
    const currentRevision = revision
    clearTimeout(timer)
    submitting.value = true
    try {
      const response = await create(request, crypto.randomUUID())
      if (revision !== currentRevision) return
      fileSignature = ''
      applyTask(response.data, currentRevision)
    } catch (error) {
      // 响应丢失时从服务端恢复已提交任务，避免再次生成已接收的请求。
      if (revision === currentRevision) await restore(request.session_id)
      throw error
    } finally {
      if (revision === currentRevision) submitting.value = false
    }
  }

  const submit = (request) => submitWith(coursewareApi.createTask, request)
  const submitEdit = (request) => submitWith(coursewareApi.createEditTask, request)

  const retry = async () => {
    if (busy.value || !task.value?.retryable) return
    const currentRevision = revision
    const sessionId = task.value.session_id
    submitting.value = true
    try {
      const response = await coursewareApi.retryTask(task.value.id)
      if (revision !== currentRevision) return
      fileSignature = ''
      applyTask(response.data, currentRevision)
    } catch (error) {
      if (revision === currentRevision) await restore(sessionId)
      throw error
    } finally {
      if (revision === currentRevision) submitting.value = false
    }
  }

  onUnmounted(stop)
  return { task, busy, connectionError, restore, submit, submitEdit, retry, stop }
}
