<template>
  <div class="home-page">
    <!-- 水墨背景装饰 -->
    <div class="ink-bg">
      <div class="ink-blob ink-1"></div>
      <div class="ink-blob ink-2"></div>
      <div class="ink-blob ink-3"></div>
      <div class="ink-stroke ink-s1"></div>
      <div class="ink-stroke ink-s2"></div>
    </div>

    <!-- Hero Section · 书卷 -->
    <section class="hero">
      <div class="hero-content fade-in-up">
        <div class="hero-seal">教</div>
        <h1 class="hero-title serif">
          <span class="gradient-text">多模态AI互动式</span><br/>
          <span>教学智能体</span>
        </h1>
        <p class="hero-subtitle">
          以教师教学思路为核心的课件共创系统<br/>
          <span class="hero-accent">从构思到课件，翰墨之间，AI全程助力</span>
        </p>
        <div class="hero-actions">
          <router-link to="/chat" class="btn-primary hero-btn">
            开始创作课件
          </router-link>
          <router-link to="/knowledge" class="btn-secondary hero-btn">
            管理藏书阁
          </router-link>
        </div>
      </div>
      <div class="hero-brush-line"></div>
    </section>

    <!-- 功能特性 · 折扇 -->
    <section class="features">
      <div class="feature-grid">
        <div
          class="feature-card fade-in-up"
          v-for="(feat, i) in features"
          :key="i"
          :style="{ animationDelay: (i * 0.08 + 0.15) + 's' }"
        >
          <div class="feature-stamp seal-badge">{{ feat.icon }}</div>
          <h3 class="serif">{{ feat.title }}</h3>
          <p>{{ feat.desc }}</p>
          <div class="feature-underline"></div>
        </div>
      </div>
    </section>

    <!-- 工作流程 · 卷轴 -->
    <section class="workflow fade-in-up fade-in-up-delay-3">
      <h2 class="section-title serif">
        <span class="title-ornament-l">〔</span>
        <span class="gradient-text">工作流程</span>
        <span class="title-ornament-r">〕</span>
      </h2>
      <div class="workflow-scroll">
        <div class="scroll-track"></div>
        <div class="workflow-steps">
          <div class="step" v-for="(step, i) in steps" :key="i">
            <div class="step-marker">
              <div class="step-number serif">{{ toChineseNum(i + 1) }}</div>
            </div>
            <div class="step-content">
              <h4 class="serif">{{ step.title }}</h4>
              <p>{{ step.desc }}</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
const features = [
  { icon: '声', title: '多模态输入', desc: '支持语音、文字、文件上传等多种方式输入教学需求' },
  { icon: '智', title: '智能对话', desc: '多轮深度对话，主动提问，精准理解教学意图' },
  { icon: '阁', title: 'RAG知识库', desc: '本地知识库检索增强，让课件内容更加专业准确' },
  { icon: '幻', title: 'PPT生成', desc: '一键生成结构完整、图文并茂的精美PPT课件' },
  { icon: '案', title: '教案生成', desc: '自动生成配套的Word教案文档，涵盖完整教学环节' },
  { icon: '趣', title: '互动游戏', desc: '生成HTML5知识点互动小游戏，让课堂更加生动' },
]

const steps = [
  { title: '描述思路', desc: '以笔墨之意，告诉AI你的教学设计思路' },
  { title: '上传资料', desc: '投入参考文献，充实你的藏书阁' },
  { title: '确认意图', desc: 'AI汇总教学需求，一言以蔽之' },
  { title: '生成课件', desc: '自动生成PPT、教案和互动游戏' },
  { title: '优化导出', desc: '润色打磨，满意后方可收卷' },
]

const toChineseNum = (n) => {
  const nums = ['零', '壹', '贰', '叁', '肆', '伍']
  return nums[n] || n
}
</script>

<style scoped>
.home-page {
  min-height: 100vh;
  padding: 0 48px 64px;
  position: relative;
  overflow: hidden;
}

/* ── 水墨背景 ── */
.ink-bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
  z-index: 0;
}

.ink-blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
}

.ink-1 {
  width: 500px;
  height: 500px;
  background: radial-gradient(circle, rgba(197, 61, 67, 0.08), transparent);
  top: -120px;
  left: 5%;
  animation: float 12s ease-in-out infinite;
}

.ink-2 {
  width: 400px;
  height: 400px;
  background: radial-gradient(circle, rgba(61, 90, 128, 0.06), transparent);
  bottom: 10%;
  right: 5%;
  animation: float 10s ease-in-out infinite reverse;
}

.ink-3 {
  width: 300px;
  height: 300px;
  background: radial-gradient(circle, rgba(201, 169, 110, 0.08), transparent);
  top: 40%;
  left: 50%;
  animation: float 14s ease-in-out infinite;
}

.ink-stroke {
  position: absolute;
  height: 2px;
  border-radius: 2px;
  opacity: 0.08;
}

