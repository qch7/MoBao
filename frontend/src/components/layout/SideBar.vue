<template>
  <aside class="sidebar" :class="{ collapsed: isCollapsed }">
    <div class="sidebar-header">
      <div class="logo">
        <div class="logo-seal">墨</div>
        <div v-show="!isCollapsed" class="logo-info">
          <span class="logo-text serif">墨韵书卷</span>
          <span class="logo-sub">AI教学智能体</span>
        </div>
      </div>
      <button
        class="collapse-btn"
        :title="isCollapsed ? '展开菜单栏' : '收起菜单栏'"
        @click="isCollapsed = !isCollapsed"
      >
        <span class="collapse-icon">{{ isCollapsed ? '»' : '«' }}</span>
      </button>
    </div>

    <nav class="sidebar-nav">
      <div
        v-for="item in navItems"
        :key="item.path"
        class="nav-item"
        :class="{ active: isActive(item.path) }"
        :title="isCollapsed ? item.label : ''"
        @click="forceNavigate(item.path)"
      >
        <span class="nav-icon seal-mini">{{ item.icon }}</span>
        <span v-show="!isCollapsed" class="nav-label">{{ item.label }}</span>
      </div>
    </nav>

    <section
      v-if="showChatSessions"
      class="sidebar-sessions"
      :class="{ compact: isCollapsed }"
    >
      <div class="sessions-header">
        <div v-show="!isCollapsed" class="sessions-title serif">会话历史</div>
        <button
          class="new-session-btn"
          :title="'新建会话'"
          @click="createNewSession"
        >
          {{ isCollapsed ? '+' : '新建' }}
        </button>
      </div>

      <el-scrollbar v-if="!isCollapsed" class="session-list">
        <div
          v-if="sessions.length === 0 && !loadingSessions"
          class="session-empty"
        >
          暂无会话
        </div>
        <div
          v-else-if="loadingSessions"
          class="session-loading"
        >
          正在载入...
        </div>
        <div
          v-for="session in sessions"
          :key="session.id"
          class="session-item"
          :class="{ active: session.id === currentSessionId }"
          @click="openSession(session.id)"
        >
          <div class="session-main">
            <div class="session-title-row">
              <span class="session-title">{{ session.title || '未命名卷宗' }}</span>
              <span v-if="session.is_pinned" class="pin-badge">置顶</span>
            </div>
            <div class="session-meta">
              <span>{{ session.displayTime || '刚刚' }}</span>
              <span v-if="session.stage" class="session-tag">{{ humanizeStage(session.stage) }}</span>
            </div>
          </div>
          <div class="session-actions" @click.stop>
            <el-dropdown
              trigger="click"
              @command="(cmd) => handleSessionCommand(cmd, session)"
            >
              <button class="session-more-btn" title="更多操作">···</button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="togglePin">
                    {{ session.is_pinned ? '取消置顶' : '置顶' }}
                  </el-dropdown-item>
                  <el-dropdown-item command="rename">重命名</el-dropdown-item>
                  <el-dropdown-item command="delete" divided class="danger-item">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </el-scrollbar>
    </section>

    <div class="sidebar-footer">
      <div class="sidebar-ornament"></div>
      <div v-if="user && !isCollapsed" class="user-info">
        <span class="user-name serif">{{ user.display_name || user.username }}</span>
        <button class="logout-btn" @click="$emit('logout')">退出</button>
      </div>
      <button v-else-if="user" class="logout-btn logout-btn-collapsed" title="退出" @click="$emit('logout')">退</button>
      <div v-show="!isCollapsed" class="version-info">壹 · 零 · 零</div>
    </div>
  </aside>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'
import { chatApi } from '../../api'
import { useChatSessions } from '../../composables/useChatSessions'

defineProps({
  user: {
    type: Object,
    default: null,
  },
})

defineEmits(['logout'])

const route = useRoute()
const router = useRouter()
const isCollapsed = ref(false)
const {
  sessions,
  loadingSessions,
  fetchSessions,
  removeSession,
} = useChatSessions()

const isActive = (itemPath) => {
  if (itemPath === '/generate') {
    return route.path.startsWith('/generate')
  }
  return route.path.startsWith(itemPath)
}

const currentSessionId = computed(() => (
  typeof route.params.sessionId === 'string' ? route.params.sessionId : ''
))

const showChatSessions = computed(() => (
  route.path.startsWith('/chat') || route.path.startsWith('/generate')
))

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

const humanizeStage = (stage) => {
  const stageMap = {
    idle: '待开始',
    clarifying: '澄清中',
    analyzing_resources: '资料解析',
    designing: '设计中',
    awaiting_confirmation: '待确认',
    generating: '可生成',
    completed: '已完成',
  }
  return stageMap[stage] || stage || '澄清中'
}

const ensureSessionsLoaded = async () => {
  if (!showChatSessions.value) return
  try {
    await fetchSessions()
  } catch {
    ElMessage.error('获取卷宗列表失败')
  }
}

const createNewSession = () => {
  router.push({ name: 'Chat' })
}

const openSession = (sessionId) => {
  if (!sessionId) return
  router.push({ name: 'ChatSession', params: { sessionId } })
}

