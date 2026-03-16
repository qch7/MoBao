<template>
  <div class="app-layout">
    <!-- 侧边栏 · 书院导航 -->
    <aside class="sidebar" v-if="!isLoginPage">
      <div class="sidebar-header">
        <div class="logo">
          <div class="logo-seal">墨</div>
          <div class="logo-info">
            <span class="logo-text serif">墨韵书卷</span>
            <span class="logo-sub">AI教学智能体</span>
          </div>
        </div>
      </div>

      <nav class="sidebar-nav">
        <router-link to="/lobby" class="nav-item" active-class="active">
          <span class="nav-icon seal-mini">厅</span>
          <span class="nav-label">教辅大厅</span>
        </router-link>
        <router-link to="/chat" class="nav-item" active-class="active">
          <span class="nav-icon seal-mini">话</span>
          <span class="nav-label">墨宝对话</span>
        </router-link>
        <router-link to="/knowledge" class="nav-item" active-class="active">
          <span class="nav-icon seal-mini">阁</span>
          <span class="nav-label">藏书阁</span>
        </router-link>
        <router-link to="/profile" class="nav-item" active-class="active">
          <span class="nav-icon seal-mini">我</span>
          <span class="nav-label">个人中心</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-ornament"></div>
        <div v-if="authStore.user" class="user-info">
          <span class="user-name serif">{{ authStore.user.display_name || authStore.user.username }}</span>
          <button class="logout-btn" @click="handleLogout">退出</button>
        </div>
        <div class="version-info">壹 · 零 · 零</div>
      </div>
    </aside>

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
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth'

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

/* ── 侧边栏 · 竹简风 ── */
.sidebar {
  width: 230px;
  min-width: 230px;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  padding: 20px 14px;
  position: relative;
}

/* 侧边栏右侧的水墨渐变装饰 */
.sidebar::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 1px;
  background: linear-gradient(
    180deg,
    transparent 0%,
    var(--ink-faint) 20%,
    var(--cinnabar) 50%,
    var(--ink-faint) 80%,
    transparent 100%
  );
  opacity: 0.3;
}

.sidebar-header {
  padding: 8px 8px 28px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 12px;
}

/* 印章风 logo */
.logo-seal {
  width: 42px;
  height: 42px;
  border: 2.5px solid var(--cinnabar);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 20px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  transition: var(--transition);
  position: relative;
}

.logo-seal::before {
  content: '';
  position: absolute;
  inset: 2px;
  border: 1px solid var(--cinnabar);
  border-radius: 3px;
  opacity: 0.3;
}

.logo:hover .logo-seal {
  transform: rotate(0deg) scale(1.05);
}

.logo-info {
  display: flex;
  flex-direction: column;
}

.logo-text {
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-black);
  letter-spacing: 2px;
  line-height: 1.2;
}

.logo-sub {
  font-size: 11px;
  color: var(--text-muted);
  letter-spacing: 1px;
  margin-top: 2px;
}

/* ── 导航 ── */
.sidebar-nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 16px;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 14px;
  font-weight: 400;
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.nav-icon {
  font-size: 18px;
  flex-shrink: 0;
}

.nav-icon.seal-mini {
  width: 22px;
  height: 22px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 11px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
}

.nav-item.active .seal-mini {
  background: var(--cinnabar);
  color: #fff;
}

.nav-label {
  letter-spacing: 1px;
}

/* 毛笔横扫 hover 效果 */
.nav-item::after {
  content: '';
  position: absolute;
  bottom: 4px;
  left: 16px;
  right: 16px;
  height: 2px;
  background: linear-gradient(90deg, var(--cinnabar), transparent);
  transform: scaleX(0);
  transform-origin: left;
  transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1);
  border-radius: 2px;
}

.nav-item:hover {
  color: var(--ink-black);
  background: rgba(197, 61, 67, 0.04);
}

.nav-item:hover::after {
  transform: scaleX(1);
}

.nav-item.active {
  color: var(--cinnabar);
  background: var(--cinnabar-glow);
  font-weight: 700;
}

.nav-item.active::after {
  transform: scaleX(1);
  background: linear-gradient(90deg, var(--cinnabar), var(--cinnabar-light));
}

/* ── 底部 ── */
.sidebar-footer {
  padding: 14px 8px 0;
}

.sidebar-ornament {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin-bottom: 12px;
}

.version-info {
  font-family: var(--font-display);
  font-size: 12px;
  color: var(--text-muted);
  text-align: center;
  letter-spacing: 4px;
}

.user-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  padding: 0 4px;
}

.user-name {
  font-size: 13px;
  color: var(--ink-black);
  font-weight: 700;
  letter-spacing: 1px;
}

.logout-btn {
  border: 1px solid var(--border-color);
  background: none;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 11px;
  color: var(--text-muted);
  cursor: pointer;
  font-family: var(--font-body);
  transition: var(--transition);
}

.logout-btn:hover {
  color: var(--cinnabar);
  border-color: var(--cinnabar);
}

/* ── 主内容区 ── */
.main-content {
  flex: 1;
  overflow-y: auto;
  background: var(--bg-body);
}
</style>
