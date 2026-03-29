<template>
  <aside class="sidebar">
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
      <div
        v-for="item in navItems"
        :key="item.path"
        class="nav-item"
        :class="{ active: isActive(item.path) }"
        @click="forceNavigate(item.path)"
      >
        <span class="nav-icon seal-mini">{{ item.icon }}</span>
        <span class="nav-label">{{ item.label }}</span>
      </div>
    </nav>

    <div class="sidebar-footer">
      <div class="sidebar-ornament"></div>
      <div v-if="user" class="user-info">
        <span class="user-name serif">{{ user.display_name || user.username }}</span>
        <button class="logout-btn" @click="$emit('logout')">退出</button>
      </div>
      <div class="version-info">壹 · 零 · 零</div>
    </div>
  </aside>
</template>

<script setup>
import { useRoute, useRouter } from 'vue-router'
import { computed } from 'vue'
import { chatApi } from '../../api'

defineProps({
  user: {
    type: Object,
    default: null,
  },
})

defineEmits(['logout'])

const route = useRoute()
const router = useRouter()

// 当前激活路径（支持 /generate 前缀匹配）
const activePath = computed(() => route.path)
const isActive = (itemPath) => {
  if (itemPath === '/generate') {
    return route.path.startsWith('/generate')
  }
  return route.path.startsWith(itemPath)
}

// 导航项配置
const navItems = [
  { path: '/lobby', label: '工作台', icon: '首' },
  { path: '/chat', label: '墨宝对话', icon: '话' },
  { path: '/generate', label: '课件工坊', icon: '造' },
  { path: '/knowledge', label: '藏书阁', icon: '阁' },
  { path: '/profile', label: '个人中心', icon: '我' },
]

// 导航跳转（课件工坊使用最近会话）
const forceNavigate = async (path) => {
  if (path === '/generate') {
    // 如果已经在 /generate 页面，不跳转
    if (route.path.startsWith('/generate')) return
    try {
      const res = await chatApi.getSessions()
      const sessions = res.data || []
      if (sessions.length > 0) {
        const latestId = sessions[0].id
        window.location.href = `/generate/${latestId}`
      } else {
        window.location.href = '/chat'
      }
    } catch {
      window.location.href = '/chat'
    }
    return
  }
  window.location.href = path
}
</script>

<style scoped>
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
</style>
