/**
 * 认证状态管理 (Pinia Store)
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '../api'
import { storage, STORAGE_KEYS } from '../utils/storage'

export const useAuthStore = defineStore('auth', () => {
    const token = ref(storage.get(STORAGE_KEYS.TOKEN) || '')
    const user = ref(storage.get(STORAGE_KEYS.USER))

    const isLoggedIn = computed(() => !!token.value)

    async function login(username, password) {
        const res = await authApi.login({ username, password })
        const data = res.data
        token.value = data.access_token
        user.value = data.user
        storage.set(STORAGE_KEYS.TOKEN, data.access_token)
        storage.set(STORAGE_KEYS.USER, data.user)
        return data
    }

    async function register(username, password, displayName) {
        const res = await authApi.register({
            username,
            password,
            display_name: displayName || username,
        })
        const data = res.data
        token.value = data.access_token
        user.value = data.user
        storage.set(STORAGE_KEYS.TOKEN, data.access_token)
        storage.set(STORAGE_KEYS.USER, data.user)
        return data
    }

    function logout() {
        token.value = ''
        user.value = null
        storage.remove(STORAGE_KEYS.TOKEN)
        storage.remove(STORAGE_KEYS.USER)
    }

    async function fetchMe() {
        try {
            const res = await authApi.me()
            user.value = res.data
            storage.set(STORAGE_KEYS.USER, res.data)
        } catch {
            logout()
        }
    }

    return { token, user, isLoggedIn, login, register, logout, fetchMe }
})
