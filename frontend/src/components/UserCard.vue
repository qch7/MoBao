<template>
  <div class="user-card-container">
    <!-- 用户身份卡 · 左下角 -->
    <div v-if="profile" class="user-card" :class="{ 'is-expanded': isExpanded }">
      <div class="card-header" @click="toggleExpand">
        <div class="avatar-mini">
          <img 
            v-if="profile.avatar_url" 
            :src="profile.avatar_url" 
            :alt="profile.display_name"
            class="avatar-img"
          />
          <div v-else class="avatar-placeholder">
            {{ profile.display_name?.charAt(0) || '教' }}
          </div>
        </div>
        <div class="header-info">
          <p class="name">{{ profile.display_name || '教师' }}</p>
          <p class="subtitle">{{ profile.school || '个人中心' }}</p>
        </div>
        <div class="expand-icon">
          <span>{{ isExpanded ? '︽' : '︾' }}</span>
        </div>
      </div>

      <!-- 展开的详细信息 -->
      <div v-if="isExpanded" class="card-details">
        <div class="detail-item" v-if="profile.subjects?.length">
          <span class="label">学科</span>
          <div class="tags">
            <span v-for="subject in profile.subjects.slice(0, 2)" :key="subject" class="tag">
              {{ subject }}
            </span>
            <span v-if="profile.subjects.length > 2" class="tag more">
              +{{ profile.subjects.length - 2 }}
            </span>
          </div>
        </div>

        <div class="detail-item" v-if="profile.grade_levels?.length">
          <span class="label">年级</span>
          <div class="tags">
            <span v-for="grade in profile.grade_levels.slice(0, 2)" :key="grade" class="tag">
              {{ grade }}
            </span>
            <span v-if="profile.grade_levels.length > 2" class="tag more">
              +{{ profile.grade_levels.length - 2 }}
            </span>
          </div>
        </div>

        <div class="detail-item" v-if="profile.teaching_experience">
          <span class="label">教龄</span>
          <span class="value">{{ profile.teaching_experience }}年</span>
        </div>

        <div class="card-actions">
          <router-link to="/profile" class="action-link">
            📝 编辑资料
          </router-link>
        </div>
      </div>
    </div>

    <!-- 加载中状态 -->
    <div v-else class="user-card loading">
      <div class="skeleton skeleton-avatar"></div>
      <div class="skeleton skeleton-text" style="width: 70%"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { userApi } from '@/api'

const profile = ref(null)
const isExpanded = ref(false)
const isLoading = ref(false)

const loadProfile = async () => {
  isLoading.value = true
  try {
    const response = await userApi.getProfile()
    profile.value = response.data
  } catch (error) {
    console.error('加载用户信息失败:', error)
  } finally {
    isLoading.value = false
  }
}

const toggleExpand = () => {
  isExpanded.value = !isExpanded.value
}

// 监听用户信息更新事件
const handleProfileUpdate = () => {
  loadProfile()
}

onMounted(() => {
  loadProfile()
  
  // 监听个人中心保存成功事件
  window.addEventListener('profile-updated', handleProfileUpdate)
})

// 添加销毁时的清理
onBeforeUnmount(() => {
  window.removeEventListener('profile-updated', handleProfileUpdate)
})
</script>

<style scoped>
.user-card-container {
  position: fixed;
  bottom: 20px;
  left: 20px;
  max-width: 260px;
  z-index: 100;
}

.user-card {
  background: white;
  border-radius: 12px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
  overflow: hidden;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid #e8e8e8;
}

.user-card:hover {
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  cursor: pointer;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);
  border-bottom: 1px solid #ecf0f1;
  user-select: none;
}

.avatar-mini {
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--cinnabar);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-placeholder {
  font-size: 1.5rem;
  font-weight: bold;
  color: white;
}

.header-info {
  flex: 1;
  min-width: 0;
}

.name {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: #2c3e50;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.subtitle {
  margin: 2px 0 0;
  font-size: 12px;
  color: #95a5a6;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.expand-icon {
  font-size: 16px;
  color: #95a5a6;
  transition: transform 0.3s ease;
}

.user-card.is-expanded .expand-icon {
  transform: rotate(180deg);
}

.card-details {
  padding: 12px;
  background: white;
  animation: slideDown 0.3s ease;
}

.detail-item {
  margin-bottom: 10px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-wrap: wrap;
}

.label {
  font-size: 12px;
  font-weight: 600;
  color: #7f8c8d;
  min-width: 40px;
  margin-top: 2px;
}

.value {
  font-size: 13px;
  color: #2c3e50;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  flex: 1;
}

.tag {
  display: inline-block;
  padding: 4px 8px;
  background: #e3f2fd;
  color: #1976d2;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
  white-space: nowrap;
}

.tag.more {
  background: #f3e5f5;
  color: #7b1fa2;
}

.card-actions {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #ecf0f1;
}

.action-link {
  display: block;
  padding: 8px;
  text-align: center;
  background: var(--cinnabar);
  color: white;
  text-decoration: none;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  transition: all 0.3s ease;
}

.action-link:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3);
}

/* 加载状态 */
.user-card.loading {
  pointer-events: none;
  opacity: 0.6;
}

.skeleton {
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  animation: loading 1.5s infinite;
}

.skeleton-avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
}

.skeleton-text {
  height: 14px;
  border-radius: 4px;
  margin-top: 8px;
}

@keyframes slideDown {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes loading {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

/* 响应式设计 */
@media (max-width: 768px) {
  .user-card-container {
    left: 10px;
    bottom: 10px;
    max-width: 240px;
  }

  .card-header {
    padding: 10px;
  }

  .avatar-mini {
    width: 44px;
    height: 44px;
  }

  .name {
    font-size: 13px;
  }
}
</style>
