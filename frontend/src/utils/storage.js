/**
 * 统一 localStorage 访问封装
 * 便于后续切换存储方式（如 sessionStorage、IndexedDB）
 */

const PREFIX = ''

export const storage = {
  get(key) {
    try {
      const raw = localStorage.getItem(PREFIX + key)
      if (raw === null) return null
      return JSON.parse(raw)
    } catch {
      return localStorage.getItem(PREFIX + key)
    }
  },

  set(key, value) {
    try {
      const serialized = typeof value === 'string' ? value : JSON.stringify(value)
      localStorage.setItem(PREFIX + key, serialized)
    } catch {
      // storage full or disabled
    }
  },

  remove(key) {
    localStorage.removeItem(PREFIX + key)
  },

  clear() {
    localStorage.clear()
  },
}

// 常用 key 常量
export const STORAGE_KEYS = {
  TOKEN: 'token',
  USER: 'user',
}
