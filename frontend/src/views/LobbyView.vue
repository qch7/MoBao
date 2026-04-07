<template>
  <div class="lobby-page">
    <div class="page-container">
      <!-- 欢迎区域 -->
      <section class="welcome-section anim-1">
        <div class="welcome-content">
          <div class="welcome-header">
            <div class="main-seal">墨</div>
            <div class="welcome-text">
              <h1 class="serif main-title">墨宝智能教辅系统</h1>
              <p class="welcome-desc">笔墨丹青 · 教学相长</p>
            </div>
          </div>
          <p class="welcome-subtitle">
            为教师打造的 AI 教学辅助平台，让备课效率提升数倍
          </p>
        </div>
      </section>

      <!-- 最近工作台 -->
      <section class="workspace-section anim-2">
        <div class="section-header">
          <div class="section-seal">台</div>
          <h2 class="serif">最近工作台</h2>
        </div>
        
        <!-- 最近对话 -->
        <div class="workspace-card card anim-3">
          <div class="card-header">
            <h3 class="serif">最近对话</h3>
            <router-link to="/chat" class="view-all-link">查看全部</router-link>
          </div>
          <div v-if="recentSession" class="session-content">
            <div class="session-info">
              <h4 class="session-title">{{ recentSession.title || '未命名对话' }}</h4>
              <p class="session-time">{{ formatTime(recentSession.updated_at || recentSession.created_at) }}</p>
            </div>
            <div class="session-actions">
              <router-link :to="{ name: 'ChatSession', params: { sessionId: recentSession.id } }" class="btn btn-sm btn-ghost">
                继续对话
              </router-link>
            </div>
          </div>
          <div v-else class="empty-state">
            <EmptyStateArt size="sm" :show-image="false" :description="'\u6682\u65e0\u5bf9\u8bdd\u8bb0\u5f55\u3002'">
              <router-link to="/chat" class="btn btn-sm btn-primary">开始新对话</router-link>
            </EmptyStateArt>
          </div>
        </div>

        <!-- 最近文件 -->
        <div class="workspace-card card anim-4">
          <div class="card-header">
            <h3 class="serif">最近文件</h3>
            <router-link to="/knowledge" class="view-all-link">查看全部</router-link>
          </div>
          <div v-if="recentFiles.length > 0" class="files-list">
            <div v-for="file in recentFiles" :key="file.id" class="file-item">
              <div class="file-info">
                <div class="file-icon">
                  <FileIcon :filename="file.filename" />
                </div>
                <div class="file-details">
                  <span class="file-name">{{ file.filename }}</span>
                  <span class="file-size">{{ formatFileSize(file.file_size) }}</span>
                </div>
              </div>
              <div class="file-actions">
                <a :href="`/api/files/${file.id}/content`" class="btn-text" target="_blank">查看</a>
              </div>
            </div>
          </div>
          <div v-else class="empty-state">
            <EmptyStateArt size="sm" :show-image="false" :description="'\u6682\u65e0\u6587\u4ef6\u8bb0\u5f55\u3002'">
              <router-link to="/knowledge" class="btn btn-sm btn-primary">上传文件</router-link>
            </EmptyStateArt>
          </div>
        </div>

        <!-- 最近产出 -->
        <div class="workspace-card card anim-4">
          <div class="card-header">
            <h3 class="serif">最近产出</h3>
            <router-link to="/preview" class="view-all-link">查看全部</router-link>
          </div>
          <div v-if="recentProducedFiles.length > 0" class="files-list">
            <div v-for="item in recentProducedFiles" :key="item.download_url" class="file-item">
              <div class="file-info">
                <div class="file-icon">
                  <FileIcon :filename="item.filename" />
                </div>
                <div class="file-details">
                  <span class="file-name">{{ item.filename }}</span>
                  <span class="file-size">{{ formatTime(item.created_at) }}</span>
                </div>
              </div>
              <div class="file-actions">
                <a :href="item.download_url" class="btn-text" target="_blank">下载</a>
              </div>
            </div>
          </div>
          <div v-else class="empty-state">
            <EmptyStateArt size="sm" :show-image="false" :description="'\u6682\u65e0\u4ea7\u51fa\u8bb0\u5f55\u3002'">
              <router-link to="/chat" class="btn btn-sm btn-primary">先完成对话</router-link>
            </EmptyStateArt>
          </div>
        </div>
      </section>

      <!-- 核心功能 -->
      <section class="features-section anim-5">
        <div class="section-header">
          <div class="section-seal">能</div>
          <h2 class="serif">核心功能</h2>
        </div>
        <div class="features-grid">
          <router-link class="feature-card card anim-6" to="/chat">
            <div class="feature-icon"><span class="seal-mini">话</span></div>
            <div class="feature-content">
              <h3 class="serif feature-title">智能对话</h3>
              <p class="feature-desc">多轮意图引导，明确教学需求</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-7" to="/knowledge">
            <div class="feature-icon"><span class="seal-mini">阁</span></div>
            <div class="feature-content">
              <h3 class="serif feature-title">知识库</h3>
              <p class="feature-desc">上传资料，智能检索增强</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-8" to="/chat">
            <div class="feature-icon"><span class="seal-mini">卷</span></div>
            <div class="feature-content">
              <h3 class="serif feature-title">课件生成</h3>
              <p class="feature-desc">PPT + Word + 互动游戏</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-9" to="/profile">
            <div class="feature-icon"><span class="seal-mini">师</span></div>
            <div class="feature-content">
              <h3 class="serif feature-title">个人中心</h3>
              <p class="feature-desc">身份管理，数据概览</p>
            </div>
          </router-link>
        </div>
      </section>

      <!-- 快速导航 -->
      <section class="quick-nav-section anim-10">
        <div class="section-header">
          <div class="section-seal">路</div>
          <h2 class="serif">快速导航</h2>
        </div>
        <div class="quick-nav-grid">
          <router-link class="quick-nav-item anim-11" to="/chat">
            <span class="nav-label">开始对话</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-12" to="/knowledge">
            <span class="nav-label">管理知识库</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-13" to="/preview">
            <span class="nav-label">查看课件</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-14" to="/profile">
            <span class="nav-label">个人设置</span>
            <span class="nav-arrow">→</span>
          </router-link>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { workspaceApi } from '../api'
