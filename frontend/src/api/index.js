import axios from 'axios'
import router from '../router'

const api = axios.create({
    baseURL: '/api',
    timeout: 120000,
    headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：自动附加 Authorization 头
api.interceptors.request.use((config) => {
    const token = localStorage.getItem('token')
    if (token) {
        config.headers.Authorization = `Bearer ${token}`
    }
    return config
})

// 响应拦截器：401 自动跳转登录
api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem('token')
            localStorage.removeItem('user')
            if (router.currentRoute.value.name !== 'Login') {
                router.push({ name: 'Login' })
            }
        }
        return Promise.reject(error)
    }
)

// 认证 API
export const authApi = {
    register: (data) => api.post('/auth/register', data),
    login: (data) => api.post('/auth/login', data),
    me: () => api.get('/auth/me'),
}

// 对话相关API
export const chatApi = {
    send: (data) => api.post('/agent/chat/send', data),
    getSessions: () => api.get('/agent/chat/sessions'),
    getSession: (id) => api.get(`/agent/chat/sessions/${id}`),
    getIntent: (id) => api.get(`/chat/sessions/${id}/intent`),
    updateSession: (id, data) => api.patch(`/agent/chat/sessions/${id}`, data),
    deleteSession: (id) => api.delete(`/agent/chat/sessions/${id}`),
    streamSend: async (data, onEvent) => {
  const token = localStorage.getItem('token')
  const response = await fetch('/api/agent/chat/send', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(data),
  })

  const reader = response.body.getReader()
  const decoder = new TextDecoder()

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    const chunk = decoder.decode(value, { stream: true })
    const items = chunk.match(/\{[\s\S]*?\}/g) || []

    for (const item of items) {
      try {
        const json = JSON.parse(item)
        onEvent({ data: json })
      } catch (e) {}
    }
  }
},    
}

// 工作台相关API
export const workspaceApi = {
    recent: () => api.get('/workspace/recent'),
    getSession: (id) => api.get(`/workspace/sessions/${id}`),
    getFiles: (sessionId) => api.get(`/workspace/files/${sessionId}`),
}

// 文件相关API
export const fileApi = {
    upload: (formData, config = {}) => api.post('/files/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
        ...config,
    }),
    getBatch: (ids = []) => api.get('/files/batch', {
        params: { ids: Array.isArray(ids) ? ids.join(',') : String(ids || '') },
    }),
    getInfo: (id) => api.get(`/files/${id}`),
    getContent: (id) => api.get(`/files/${id}/content`),
}

// 课件相关API
export const coursewareApi = {
    generate: (data) => api.post('/courseware/generate', data, { timeout: 300000 }),
    get: (id) => api.get(`/courseware/${id}`),
    getBySessionId: (sessionId) => api.get(`/courseware/session/${sessionId}`),
    modify: (data) => api.post('/courseware/modify', data, { timeout: 300000 }),
    downloadPpt: (id) => `/api/courseware/${id}/download/ppt`,
    downloadWord: (id) => `/api/courseware/${id}/download/word`,
    downloadGame: (id) => `/api/courseware/${id}/download/game`,
    previewGame: (id) => api.get(`/courseware/${id}/preview/game`),
    // 预览用：获取文件 Buffer 供 vue-office 渲染
    previewPptBlob: (id) => api.get(`/courseware/${id}/download/ppt`, { responseType: 'arraybuffer' }),
    previewWordBlob: (id) => api.get(`/courseware/${id}/download/word`, { responseType: 'arraybuffer' }),
}

// 知识库相关API
export const knowledgeApi = {
    upload: (formData) => api.post('/knowledge/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
    }),
    search: (query, topK = 5) => api.get('/knowledge/search', { params: { query, top_k: topK } }),
    getStats: () => api.get('/knowledge/stats'),
    delete: (docId) => api.delete(`/knowledge/${docId}`),
}

// 个人中心相关API
export const profileApi = {
    getMe: () => api.get('/profile/me'),
    updateMe: (data) => api.put('/profile/me', data),
    getCards: () => api.get('/profile/cards'),
    createCard: (data) => api.post('/profile/cards', data),
    updateCard: (id, data) => api.put(`/profile/cards/${id}`, data),
    deleteCard: (id) => api.delete(`/profile/cards/${id}`),
    setDefault: (id) => api.put(`/profile/cards/${id}/default`),
    // API Key 管理
    getApiKeys: () => api.get('/profile/api-keys'),
    createApiKey: (data) => api.post('/profile/api-keys', data),
    updateApiKey: (id, data) => api.put(`/profile/api-keys/${id}`, data),
    deleteApiKey: (id) => api.delete(`/profile/api-keys/${id}`),
    activateApiKey: (id) => api.put(`/profile/api-keys/${id}/activate`),
    uploadAvatar: (formData) => api.post('/profile/avatar', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    }),
}

export default api
