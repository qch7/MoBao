<template>
  <div class="lobby-page">
    <div class="page-container">
      <!-- 欢迎区域 -->
      <section class="welcome-section">
        <div class="welcome-content anim-1">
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

      <!-- 核心功能 -->
      <section class="features-section">
        <div class="section-header anim-2">
          <div class="section-seal">能</div>
          <h2 class="serif">核心功能</h2>
        </div>
        <div class="features-grid">
          <router-link class="feature-card card anim-3" to="/chat">
            <div class="feature-icon">
              <span class="seal-mini">话</span>
            </div>
            <div class="feature-content">
              <h3 class="serif feature-title">智能对话</h3>
              <p class="feature-desc">多轮意图引导，明确教学需求</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-4" to="/knowledge">
            <div class="feature-icon">
              <span class="seal-mini">阁</span>
            </div>
            <div class="feature-content">
              <h3 class="serif feature-title">知识库</h3>
              <p class="feature-desc">上传资料，智能检索增强</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-5" to="/chat">
            <div class="feature-icon">
              <span class="seal-mini">卷</span>
            </div>
            <div class="feature-content">
              <h3 class="serif feature-title">课件生成</h3>
              <p class="feature-desc">PPT + Word + 互动游戏</p>
            </div>
          </router-link>
          
          <router-link class="feature-card card anim-6" to="/profile">
            <div class="feature-icon">
              <span class="seal-mini">师</span>
            </div>
            <div class="feature-content">
              <h3 class="serif feature-title">个人中心</h3>
              <p class="feature-desc">身份管理，数据概览</p>
            </div>
          </router-link>
        </div>
      </section>

      <!-- 快速导航 -->
      <section class="quick-nav-section">
        <div class="section-header anim-7">
          <div class="section-seal">路</div>
          <h2 class="serif">快速导航</h2>
        </div>
        <div class="quick-nav-grid">
          <router-link class="quick-nav-item anim-8" to="/chat">
            <span class="nav-label">开始对话</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-9" to="/knowledge">
            <span class="nav-label">管理知识库</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-10" to="/preview">
            <span class="nav-label">查看课件</span>
            <span class="nav-arrow">→</span>
          </router-link>
          <router-link class="quick-nav-item anim-11" to="/profile">
            <span class="nav-label">个人设置</span>
            <span class="nav-arrow">→</span>
          </router-link>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
// LobbyView 组件
</script>

<style scoped>
/* ===== 页面布局 ===== */
.lobby-page {
  min-height: 100vh;
  background: var(--bg-body);
}

.page-container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 40px 36px 80px;
}

/* ===== 欢迎区域 ===== */
.welcome-section {
  margin-bottom: 60px;
  position: relative;
}

.welcome-content {
  text-align: center;
  padding: 40px 0;
  position: relative;
  z-index: 1;
}

.welcome-header {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 20px;
  margin-bottom: 20px;
}

.main-seal {
  width: 60px;
  height: 60px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 28px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
  position: relative;
}

.main-seal::before {
  content: '';
  position: absolute;
  inset: 4px;
  border: 1px solid var(--cinnabar);
  border-radius: 4px;
  opacity: 0.3;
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

/* ===== 区块标题 ===== */
.section-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 32px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-color);
}

.section-seal {
  width: 32px;
  height: 32px;
  border: 2px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 14px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.section-header h2 {
  font-family: var(--font-display);
  font-size: 20px;
  letter-spacing: 3px;
  color: var(--ink-black);
  margin: 0;
}

/* ===== 功能卡片 ===== */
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

.feature-icon {
  flex-shrink: 0;
  margin-top: 4px;
}

.seal-mini {
  width: 36px;
  height: 36px;
  border: 2px solid var(--cinnabar);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 16px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
  transition: var(--transition);
}

.feature-card:hover .seal-mini {
  background: var(--cinnabar);
  color: #fff;
  transform: rotate(0deg) scale(1.05);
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

/* ===== 快速导航 ===== */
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
  border-radius: var(--radius-md, 10px);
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

.quick-nav-item .nav-label {
  font-weight: 600;
  font-size: 14px;
}

.quick-nav-item .nav-arrow {
  font-size: 18px;
  color: var(--cinnabar);
  transition: transform 0.3s ease;
}

.quick-nav-item:hover .nav-arrow {
  transform: translateX(4px);
}

/* ===== 通用卡片 ===== */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 24px;
  right: 24px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--amber), transparent);
  opacity: 0;
  transition: opacity 0.4s ease;
}

.card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}

.card:hover::before {
  opacity: 0.6;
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
  
  .features-grid {
    grid-template-columns: 1fr;
  }
  
  .quick-nav-grid {
    grid-template-columns: 1fr;
  }
  
  .feature-card {
    flex-direction: column;
    text-align: center;
    align-items: center;
  }
}
</style>