import { formatFileSize } from '../utils/fileDisplay'
import FileIcon from '../components/FileIcon.vue'
import EmptyStateArt from '../components/EmptyStateArt.vue'

// 响应式数据
const recentSession = ref(null)
const recentFiles = ref([])
const recentProducedFiles = ref([])

// 加载最近数据
const loadRecentData = async () => {
  try {
    const { data } = await workspaceApi.recent()
    recentSession.value = data?.session || null
    recentFiles.value = data?.uploaded_files || []
    recentProducedFiles.value = data?.produced_files || []
  } catch (error) {
    // load recent data failed — non-critical
  }
}

// 格式化时间
const formatTime = (timeString) => {
  if (!timeString) return '未知时间'
  return new Date(timeString).toLocaleString('zh-CN')
}

// 组件挂载时加载数据
onMounted(loadRecentData)
</script>

<style scoped>
/* 全局变量（假设已在全局样式定义，此处仅保留组件内核心样式） */
:root {
  --bg-body: #f8f9fa;
  --bg-card: #ffffff;
  --border-color: #e9ecef;
  --border-strong: #adb5bd;
  --cinnabar: #d9480f;
  --cinnabar-light: #e65a25;
  --cinnabar-glow: rgba(217, 72, 15, 0.1);
  --indigo: #4361ee;
  --indigo-glow: rgba(67, 97, 238, 0.05);
  --ink-black: #212529;
  --text-primary: #343a40;
  --text-secondary: #6c757d;
  --text-muted: #adb5bd;
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 16px;
  --shadow-md: 0 4px 20px rgba(0, 0, 0, 0.05);
  --transition: all 0.3s ease;
  --font-display: 'SimSun', serif;
  --font-body: 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

/* ===== 基础布局 ===== */
.lobby-page {
  min-height: 100vh;
  background: var(--bg-body);
}

.page-container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 40px 36px 80px;
}

