/**
 * 认证状态管理 (Pinia Store)
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '../api'

export const useAuthStore = defineStore('auth', () => {
    const token = ref(localStorage.getItem('token') || '')
    const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))

    const isLoggedIn = computed(() => !!token.value)

    async function login(username, password) {
        const res = await authApi.login({ username, password })
        const data = res.data
        token.value = data.access_token
        user.value = data.user
        localStorage.setItem('token', data.access_token)
        localStorage.setItem('user', JSON.stringify(data.user))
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
        localStorage.setItem('token', data.access_token)
        localStorage.setItem('user', JSON.stringify(data.user))
        return data
    }

    function logout() {
        token.value = ''
        user.value = null
        localStorage.removeItem('token')
        localStorage.removeItem('user')
    }

    async function fetchMe() {
        try {
            const res = await authApi.me()
            user.value = res.data
            localStorage.setItem('user', JSON.stringify(res.data))
        } catch {
            logout()
        }
    }

    return { token, user, isLoggedIn, login, register, logout, fetchMe }
})