const handleSessionCommand = async (command, session) => {
  if (!session?.id) return

  try {
    if (command === 'togglePin') {
      await chatApi.updateSession(session.id, { is_pinned: !session.is_pinned })
      await ensureSessionsLoaded()
      return
    }

    if (command === 'rename') {
      const { value } = await ElMessageBox.prompt(
        '请输入新的卷宗名称',
        '重命名',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          inputValue: session.title || '',
          inputValidator: (val) => (val && val.trim().length > 0) || '名称不能为空',
        }
      )
      const title = value?.trim()
      if (!title) return
      await chatApi.updateSession(session.id, { title })
      await ensureSessionsLoaded()
      ElMessage.success('已重命名')
      return
    }

    if (command === 'delete') {
      await ElMessageBox.confirm(
        '删除后将无法恢复，是否继续？',
        '删除卷宗',
        {
          type: 'warning',
          confirmButtonText: '删除',
          cancelButtonText: '取消',
        }
      )
      await chatApi.deleteSession(session.id)
      removeSession(session.id)
      if (currentSessionId.value === session.id) {
        router.push({ name: 'Chat' })
      }
      ElMessage.success('已删除')
    }
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
  }
}

watch(showChatSessions, (visible) => {
  if (visible) {
    ensureSessionsLoaded()
  }
}, { immediate: true })

onMounted(() => {
  ensureSessionsLoaded()
})
</script>

<style scoped>
/* ── 侧边栏 · 竹简风 ── */
.sidebar {
  width: 280px;
  min-width: 280px;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  padding: 20px 14px;
  position: relative;
  transition: width 0.28s ease, min-width 0.28s ease, padding 0.28s ease;
}

.sidebar.collapsed {
  width: 84px;
  min-width: 84px;
  padding: 20px 10px;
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
  padding: 8px 8px 18px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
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

.collapse-btn {
  width: 32px;
  height: 32px;
  border: 1px solid var(--border-color);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.6));
  border-radius: 8px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: var(--transition);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}

.collapse-btn:hover {
  color: var(--cinnabar);
  border-color: var(--cinnabar);
  box-shadow: 0 2px 6px rgba(197, 61, 67, 0.15);
  transform: scale(1.05);
}

.collapse-icon {
  font-size: 16px;
  font-weight: bold;
  line-height: 1;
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
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 4px;
  margin-bottom: 14px;
}

.sidebar.collapsed .sidebar-nav {
  margin-bottom: 12px;
}

.sidebar.collapsed .nav-item {
  justify-content: center;
  padding: 11px 0;
}

.sidebar-sessions {
  min-height: 0;
  display: flex;
  flex-direction: column;
  flex: 1;
  margin-top: 4px;
  padding: 12px 0 0;
  border-top: 1px solid rgba(90, 73, 58, 0.08);
  overflow: hidden;
}

.sidebar-sessions.compact {
  padding-left: 0;
  padding-right: 0;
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

.sessions-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  padding: 0 8px;
}

.sessions-title {
  font-size: 14px;
  color: var(--ink-black);
  font-weight: 700;
  letter-spacing: 1px;
}

.new-session-btn {
  min-width: 44px;
  height: 28px;
  border: 1px solid rgba(197, 61, 67, 0.22);
  background: rgba(197, 61, 67, 0.06);
  color: var(--cinnabar);
  border-radius: 999px;
  cursor: pointer;
  font-family: var(--font-body);
  font-size: 12px;
  transition: var(--transition);
}

.new-session-btn:hover {
  background: rgba(197, 61, 67, 0.12);
}

.session-list {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.session-list :deep(.el-scrollbar__view) {
  padding: 0 4px;
}

.session-list :deep(.el-scrollbar__bar) {
  right: 0;
  width: 4px;
}

.session-list :deep(.el-scrollbar__thumb) {
  background: rgba(197, 61, 67, 0.2);
  border-radius: 4px;
}

.session-list :deep(.el-scrollbar__thumb:hover) {
  background: rgba(197, 61, 67, 0.4);
}

.session-empty,
.session-loading {
  font-size: 12px;
  color: var(--text-muted);
  padding: 12px 16px;
}

.session-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 12px;
  cursor: pointer;
  transition: var(--transition);
  border: 1px solid transparent;
  margin-bottom: 8px;
  margin-left: 8px;
  margin-right: 8px;
}

.session-item:hover {
  background: rgba(255, 255, 255, 0.46);
}

.session-item.active {
  background: var(--cinnabar-glow);
  border-color: var(--border-active);
}

.session-main {
  flex: 1;
  min-width: 0;
}

.session-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.session-title {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  color: var(--ink-black);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pin-badge,
.session-tag {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 10px;
  line-height: 1.5;
}

.pin-badge {
  background: rgba(217, 72, 15, 0.12);
  color: var(--cinnabar);
}

.session-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 10px;
  color: var(--text-muted);
}

.session-tag {
  background: rgba(61, 90, 128, 0.1);
  color: rgba(61, 90, 128, 0.88);
}

.session-actions {
  flex-shrink: 0;
}

.session-more-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 2px 4px;
  border-radius: 6px;
  transition: var(--transition);
}

.session-more-btn:hover {
  color: var(--cinnabar);
  background: rgba(197, 61, 67, 0.08);
}

.session-actions :deep(.danger-item) {
  color: var(--cinnabar);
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

.logout-btn-collapsed {
  width: 100%;
}
</style>
