<template>
  <div v-if="user" class="user-corner">
    <div class="user-info" @mouseenter="showTooltip = true" @mouseleave="showTooltip = false">
      <div class="avatar">
        <img v-if="user.avatar" :src="user.avatar" :alt="user.display_name || user.username" />
        <div v-else class="avatar-placeholder">
          {{ user.display_name?.charAt(0) || user.username?.charAt(0) || 'U' }}
        </div>
      </div>
      <div class="text-info">
        <div class="username">{{ user.display_name || user.username }}</div>
        <div class="user-role">学员</div>
      </div>
    </div>

    <!-- 详情提示框 -->
    <transition name="tooltip-fade">
      <div v-show="showTooltip" class="user-tooltip">
        <div class="tooltip-header">
          <div class="tooltip-avatar">
            <img v-if="user.avatar" :src="user.avatar" :alt="user.display_name || user.username" />
            <div v-else class="tooltip-avatar-placeholder">
              {{ user.display_name?.charAt(0) || user.username?.charAt(0) || 'U' }}
            </div>
          </div>
          <div class="tooltip-name">{{ user.display_name || user.username }}</div>
          <div class="tooltip-username">@{{ user.username }}</div>
        </div>
        <div class="tooltip-body">
          <div v-if="user.email" class="info-item">
            <span class="info-label">邮箱</span>
            <span class="info-value">{{ user.email }}</span>
          </div>
          <div v-if="user.phone" class="info-item">
            <span class="info-label">手机</span>
            <span class="info-value">{{ user.phone }}</span>
          </div>
          <div v-if="user.bio" class="info-item full-width">
            <span class="info-label">简介</span>
            <span class="info-value bio">{{ user.bio }}</span>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  user: {
    type: Object,
    default: null
  }
})

const showTooltip = ref(false)
</script>

<style scoped>
.user-corner {
  position: fixed;
  bottom: 20px;
  left: 250px;
  z-index: 1000;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: 50px;
  cursor: pointer;
  transition: var(--transition);
}

.user-info:hover {
  border-color: var(--border-strong);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--bg-input, #FFFCF5);
  border: 2px solid var(--border-color);
  flex-shrink: 0;
}

.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
  color: var(--cinnabar);
  font-family: var(--font-display);
}

.text-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.username {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-role {
  font-size: 11px;
  color: var(--text-muted);
}

/* 提示框 */
.user-tooltip {
  position: absolute;
  bottom: calc(100% + 12px);
  left: 0;
  width: 280px;
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
  padding: 20px;
}

.user-tooltip::after {
  content: '';
  position: absolute;
  bottom: -6px;
  left: 20px;
  width: 12px;
  height: 12px;
  background: var(--bg-card);
  border-right: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
  transform: rotate(45deg);
}

.tooltip-header {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.tooltip-avatar {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  overflow: hidden;
  background: var(--bg-input, #FFFCF5);
  border: 2px solid var(--border-color);
  margin-bottom: 10px;
}

.tooltip-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.tooltip-avatar-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: 700;
  color: var(--cinnabar);
  font-family: var(--font-display);
}

.tooltip-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 2px;
}

.tooltip-username {
  font-size: 12px;
  color: var(--text-muted);
}

.tooltip-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.info-item {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}

.info-item.full-width {
  flex-direction: column;
  gap: 4px;
}

.info-label {
  font-size: 11px;
  color: var(--text-muted);
  font-weight: 600;
  letter-spacing: 1px;
  white-space: nowrap;
  min-width: 32px;
}

.info-item.full-width .info-label {
  min-width: auto;
}

.info-value {
  font-size: 12px;
  color: var(--text-primary);
  word-break: break-all;
}

.info-value.bio {
  line-height: 1.5;
}

/* 动画 */
.tooltip-fade-enter-active,
.tooltip-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.tooltip-fade-enter-from,
.tooltip-fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

/* 响应式 */
@media (max-width: 768px) {
  .user-corner {
    left: 70px;
  }

  .user-tooltip {
    width: 240px;
  }
}
</style>