.ink-s1 {
  width: 300px;
  background: linear-gradient(90deg, transparent, var(--ink-black), transparent);
  top: 25%;
  left: -50px;
  transform: rotate(-5deg);
}

.ink-s2 {
  width: 200px;
  background: linear-gradient(90deg, transparent, var(--cinnabar), transparent);
  bottom: 30%;
  right: -30px;
  transform: rotate(3deg);
}

/* ── Hero ── */
.hero {
  position: relative;
  padding: 80px 0 48px;
  text-align: center;
  z-index: 1;
}

.hero-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 28px;
  color: var(--cinnabar);
  margin-bottom: 24px;
  transform: rotate(-3deg);
  animation: sealPress 0.8s cubic-bezier(0.22, 1, 0.36, 1) forwards;
  position: relative;
}

.hero-seal::before {
  content: '';
  position: absolute;
  inset: 3px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 4px;
  opacity: 0.3;
}

.hero-title {
  font-size: 52px;
  font-weight: 900;
  line-height: 1.25;
  margin-bottom: 20px;
  letter-spacing: 3px;
  color: var(--ink-black);
}

.hero-subtitle {
  font-size: 17px;
  color: var(--text-secondary);
  margin-bottom: 40px;
  line-height: 1.8;
}

.hero-accent {
  color: var(--ink-light);
  font-size: 14px;
  letter-spacing: 2px;
}

.hero-actions {
  display: flex;
  gap: 16px;
  justify-content: center;
}

.hero-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 14px 36px;
  font-size: 15px;
  text-decoration: none;
  letter-spacing: 2px;
}

.hero-brush-line {
  margin-top: 48px;
  height: 3px;
  background: linear-gradient(90deg,
    transparent 0%,
    var(--ink-faint) 10%,
    var(--ink-medium) 30%,
    var(--cinnabar) 50%,
    var(--ink-medium) 70%,
    var(--ink-faint) 90%,
    transparent 100%
  );
  opacity: 0.25;
  border-radius: 3px;
  max-width: 600px;
  margin-left: auto;
  margin-right: auto;
}

/* ── Features ── */
.features {
  margin-top: 24px;
  position: relative;
  z-index: 1;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
}

.feature-card {
  text-align: center;
  padding: 32px 24px 28px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  transition: var(--transition);
  position: relative;
  opacity: 0;
}

.feature-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-md);
  border-color: var(--border-strong);
}

.feature-stamp {
  margin-bottom: 16px;
  width: 44px;
  height: 44px;
  border: 2px solid var(--cinnabar);
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 18px;
  color: var(--cinnabar);
  transform: rotate(-3deg);
  transition: var(--transition);
}

.feature-card:hover .feature-stamp {
  background: var(--cinnabar);
  color: #fff;
  transform: rotate(0deg);
}

.feature-card h3 {
  font-size: 18px;
  font-weight: 700;
  margin-bottom: 10px;
  color: var(--ink-black);
  letter-spacing: 2px;
}

.feature-card p {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
}

.feature-underline {
  margin-top: 16px;
  height: 2px;
  width: 40px;
  margin-left: auto;
  margin-right: auto;
  background: linear-gradient(90deg, var(--cinnabar), transparent);
  border-radius: 2px;
  opacity: 0;
  transition: var(--transition);
}

.feature-card:hover .feature-underline {
  opacity: 1;
  width: 60px;
}

/* ── Workflow · 卷轴 ── */
.workflow {
  margin-top: 64px;
  text-align: center;
  position: relative;
  z-index: 1;
}

.section-title {
  font-size: 30px;
  font-weight: 700;
  margin-bottom: 48px;
  letter-spacing: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.title-ornament-l,
.title-ornament-r {
  color: var(--ink-faint);
  font-size: 24px;
  font-weight: 300;
}

.workflow-scroll {
  position: relative;
  max-width: 900px;
  margin: 0 auto;
}

.scroll-track {
  position: absolute;
  top: 24px;
  left: 24px;
  right: 24px;
  height: 2px;
  background: linear-gradient(90deg,
    var(--cinnabar),
    var(--ink-faint) 40%,
    var(--ink-faint) 60%,
    var(--indigo)
  );
  opacity: 0.2;
  z-index: 0;
}

.workflow-steps {
  display: flex;
  justify-content: space-between;
  position: relative;
  z-index: 1;
}

.step {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 160px;
}

.step-marker {
  margin-bottom: 16px;
}

.step-number {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: var(--rice-paper);
  border: 2px solid var(--cinnabar);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
  color: var(--cinnabar);
  transition: var(--transition);
}

.step:hover .step-number {
  background: var(--cinnabar);
  color: #fff;
  transform: scale(1.1);
  box-shadow: 0 4px 16px var(--cinnabar-glow);
}

.step-content h4 {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 6px;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.step-content p {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

@media (max-width: 900px) {
  .feature-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .hero-title {
    font-size: 36px;
  }
  .workflow-steps {
    flex-wrap: wrap;
    gap: 24px;
    justify-content: center;
  }
  .scroll-track { display: none; }
}
</style>