/* ===== 通用组件 ===== */
/* 卡片样式 */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}

/* 区块标题 */
.section-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 32px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.section-seal, .main-seal, .seal-mini {
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2px solid var(--cinnabar);
  border-radius: 4px;
  font-family: var(--font-display);
  font-weight: 700;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.section-seal {
  width: 32px;
  height: 32px;
  font-size: 14px;
}

.main-seal {
  width: 60px;
  height: 60px;
  border-width: 3px;
  border-radius: 8px;
  font-size: 28px;
  font-weight: 900;
}

.main-seal::before {
  content: '';
  position: absolute;
  inset: 4px;
  border: 1px solid var(--cinnabar);
  border-radius: 4px;
  opacity: 0.3;
}

.seal-mini {
  width: 36px;
  height: 36px;
  border-radius: 6px;
  font-size: 16px;
  transition: var(--transition);
}

/* 按钮样式 */
.btn {
  border: none;
  padding: 8px 24px;
  border-radius: var(--radius-sm);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 2px;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.btn-primary {
  background: var(--cinnabar);
  color: #fff;
}

.btn-primary:hover {
  background: var(--cinnabar-light);
  transform: translateY(-1px);
  box-shadow: 0 4px 16px var(--cinnabar-glow);
}

.btn-ghost {
  background: transparent;
  border: 1.5px solid var(--border-strong);
  color: var(--text-primary);
}

.btn-ghost:hover {
  border-color: var(--indigo);
  color: var(--indigo);
  background: var(--indigo-glow);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
}

.btn-text {
  background: none;
  border: none;
  color: var(--text-muted);
  font-family: var(--font-body);
  font-size: 12px;
  cursor: pointer;
  padding: 4px 8px;
  letter-spacing: 1px;
  transition: var(--transition);
  text-decoration: none;
}

.btn-text:hover {
  color: var(--cinnabar);
}

/* 空状态 */
.empty-state {
  text-align: center;
  padding: 32px 0;
  color: var(--text-muted);
}



/* 查看全部链接 */
.view-all-link {
  font-size: 13px;
  color: var(--cinnabar);
  text-decoration: none;
  letter-spacing: 1px;
  transition: var(--transition);
}

.view-all-link:hover {
  text-decoration: underline;
}

/* ===== 模块样式 ===== */
/* 欢迎区域 */
.welcome-section {
  margin-bottom: 60px;
  text-align: center;
}

.welcome-header {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 20px;
  margin-bottom: 20px;
}

.welcome-text {
  text-align: left;
}

.main-title {
  font-size: 32px;
  font-weight: 900;
  letter-spacing: 4px;
  color: var(--ink-black);
  margin: 0 0 8px 0;
}

.welcome-desc {
  font-size: 16px;
  color: var(--cinnabar);
  letter-spacing: 2px;
  margin: 0;
  font-weight: 500;
}

.welcome-subtitle {
  font-size: 18px;
  color: var(--text-secondary);
  letter-spacing: 1px;
  margin: 24px 0 0 0;
  max-width: 600px;
  margin-left: auto;
  margin-right: auto;
  line-height: 1.6;
}

/* 工作台区域 */
.workspace-section {
  margin-bottom: 60px;
}

.workspace-card {
  margin-bottom: 20px;
  padding: 24px 28px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-color);
}

.card-header h3 {
  font-family: var(--font-display);
  font-size: 16px;
  letter-spacing: 2px;
  color: var(--ink-black);
  margin: 0;
  font-weight: 700;
}

/* 最近对话 */
.session-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 0;
}

