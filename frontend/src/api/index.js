import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'
import { storage, STORAGE_KEYS } from '../utils/storage'

const api = axios.create({
    baseURL: '/api',
    timeout: 120000,
    headers: { 'Content-Type': 'application/json' },
})

// 请求拦截器：自动附加 Authorization 头
api.interceptors.request.use((config) => {
    const token = storage.get(STORAGE_KEYS.TOKEN)
    if (token) {
        config.headers.Authorization = `Bearer ${token}`
    }
    return config
})

// 响应拦截器：统一错误处理
api.interceptors.response.use(
    (response) => response,
    (error) => {
        // 请求取消 — 静默处理
        if (axios.isCancel(error) || error?.name === 'CanceledError') {
            return Promise.reject(error)
        }

        const status = error.response?.status

        if (status === 401) {
            storage.remove(STORAGE_KEYS.TOKEN)
            storage.remove(STORAGE_KEYS.USER)
            if (router.currentRoute.value.name !== 'Login') {
                router.push({ name: 'Login' })
            }
        } else if (status === 403) {
            ElMessage.error('权限不足，请联系管理员')
        } else if (status >= 500) {
            ElMessage.error('服务器开小差了，请稍后重试')
        } else if (!error.response && error.message?.includes('timeout')) {
            ElMessage.error('请求超时，请检查网络连接')
        }

        return Promise.reject(error)
    }
)

// 认证 API
export const systemApi = {
    status: () => api.get('/health'),
}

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
}

