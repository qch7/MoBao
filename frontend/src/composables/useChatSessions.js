import { ref } from 'vue'
import { chatApi } from '../api'

const sessions = ref([])
const loadingSessions = ref(false)

const formatSessionTime = (timestamp) => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  if (Number.isNaN(date.getTime())) return ''

  const now = new Date()
  const sameYear = date.getFullYear() === now.getFullYear()
  const sameDay = date.toDateString() === now.toDateString()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)

  const timeText = date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })

  if (sameDay) return `今天 ${timeText}`
  if (date.toDateString() === yesterday.toDateString()) return `昨天 ${timeText}`

  return date.toLocaleDateString('zh-CN', {
    ...(sameYear ? {} : { year: 'numeric' }),
    month: '2-digit',
    day: '2-digit',
  }).replace(/\//g, '-') + ` ${timeText}`
}

const normalizeSession = (session) => ({
  ...session,
  displayTime: formatSessionTime(session.updated_at || session.created_at),
})

const sortSessions = (list) => {
  list.sort((a, b) => {
    if (Boolean(a.is_pinned) !== Boolean(b.is_pinned)) {
      return a.is_pinned ? -1 : 1
    }

    const aTime = new Date(a.updated_at || a.created_at || 0).getTime()
    const bTime = new Date(b.updated_at || b.created_at || 0).getTime()
    return bTime - aTime
  })
}

const fetchSessions = async () => {
  loadingSessions.value = true
  try {
    const res = await chatApi.getSessions()
    const nextSessions = (res.data || []).map(normalizeSession)
    sortSessions(nextSessions)
    sessions.value = nextSessions
    return nextSessions
  } finally {
    loadingSessions.value = false
  }
}

const upsertSession = (session) => {
  if (!session?.id) return
  const nextSession = normalizeSession(session)
  const index = sessions.value.findIndex((item) => item.id === nextSession.id)

  if (index >= 0) {
    sessions.value[index] = {
      ...sessions.value[index],
      ...nextSession,
    }
  } else {
    sessions.value.unshift(nextSession)
  }

  sortSessions(sessions.value)
}

const removeSession = (sessionId) => {
  sessions.value = sessions.value.filter((session) => session.id !== sessionId)
}

export const useChatSessions = () => ({
  sessions,
  loadingSessions,
  fetchSessions,
  upsertSession,
  removeSession,
  formatSessionTime,
})