.session-info {
  flex: 1;
}

.session-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-black);
  margin: 0 0 4px 0;
  letter-spacing: 1px;
}

.session-time {
  font-size: 12px;
  color: var(--text-muted);
  margin: 0;
  letter-spacing: 1px;
}

/* 文件列表 */
.files-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.file-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--border-color);
}

.file-item:last-child {
  border-bottom: none;
}

.file-info {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
}

.file-icon {
  font-size: 20px;
  flex-shrink: 0;
}

.file-details {
  flex: 1;
  min-width: 0;
}

.file-name {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: var(--ink-black);
  margin-bottom: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-size {
  font-size: 12px;
  color: var(--text-muted);
  letter-spacing: 1px;
}

/* 核心功能 */
.features-section {
  margin-bottom: 60px;
}

.features-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 24px;
}

.feature-card {
  text-decoration: none;
  color: inherit;
  transition: var(--transition);
  display: flex;
  align-items: flex-start;
  gap: 20px;
  padding: 32px 28px;
}

.feature-card:hover {
  transform: translateY(-6px);
}

.feature-card:hover .seal-mini {
  background: var(--cinnabar);
  color: #fff;
  transform: rotate(0deg) scale(1.05);
}

.feature-icon {
  flex-shrink: 0;
  margin-top: 4px;
}

.feature-content {
  flex: 1;
}

.feature-title {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--ink-black);
  margin: 0 0 12px 0;
}

.feature-desc {
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.6;
  margin: 0;
  letter-spacing: 1px;
}

/* 快速导航 */
.quick-nav-section {
  margin-bottom: 40px;
}

.quick-nav-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.quick-nav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 24px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--text-primary);
  transition: var(--transition);
  font-family: var(--font-display);
  letter-spacing: 1px;
}

.quick-nav-item:hover {
  border-color: var(--cinnabar);
  background: var(--cinnabar-glow);
  transform: translateY(-2px);
}

.nav-label {
  font-weight: 600;
  font-size: 14px;
}

.nav-arrow {
  font-size: 18px;
  color: var(--cinnabar);
  transition: transform 0.3s ease;
}

.quick-nav-item:hover .nav-arrow {
  transform: translateX(4px);
}

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.8s 0.05s ease both; }
.anim-2 { animation: fadeInUp 0.8s 0.15s ease both; }
.anim-3 { animation: fadeInUp 0.8s 0.25s ease both; }
.anim-4 { animation: fadeInUp 0.8s 0.30s ease both; }
.anim-5 { animation: fadeInUp 0.8s 0.35s ease both; }
.anim-6 { animation: fadeInUp 0.8s 0.40s ease both; }
.anim-7 { animation: fadeInUp 0.8s 0.45s ease both; }
.anim-8 { animation: fadeInUp 0.8s 0.50s ease both; }
.anim-9 { animation: fadeInUp 0.8s 0.55s ease both; }
.anim-10 { animation: fadeInUp 0.8s 0.60s ease both; }
.anim-11 { animation: fadeInUp 0.8s 0.65s ease both; }
.anim-12 { animation: fadeInUp 0.8s 0.70s ease both; }
.anim-13 { animation: fadeInUp 0.8s 0.75s ease both; }
.anim-14 { animation: fadeInUp 0.8s 0.80s ease both; }

/* ===== 响应式 ===== */
@media (max-width: 768px) {
  .page-container {
    padding: 30px 24px 60px;
  }
  
  .welcome-header {
    flex-direction: column;
    text-align: center;
  }
  
  .welcome-text {
    text-align: center;
  }
  
  .main-title {
    font-size: 24px;
  }
  
  .features-grid, .quick-nav-grid {
    grid-template-columns: 1fr;
  }
  
  .feature-card {
    flex-direction: column;
    text-align: center;
    align-items: center;
  }
  
  .session-content, .file-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
  
  .session-actions, .file-actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
