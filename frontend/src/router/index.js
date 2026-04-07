import { createRouter, createWebHistory } from 'vue-router'
import { storage, STORAGE_KEYS } from '../utils/storage'

const routes = [
    {
        path: '/login',
        name: 'Login',
        component: () => import('../views/HomeView.vue'),
        meta: { public: true },
    },
    {
        path: '/',
        redirect: '/lobby',
    },
    {
        path: '/lobby',
        name: 'Lobby',
        component: () => import('../views/LobbyView.vue'),
    },
    {
        path: '/chat',
        name: 'Chat',
        component: () => import('../views/ChatView.vue'),
    },
    {
        path: '/chat/:sessionId',
        name: 'ChatSession',
        component: () => import('../views/ChatView.vue'),
    },
    {
        path: '/generate/:sessionId',
        name: 'Generate',
        component: () => import('../views/GenerateView.vue'),
    },
    {
        path: '/knowledge',
        name: 'Knowledge',
        component: () => import('../views/KnowledgeView.vue'),
    },
    {
        path: '/profile',
        name: 'Profile',
        component: () => import('../views/ProfileView.vue'),
    },
]

const router = createRouter({
    history: createWebHistory(),
    routes,
})

// 路由守卫：未登录跳转登录页
router.beforeEach((to, from, next) => {
    const token = storage.get(STORAGE_KEYS.TOKEN)
    if (!to.meta.public && !token) {
        next({ name: 'Login' })
    } else if (to.name === 'Login' && token) {
        next({ name: 'Chat' })
    } else {
        next()
    }
})

export default router
