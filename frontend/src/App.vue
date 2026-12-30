<template>
  <div class="app-layout">
    <!-- Three.js 环境动画（内页背景） -->
    <ThreeAmbient v-if="!isLoginPage" />

    <!-- 侧边栏 · 书院导航 -->
    <SideBar
      v-if="!isLoginPage"
      :user="authStore.user"
      @logout="handleLogout"
    />

    <!-- 主内容区 -->
    <main class="main-content">
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>

  </div>
</template>
<script setup>
import { computed, defineAsyncComponent } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth'
import SideBar from './components/layout/SideBar.vue'
// three.js 只用于背景氛围，异步加载以免拖慢首屏
const ThreeAmbient = defineAsyncComponent(() => import('./components/ThreeAmbient.vue'))

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

// 路由尚未解析完成时也按登录页处理，避免未登录时侧边栏提前请求会话列表
const isLoginPage = computed(() => !route.name || route.name === 'Login')

const handleLogout = () => {
  authStore.logout()
  router.push({ name: 'Login' })
}


</script>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

.main-content {
  flex: 1;
  overflow-y: auto;
  background: var(--bg-body);
}
</style>