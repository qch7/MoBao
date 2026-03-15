<template>
  <div class="app-layout">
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

    <!-- 左下角用户信息
    <UserCorner v-if="!isLoginPage" :user="authStore.user" /> -->
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth'
import SideBar from './components/layout/SideBar.vue'
import UserCorner from './components/layout/UserCorner.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const isLoginPage = computed(() => route.name === 'Login')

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

/* ── 主内容区 ── */
.main-content {
  flex: 1;
  overflow-y: auto;
  background: var(--bg-body);
}
</style>
