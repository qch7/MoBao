import { createRouter, createWebHistory } from 'vue-router'

const routes = [
    {
        path: '/login',
        name: 'Login',
        component: () => import('../views/LoginView.vue'),
        meta: { public: true },
    },
    {
        path: '/',
        name: 'Home',
        component: () => import('../views/HomeView.vue'),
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
        path: '/preview/:coursewareId',
        name: 'Preview',
        component: () => import('../views/PreviewView.vue'),
    },
    {
        path: '/knowledge',
        name: 'Knowledge',
        component: () => import('../views/KnowledgeView.vue'),
    },
]

const router = createRouter({
    history: createWebHistory(),
    routes,
})

// 路由守卫：未登录跳转登录页
router.beforeEach((to, from, next) => {
    const token = localStorage.getItem('token')
    if (!to.meta.public && !token) {
        next({ name: 'Login' })
    } else if (to.name === 'Login' && token) {
        next({ name: 'Home' })
    } else {
        next()
    }
})

export default router