// 工作台相关API
export const workspaceApi = {
    recent: () => api.get('/workspace/recent'),
    getSession: (id) => api.get(`/workspace/sessions/${id}`),
    getFiles: (sessionId) => api.get(`/workspace/files/${sessionId}`),
    getSessions: (params = {}) => api.get('/workspace/sessions', { params }),
    getSessionFiles: (sessionId) => api.get(`/workspace/sessions/${sessionId}/files`),
    getStats: () => api.get('/workspace/stats'),
    searchFiles: (params = {}) => api.get('/workspace/files/search', { params }),
    getActivity: (limit = 10) => api.get('/workspace/activity', { params: { limit } }),
    batchDownload: (files) => api.post('/workspace/files/batch-download', { files }, { responseType: 'blob' }),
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

// 课件生成：PPT（Agent 引擎默认最长 15 分钟，Codex 引擎最长 20 分钟）+ 教案 + 游戏串行生成，超时要留足
const GENERATION_TIMEOUT_MS = 45 * 60 * 1000

// 课件相关API
export const coursewareApi = {
    createTask: (data, requestId) => api.post('/courseware/tasks', data, {
        headers: { 'Idempotency-Key': requestId },
    }),
    getTask: (id, signal) => api.get(`/courseware/tasks/${id}`, { signal }),
    latestTask: (sessionId, signal) => api.get('/courseware/tasks/latest', {
        params: { session_id: sessionId }, signal,
    }),
    retryTask: (id) => api.post(`/courseware/tasks/${id}/retry`),
    generate: (data) => api.post('/courseware/generate', data, { timeout: GENERATION_TIMEOUT_MS }),
    get: (id) => api.get(`/courseware/${id}`),
    getBySessionId: (sessionId) => api.get(`/courseware/session/${sessionId}`),
    modify: (data) => api.post('/courseware/modify', data, { timeout: GENERATION_TIMEOUT_MS }),
    edit: (data) => api.post('/courseware/edit', data, { timeout: GENERATION_TIMEOUT_MS }),
    // 版本树 & 副产物
    getFileTree: (sessionId, kind) => api.get(`/courseware/session/${sessionId}/files/tree`, { params: { kind } }),
    getFileAssets: (fileId) => api.get(`/courseware/files/${fileId}/assets`),
    listFiles: (coursewareId) => api.get(`/courseware/${coursewareId}/files`),
    // 新：通用文件下载 / 预览
    downloadFileBlob: (fileId) => api.get(`/courseware/files/${fileId}/download`, { responseType: 'blob' }),
    previewFile: (fileId, extraConfig = {}) => api.get(`/courseware/files/${fileId}/preview`, { ...extraConfig }),
    previewFileBlob: (fileId, extraConfig = {}) => api.get(`/courseware/files/${fileId}/preview`, { responseType: 'blob', ...extraConfig }),
    previewFileBuffer: (fileId, extraConfig = {}) => api.get(`/courseware/files/${fileId}/download`, { responseType: 'arraybuffer', ...extraConfig }),
    // 兼容旧接口（同样走 axios blob 确保鉴权）
    downloadPpt: (id) => api.get(`/courseware/${id}/download/ppt`, { responseType: 'blob' }),
    downloadWord: (id) => api.get(`/courseware/${id}/download/word`, { responseType: 'blob' }),
    downloadGame: (id) => api.get(`/courseware/${id}/download/game`, { responseType: 'blob' }),
    previewGame: (id) => api.get(`/courseware/${id}/preview/game`),
    previewPptPdfBlob: (id) => api.get(`/courseware/${id}/preview/ppt-pdf`, { responseType: 'blob' }),
    previewPptBlob: (id) => api.get(`/courseware/${id}/download/ppt`, { responseType: 'arraybuffer' }),
    previewWordBlob: (id) => api.get(`/courseware/${id}/download/word`, { responseType: 'arraybuffer' }),
}

// 知识库相关API
export const knowledgeApi = {
    // 系统知识库
    uploadSystem: (formData) => api.post('/knowledge/system/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
    }),
    getSystemDocuments: () => api.get('/knowledge/system/documents'),
    deleteSystemDocument: (docId) => api.delete(`/knowledge/system/${docId}`),

    // 个人知识库
    createLibrary: (formData) => api.post('/knowledge/personal/libraries', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    }),
    getLibraries: () => api.get('/knowledge/personal/libraries'),
    updateLibrary: (libraryId, formData) => api.put(`/knowledge/personal/libraries/${libraryId}`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    }),
    deleteLibrary: (libraryId) => api.delete(`/knowledge/personal/libraries/${libraryId}`),
    uploadPersonalDocument: (libraryId, formData) => api.post(`/knowledge/personal/libraries/${libraryId}/documents`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
    }),
    getPersonalDocuments: (libraryId) => api.get(`/knowledge/personal/libraries/${libraryId}/documents`),
    deletePersonalDocument: (docId) => api.delete(`/knowledge/personal/documents/${docId}`),
    reindexSystem: (docId) => api.post(`/knowledge/system/${docId}/reindex`, null, { timeout: 300000 }),
    reindexPersonal: (docId) => api.post(`/knowledge/personal/documents/${docId}/reindex`, null, { timeout: 300000 }),

    // 分享
    generateShareCode: (libraryId) => api.post(`/knowledge/personal/libraries/${libraryId}/share`),
    revokeShareCode: (libraryId) => api.delete(`/knowledge/personal/libraries/${libraryId}/share`),
    previewSharedLibrary: (shareCode) => api.get(`/knowledge/personal/preview/${shareCode}`),
    importSharedLibrary: (shareCode, name = null) => {
        const formData = new FormData()
        if (name) formData.append('name', name)
        else formData.append('name', '')
        return api.post(`/knowledge/personal/import/${shareCode}`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
        })
    },

    // 搜索
    search: (query, params = {}) => api.get('/knowledge/search', {
        params: { query, ...params }
    }),

    // 统计
    getStats: () => api.get('/knowledge/stats'),

    // 兼容旧接口
    upload: (formData) => api.post('/knowledge/system/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300000,
    }),
    delete: (docId) => api.delete(`/knowledge/system/${docId}`),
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
    // PPT 生成引擎（engine 为 null 表示跟随系统默认）
    getPptEngine: () => api.get('/profile/ppt-engine'),
    setPptEngine: (engine) => api.put('/profile/ppt-engine', { engine }),
    uploadAvatar: (formData) => api.post('/profile/avatar', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    }),
}

export default api
