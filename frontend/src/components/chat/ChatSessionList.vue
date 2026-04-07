<template>
  <aside class="chat-sessions glass-card" aria-label="对话卷宗列表">
    <div class="section-header">
      <div class="title-wrap serif">
        <span class="header-seal">卷</span>
        <span>对话卷宗</span>
      </div>
      <el-button
        size="small"
        class="new-session-btn"
        @click="$emit('create')"
      >
        新建
      </el-button>
    </div>

    <el-scrollbar class="session-list">
      <EmptyStateArt
        v-if="sessions.length === 0 && !loading"
        size="compact"
        :show-image="false"
        description="暂无卷宗，先从右侧提笔开始。"
      />
      <el-skeleton
        v-else-if="loading"
        animated
        :count="3"
      >
        <template #template>
          <div class="session-item skeleton-item" />
        </template>
      </el-skeleton>
      <div
        v-else
        v-for="s in sessions"
        :key="s.id"
        class="session-item"
        :class="{ active: s.id === currentSessionId }"
        @click="$emit('open', s.id)"
      >
        <div class="session-marker"></div>
        <div class="session-info">
          <div class="session-head">
            <div class="session-title">
              <span class="session-title-text">{{ s.title || '未命名卷宗' }}</span>
              <span v-if="s.is_pinned" class="pin-badge">置顶</span>
            </div>
            <div class="session-actions" @click.stop>
              <el-dropdown
                trigger="click"
                @command="(cmd) => $emit('command', cmd, s)"
              >
                <el-button
                  text
                  size="small"
                  class="session-more-btn"
                  :icon="MoreFilled"
                  @click.stop
                />
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="togglePin">
                      {{ s.is_pinned ? '取消置顶' : '置顶' }}
                    </el-dropdown-item>
                    <el-dropdown-item command="rename">重命名</el-dropdown-item>
                    <el-dropdown-item command="delete" divided class="danger-item">删除</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>
          <div class="session-meta">
            <span class="session-time">{{ s.displayTime || '刚刚' }}</span>
            <span class="tag" v-if="s.stage">{{ humanizeStage(s.stage) }}</span>
          </div>
        </div>
      </div>
    </el-scrollbar>
  </aside>
</template>

<script setup>
import { MoreFilled } from '@element-plus/icons-vue'
import EmptyStateArt from '../EmptyStateArt.vue'

defineProps({
  sessions: { type: Array, required: true },
  currentSessionId: { type: String, default: null },
  loading: { type: Boolean, default: false },
})

defineEmits(['create', 'open', 'command'])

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
</script>

<style scoped>
.chat-sessions {
  height: calc(100vh - 80px);
  display: flex;
  flex-direction: column;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 15px;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.header-seal {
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

.new-session-btn {
  font-family: var(--font-body);
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  font-size: 12px;
}

.new-session-btn:hover {
  background: var(--cinnabar-glow);
}

.session-list {
  margin-top: 8px;
}

.session-item {
  display: flex;
  align-items: stretch;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: var(--transition);
  margin-bottom: 6px;
  border: 1px solid transparent;
}

.session-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.session-marker {
  width: 4px;
  min-height: 44px;
  border-radius: 4px;
  background: var(--ink-faint);
  flex-shrink: 0;
  transition: var(--transition);
}

.session-item:hover {
  background: var(--bg-card-hover);
}

.session-item:hover .session-marker {
  background: var(--cinnabar);
}

.session-item.active {
  border-color: var(--border-active);
  background: var(--cinnabar-glow);
}

.session-item.active .session-marker {
  background: var(--cinnabar);
}

.session-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.session-title {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-black);
  min-width: 0;
  line-height: 1.35;
}

.session-title-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pin-badge {
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(217, 72, 15, 0.12);
  color: var(--cinnabar);
  font-size: 10px;
  font-weight: 700;
  flex-shrink: 0;
  line-height: 18px;
}

.session-actions {
  flex-shrink: 0;
  display: flex;
  align-items: flex-start;
}

.session-more-btn {
  color: var(--text-muted);
  padding: 2px;
  min-height: auto;
  opacity: 0.72;
}

.session-actions :deep(.danger-item) {
  color: var(--cinnabar);
}

.session-meta {
  font-size: 10px;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.session-time {
  flex: 1;
  min-width: 0;
  letter-spacing: 0.2px;
}

.session-meta .tag {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(61, 90, 128, 0.1);
  color: rgba(61, 90, 128, 0.88);
  font-size: 10px;
  line-height: 1.5;
  white-space: nowrap;
}

@media (max-width: 768px) {
  .chat-sessions {
    height: auto;
    max-height: 200px;
  }

  .session-item {
    padding: 10px;
  }

  .session-meta {
    align-items: flex-start;
    flex-direction: column;
    gap: 6px;
  }
}
</style>
