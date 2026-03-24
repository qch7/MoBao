<template>
  <div class="home-page" ref="homeRef" @mousemove="onMouse">
    <!-- Canvas 粒子背景 -->
    <canvas ref="canvasRef" class="particle-canvas"></canvas>

    <!-- 装饰性 SVG 山水 -->
    <div class="deco-layer">
      <div class="deco-wash wash-1"></div>
      <div class="deco-wash wash-2"></div>
      <div class="deco-wash wash-3"></div>
      <div class="deco-beam beam-1"></div>
      <div class="deco-beam beam-2"></div>
      <svg class="deco-mountains" viewBox="0 0 1440 320" preserveAspectRatio="none">
        <path class="mountain m1" d="M0,224L48,213.3C96,203,192,181,288,186.7C384,192,480,224,576,234.7C672,245,768,235,864,208C960,181,1056,139,1152,128C1248,117,1344,139,1392,149.3L1440,160L1440,320L0,320Z" />
        <path class="mountain m2" d="M0,256L60,261.3C120,267,240,277,360,272C480,267,600,245,720,234.7C840,224,960,224,1080,229.3C1200,235,1320,245,1380,250.7L1440,256L1440,320L0,320Z" />
      </svg>
      <!-- 浮动云朵 -->
      <div class="cloud cloud-1"></div>
      <div class="cloud cloud-2"></div>
      <div class="cloud cloud-3"></div>
    </div>

    <!-- Hero Section -->
    <section class="hero">
      <div class="hero-content" :class="{ visible: heroVisible }">
        <div class="hero-main">
          <div class="hero-copy">
            <!-- 发光印章 -->
            <div class="hero-seal-wrap">
              <div class="hero-seal" :class="{ visible: heroVisible }">教</div>
              <div class="seal-glow"></div>
            </div>

            <h1 class="hero-title serif">
              <span class="gradient-text title-line line-1" :class="{ visible: heroVisible }">
                <span v-for="(ch, ci) in '多模态AI互动式'" :key="'a'+ci"
                  class="title-char"
                  :style="{ animationDelay: (0.5 + ci * 0.06) + 's' }"
                  :class="{ visible: heroVisible }"
                >{{ ch }}</span>
              </span>
              <br/>
              <span class="title-line line-2" :class="{ visible: heroVisible }">
                <span v-for="(ch, ci) in '教学智能体'" :key="'b'+ci"
                  class="title-char"
                  :style="{ animationDelay: (1.0 + ci * 0.08) + 's' }"
                  :class="{ visible: heroVisible }"
                >{{ ch }}</span>
              </span>
            </h1>

            <p class="hero-subtitle" :class="{ visible: heroVisible }">
              以教师教学思路为核心的课件共创系统
            </p>
            <p class="hero-tagline" :class="{ visible: heroVisible }">
              从构思到课件，翰墨之间，AI全程助力
            </p>

            <div class="hero-actions" :class="{ visible: heroVisible }">
              <button type="button" class="btn-hero-primary" @click="goWithAuth('/chat')">
                <span class="btn-shimmer"></span>
                <span class="btn-text">✦ 开始创作课件</span>
              </button>
              <button type="button" class="btn-hero-secondary" @click="goWithAuth('/knowledge')">
                ☰ 管理藏书阁
              </button>
            </div>
          </div>

          <div class="hero-auth-panel" :class="{ visible: heroVisible }">
            <LoginView />
          </div>
        </div>
      </div>

      <!-- 笔触装饰线 -->
      <div class="hero-brush-line" :class="{ visible: heroVisible }">
        <div class="brush-dot left"></div>
        <div class="brush-line-inner"></div>
        <div class="brush-dot right"></div>
      </div>
    </section>

    <!-- 数据统计 -->
    <section class="stats-bar" ref="statsRef" :class="{ visible: statsVisible }">
      <div class="stat-item" v-for="(stat, i) in stats" :key="i"
        :style="{ transitionDelay: (i * 0.12) + 's' }">
        <div class="stat-icon-ring">
          <span class="stat-icon serif">{{ stat.icon }}</span>
        </div>
        <div class="stat-info">
          <div class="stat-number serif">{{ stat.value }}<span class="stat-suffix">{{ stat.suffix }}</span></div>
          <div class="stat-label">{{ stat.label }}</div>
        </div>
      </div>
    </section>

    <!-- 功能特性 -->
    <section class="features" ref="featuresRef">
      <h2 class="section-title serif" :class="{ visible: featuresVisible }">
        <span class="title-deco-line left"></span>
        <span class="gradient-text">核心能力</span>
        <span class="title-deco-line right"></span>
      </h2>
      <div class="feature-grid">
        <div
          class="feature-card"
          v-for="(feat, i) in features"
          :key="i"
          :class="{ visible: featuresVisible }"
          :style="{ transitionDelay: (i * 0.1 + 0.15) + 's' }"
          @mouseenter="activeCard = i"
          @mouseleave="activeCard = -1"
        >
          <!-- 卡片背景渐变 -->
          <div class="card-bg-gradient" :style="{ background: feat.gradient }"></div>
          <div class="card-inner">
            <div class="feature-stamp-wrap">
              <div class="feature-stamp serif" :class="{ active: activeCard === i }">{{ feat.icon }}</div>
              <div class="stamp-ring" :class="{ active: activeCard === i }"></div>
            </div>
            <h3 class="serif">{{ feat.title }}</h3>
            <p>{{ feat.desc }}</p>
            <div class="feature-arrow">→</div>
          </div>
          <!-- 边框高光 -->
          <div class="card-border-glow"></div>
        </div>
      </div>
    </section>

    <!-- 工作流程 -->
    <section class="workflow" ref="workflowRef">
      <h2 class="section-title serif" :class="{ visible: workflowVisible }">
        <span class="title-deco-line left"></span>
        <span class="gradient-text">工作流程</span>
        <span class="title-deco-line right"></span>
      </h2>
      <div class="workflow-timeline">
        <div class="timeline-track" :class="{ visible: workflowVisible }"></div>
        <div
          class="timeline-item"
          v-for="(step, i) in steps"
          :key="i"
          :class="[{ visible: workflowVisible }, i % 2 === 0 ? 'left' : 'right']"
          :style="{ transitionDelay: (i * 0.15 + 0.2) + 's' }"
        >
          <div class="timeline-node">
            <div class="node-number serif">{{ toChineseNum(i + 1) }}</div>
            <div class="node-pulse"></div>
          </div>
          <div class="timeline-card glass-card">
            <h4 class="serif">{{ step.title }}</h4>
            <p>{{ step.desc }}</p>
          </div>
        </div>
      </div>
    </section>

    <!-- 底部 CTA -->
    <section class="bottom-cta" ref="footerRef" :class="{ visible: footerVisible }">
      <div class="cta-content">
        <div class="cta-brush-bg"></div>
        <h2 class="serif cta-title">
          <span class="gradient-text">开启智慧教学之旅</span>
        </h2>
        <p class="cta-desc">让AI成为你的课件创作伙伴</p>
        <button type="button" class="btn-hero-primary cta-btn" @click="goWithAuth('/chat')">
          <span class="btn-shimmer"></span>
          <span class="btn-text">立即体验</span>
        </button>
      </div>
    </section>

    <!-- 页脚 -->
    <footer class="home-footer" :class="{ visible: footerVisible }">
      <div class="footer-brush"></div>
      <p class="footer-text serif">翰墨之间 · 智慧生成</p>
    </footer>

    <Transition name="auth-modal">
      <div v-if="showLoginModal" class="auth-modal-overlay" @click.self="showLoginModal = false">
        <div class="auth-modal-card">
          <button class="auth-modal-close" type="button" @click="showLoginModal = false">&times;</button>
          <LoginView />
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import LoginView from './LoginView.vue'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const features = [
  { icon: '声', title: '多模态输入', desc: '支持语音、文字、文件上传等多种方式输入教学需求', gradient: 'linear-gradient(135deg, rgba(197,61,67,0.06), transparent)' },
  { icon: '智', title: '智能对话', desc: '多轮深度对话，主动提问，精准理解教学意图', gradient: 'linear-gradient(135deg, rgba(61,90,128,0.06), transparent)' },
  { icon: '阁', title: 'RAG知识库', desc: '本地知识库检索增强，让课件内容更加专业准确', gradient: 'linear-gradient(135deg, rgba(201,169,110,0.08), transparent)' },
  { icon: '幻', title: 'PPT生成', desc: '一键生成结构完整、图文并茂的精美PPT课件', gradient: 'linear-gradient(135deg, rgba(91,140,90,0.06), transparent)' },
  { icon: '案', title: '教案生成', desc: '自动生成配套的Word教案文档，涵盖完整教学环节', gradient: 'linear-gradient(135deg, rgba(197,61,67,0.04), rgba(61,90,128,0.04))' },
  { icon: '趣', title: '互动游戏', desc: '生成HTML5知识点互动小游戏，让课堂更加生动', gradient: 'linear-gradient(135deg, rgba(61,90,128,0.05), rgba(201,169,110,0.05))' },
]

const steps = [
  { title: '描述思路', desc: '以笔墨之意，告诉AI你的教学设计思路' },
  { title: '上传资料', desc: '投入参考文献，充实你的藏书阁' },
  { title: '确认意图', desc: 'AI汇总教学需求，一言以蔽之' },
  { title: '生成课件', desc: '自动生成PPT、教案和互动游戏' },
  { title: '优化导出', desc: '润色打磨，满意后方可收卷' },
]

const stats = [
  { icon: '能', value: '6', suffix: '项', label: '核心能力' },
  { icon: '式', value: '3', suffix: '种', label: '输出格式' },
  { icon: '创', value: '∞', suffix: '', label: '创意可能' },
  { icon: '键', value: '1', suffix: '键', label: '一键生成' },
]

const toChineseNum = (n) => {
  const nums = ['零', '壹', '贰', '叁', '肆', '伍']
  return nums[n] || n
}

// 可见性
const heroVisible = ref(false)
const statsVisible = ref(false)
const featuresVisible = ref(false)
const workflowVisible = ref(false)
const footerVisible = ref(false)
const activeCard = ref(-1)
const showLoginModal = ref(false)

const homeRef = ref(null)
const canvasRef = ref(null)
const statsRef = ref(null)
const featuresRef = ref(null)
const workflowRef = ref(null)
const footerRef = ref(null)

let observer = null
let animFrameId = null
let mouseX = 0
let mouseY = 0

const goWithAuth = (path) => {
  if (authStore.isLoggedIn) {
    router.push(path)
    return
  }
  showLoginModal.value = true
}

watch(
  () => authStore.isLoggedIn,
  (loggedIn) => {
    if (loggedIn) {
      showLoginModal.value = false
    }
  }
)

// ── Canvas 粒子系统 ──
class Particle {
  constructor(canvas) {
    this.canvas = canvas
    this.reset()
  }
  reset() {
    this.x = Math.random() * this.canvas.width
    this.y = Math.random() * this.canvas.height
    this.size = Math.random() * 3 + 1
    this.speedX = (Math.random() - 0.5) * 0.3
    this.speedY = (Math.random() - 0.5) * 0.3
    this.opacity = Math.random() * 0.15 + 0.05
    this.color = ['197,61,67', '61,90,128', '201,169,110', '44,44,44', '91,140,90'][Math.floor(Math.random() * 5)]
    this.life = Math.random() * 200 + 100
    this.maxLife = this.life
  }
  update() {
    this.x += this.speedX
    this.y += this.speedY
    this.life--
    if (this.life <= 0 || this.x < 0 || this.x > this.canvas.width || this.y < 0 || this.y > this.canvas.height) {
      this.reset()
    }
  }
  draw(ctx) {
    const fade = this.life / this.maxLife
    ctx.beginPath()
    ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(${this.color}, ${this.opacity * fade})`
    ctx.fill()
  }
}

let particles = []

function initCanvas() {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  canvas.width = canvas.offsetWidth * window.devicePixelRatio
  canvas.height = canvas.offsetHeight * window.devicePixelRatio
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio)

  particles = Array.from({ length: 80 }, () => new Particle(canvas))

  function drawConnections(ctx) {
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x / window.devicePixelRatio - particles[j].x / window.devicePixelRatio
        const dy = particles[i].y / window.devicePixelRatio - particles[j].y / window.devicePixelRatio
        const dist = Math.sqrt(dx * dx + dy * dy)
        if (dist < 120) {
          ctx.beginPath()
          ctx.strokeStyle = `rgba(176, 168, 154, ${0.06 * (1 - dist / 120)})`
          ctx.lineWidth = 0.5
          ctx.moveTo(particles[i].x / window.devicePixelRatio, particles[i].y / window.devicePixelRatio)
          ctx.lineTo(particles[j].x / window.devicePixelRatio, particles[j].y / window.devicePixelRatio)
          ctx.stroke()
        }
      }
    }
  }

  function animate() {
    ctx.clearRect(0, 0, canvas.offsetWidth, canvas.offsetHeight)
    ctx.save()
    ctx.setTransform(1, 0, 0, 1, 0, 0) // Reset transform for drawing

    particles.forEach(p => {
      p.update()
      p.draw(ctx)
    })
    drawConnections(ctx)

    ctx.restore()
    animFrameId = requestAnimationFrame(animate)
  }
  animate()
}

// 鼠标视差
function onMouse(e) {
  const rect = homeRef.value?.getBoundingClientRect()
  if (!rect) return
  mouseX = (e.clientX - rect.left) / rect.width - 0.5
  mouseY = (e.clientY - rect.top) / rect.height - 0.5

  // 让云和山微动
  const clouds = homeRef.value?.querySelectorAll('.cloud')
  clouds?.forEach((c, i) => {
    const factor = (i + 1) * 8
    c.style.transform = `translateX(${mouseX * factor}px) translateY(${mouseY * factor * 0.5}px)`
  })
}

onMounted(() => {
  setTimeout(() => { heroVisible.value = true }, 150)

  nextTick(() => initCanvas())

  window.addEventListener('resize', initCanvas)

  observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          if (entry.target === statsRef.value) statsVisible.value = true
          if (entry.target === featuresRef.value) featuresVisible.value = true
          if (entry.target === workflowRef.value) workflowVisible.value = true
          if (entry.target === footerRef.value) footerVisible.value = true
        }
      })
    },
    { threshold: 0.12 }
  )

  if (statsRef.value) observer.observe(statsRef.value)
  if (featuresRef.value) observer.observe(featuresRef.value)
  if (workflowRef.value) observer.observe(workflowRef.value)
  if (footerRef.value) observer.observe(footerRef.value)
})

onUnmounted(() => {
  if (observer) observer.disconnect()
  if (animFrameId) cancelAnimationFrame(animFrameId)
  window.removeEventListener('resize', initCanvas)
})
</script>

<style scoped>
.home-page {
  min-height: 100vh;
  padding: 0 48px 40px;
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(1200px 600px at 8% -10%, rgba(197, 61, 67, 0.08), transparent 60%),
    radial-gradient(1100px 620px at 95% 8%, rgba(61, 90, 128, 0.09), transparent 62%),
    radial-gradient(800px 500px at 55% 78%, rgba(201, 169, 110, 0.08), transparent 68%),
    linear-gradient(180deg, rgba(250, 246, 238, 0.96), rgba(245, 240, 232, 0.9));
}

.home-page::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: 0.16;
  background-image:
    linear-gradient(to right, rgba(44, 44, 44, 0.08) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(44, 44, 44, 0.07) 1px, transparent 1px);
  background-size: 68px 68px;
  mask-image: radial-gradient(circle at 50% 35%, black, transparent 88%);
}

.home-page::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  opacity: 0.22;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.95' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.045'/%3E%3C/svg%3E");
}

/* ── Canvas 粒子 ── */
.particle-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

/* ── 装饰层 ── */
.deco-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.deco-wash {
  position: absolute;
  border-radius: 50%;
  filter: blur(56px);
  mix-blend-mode: multiply;
  animation: washDrift 16s ease-in-out infinite;
}

.wash-1 {
  width: 480px;
  height: 260px;
  left: -120px;
  top: 18%;
  background: radial-gradient(circle at 45% 45%, rgba(61, 90, 128, 0.2), transparent 68%);
}

.wash-2 {
  width: 460px;
  height: 240px;
  right: -140px;
  top: 42%;
  background: radial-gradient(circle at 55% 40%, rgba(197, 61, 67, 0.16), transparent 68%);
  animation-delay: 4s;
}

.wash-3 {
  width: 540px;
  height: 280px;
  left: 34%;
  bottom: -120px;
  background: radial-gradient(circle at 50% 35%, rgba(201, 169, 110, 0.18), transparent 70%);
  animation-delay: 8s;
}

.deco-beam {
  position: absolute;
  width: 520px;
  height: 2px;
  opacity: 0.2;
  filter: blur(0.3px);
  --beam-angle: 0deg;
  animation: beamShift 10s ease-in-out infinite alternate;
}

.beam-1 {
  left: -120px;
  top: 28%;
  --beam-angle: -6deg;
  transform: rotate(var(--beam-angle));
  background: linear-gradient(90deg, transparent, rgba(44, 44, 44, 0.32), transparent);
}

.beam-2 {
  right: -100px;
  top: 60%;
  --beam-angle: 5deg;
  transform: rotate(var(--beam-angle));
  background: linear-gradient(90deg, transparent, rgba(197, 61, 67, 0.34), transparent);
  animation-delay: 2s;
}

.deco-mountains {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 320px;
  opacity: 0.04;
}

.mountain {
  transition: d 0.8s ease;
}

.m1 {
  fill: var(--ink-medium);
  opacity: 0.6;
}

.m2 {
  fill: var(--ink-light);
  opacity: 0.4;
}

/* 浮动云 */
.cloud {
  position: absolute;
  border-radius: 50%;
  background: radial-gradient(ellipse, rgba(255,252,245,0.6), transparent 70%);
  filter: blur(30px);
  transition: transform 0.3s ease-out;
}

.cloud-1 {
  width: 300px; height: 120px;
  top: 8%; left: 10%;
  animation: cloudFloat 25s ease-in-out infinite;
}

.cloud-2 {
  width: 400px; height: 100px;
  top: 15%; right: 5%;
  animation: cloudFloat 30s ease-in-out infinite reverse;
  opacity: 0.7;
}

.cloud-3 {
  width: 250px; height: 80px;
  top: 50%; left: 60%;
  animation: cloudFloat 20s ease-in-out infinite 5s;
  opacity: 0.5;
}

/* ── Hero ── */
.hero {
  position: relative;
  padding: 72px 0 40px;
  text-align: center;
  z-index: 1;
}

.hero-content {
  opacity: 0;
  transform: translateY(40px);
  transition: opacity 1s cubic-bezier(0.22, 1, 0.36, 1),
              transform 1s cubic-bezier(0.22, 1, 0.36, 1);
}
.hero-content.visible {
  opacity: 1;
  transform: translateY(0);
}

.hero-main {
  max-width: 1180px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(420px, 500px);
  align-items: center;
  gap: 40px;
}

.hero-copy {
  text-align: left;
}

/* 印章 */
.hero-seal-wrap {
  position: relative;
  display: inline-flex;
  margin-bottom: 28px;
}

.hero-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border: 3px solid var(--cinnabar);
  border-radius: 10px;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 30px;
  color: var(--cinnabar);
  position: relative;
  z-index: 2;
  opacity: 0;
  transform: scale(1.6) rotate(-10deg);
  transition: transform 0.7s cubic-bezier(0.22, 1, 0.36, 1) 0.3s,
              opacity 0.5s ease 0.3s;
}

.hero-seal.visible {
  opacity: 1;
  transform: scale(1) rotate(-3deg);
}

.hero-seal::before {
  content: '';
  position: absolute;
  inset: 4px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 6px;
  opacity: 0.3;
}

.seal-glow {
  position: absolute;
  inset: -20px;
  border-radius: 50%;
  background: radial-gradient(circle, var(--cinnabar-glow), transparent 70%);
  animation: sealGlow 3s ease-in-out infinite;
  z-index: 1;
}

/* 标题 */
.hero-title {
  font-size: 54px;
  font-weight: 900;
  line-height: 1.3;
  margin-bottom: 20px;
  letter-spacing: 4px;
  color: var(--ink-black);
}

.title-line {
  display: inline-block;
}

.title-char {
  display: inline-block;
  opacity: 0;
  transform: translateY(20px) rotateX(40deg);
  transition: opacity 0.5s ease, transform 0.5s cubic-bezier(0.22, 1, 0.36, 1);
}

.title-char.visible {
  opacity: 1;
  transform: translateY(0) rotateX(0);
}

.hero-subtitle {
  font-size: 18px;
  color: var(--text-secondary);
  margin-bottom: 8px;
  line-height: 1.8;
  opacity: 0;
  transform: translateY(15px);
  transition: opacity 0.7s ease 1.4s, transform 0.7s cubic-bezier(0.22, 1, 0.36, 1) 1.4s;
}

.hero-subtitle.visible {
  opacity: 1;
  transform: translateY(0);
}

.hero-tagline {
  font-size: 14px;
  color: var(--ink-light);
  letter-spacing: 3px;
  margin-bottom: 40px;
  opacity: 0;
  transform: translateY(10px);
  transition: opacity 0.7s ease 1.6s, transform 0.7s ease 1.6s;
}

.hero-tagline.visible {
  opacity: 1;
  transform: translateY(0);
}

/* 按钮 */
.hero-actions {
  display: flex;
  gap: 16px;
  justify-content: flex-start;
  opacity: 0;
  transform: translateY(20px);
  transition: opacity 0.7s ease 1.8s, transform 0.7s cubic-bezier(0.22, 1, 0.36, 1) 1.8s;
}

.hero-actions.visible {
  opacity: 1;
  transform: translateY(0);
}

.hero-auth-panel {
  width: 100%;
  margin: 0;
  opacity: 0;
  transform: translateY(20px);
  transition: opacity 0.7s ease 2s, transform 0.7s cubic-bezier(0.22, 1, 0.36, 1) 2s;
}

.hero-auth-panel.visible {
  opacity: 1;
  transform: translateY(0);
}

.btn-hero-primary {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 15px 40px;
  background: linear-gradient(135deg, var(--cinnabar), var(--cinnabar-light));
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 15px;
  letter-spacing: 2px;
  text-decoration: none;
  cursor: pointer;
  overflow: hidden;
  transition: transform 0.35s ease, box-shadow 0.35s ease;
}

.btn-hero-primary:hover {
  transform: translateY(-3px) scale(1.03);
  box-shadow: 0 8px 30px var(--cinnabar-glow), 0 0 40px var(--cinnabar-glow);
}

.btn-shimmer {
  position: absolute;
  top: 0; left: -100%;
  width: 100%; height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.25), transparent);
  animation: shimmer 3s ease-in-out infinite;
}

.btn-text {
  position: relative;
  z-index: 1;
}

.btn-hero-secondary {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 15px 40px;
  background: transparent;
  border: 1.5px solid var(--border-strong);
  color: var(--text-primary);
  border-radius: var(--radius-md);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 15px;
  letter-spacing: 2px;
  text-decoration: none;
  cursor: pointer;
  transition: var(--transition);
  position: relative;
  overflow: hidden;
}

.btn-hero-secondary::before {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, var(--indigo-glow), transparent);
  opacity: 0;
  transition: opacity 0.35s ease;
}

.btn-hero-secondary:hover {
  border-color: var(--indigo);
  color: var(--indigo);
  transform: translateY(-2px);
}

.btn-hero-secondary:hover::before {
  opacity: 1;
}

/* 笔触分割线 */
.hero-brush-line {
  margin-top: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  max-width: 500px;
  margin-left: auto;
  margin-right: auto;
  opacity: 0;
  transition: opacity 0.8s ease 2s;
}

.hero-brush-line.visible {
  opacity: 1;
}

.brush-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--cinnabar);
  opacity: 0.4;
  animation: dotPulse 2s ease-in-out infinite;
}

.brush-dot.right {
  animation-delay: 1s;
}

.brush-line-inner {
  flex: 1;
  height: 2px;
  background: linear-gradient(90deg,
    var(--cinnabar),
    var(--ink-faint) 40%,
    var(--ink-faint) 60%,
    var(--indigo)
  );
  opacity: 0.25;
  border-radius: 2px;
  animation: lineExpand 1.5s cubic-bezier(0.22, 1, 0.36, 1) 2s both;
}

/* ── 数据统计 ── */
.stats-bar {
  display: flex;
  justify-content: center;
  gap: 32px;
  padding: 28px 40px;
  margin: 32px auto;
  max-width: 860px;
  background: linear-gradient(135deg, var(--bg-card), rgba(255,252,245,0.95));
  border: 1px solid var(--border-color);
  border-radius: var(--radius-xl);
  position: relative;
  z-index: 1;
  opacity: 0;
  transform: translateY(25px);
  transition: opacity 0.7s ease, transform 0.7s cubic-bezier(0.22, 1, 0.36, 1);
  backdrop-filter: blur(12px);
  box-shadow: var(--shadow-sm);
}

.stats-bar.visible {
  opacity: 1;
  transform: translateY(0);
}

.stats-bar::before {
  content: '';
  position: absolute;
  top: -1px;
  left: 40px;
  right: 40px;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--cinnabar), var(--amber), var(--indigo), transparent);
  opacity: 0.4;
  border-radius: 2px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 12px;
  opacity: 0;
  transform: translateY(10px) scale(0.9);
  transition: opacity 0.5s ease, transform 0.5s cubic-bezier(0.22, 1, 0.36, 1);
}

.stats-bar.visible .stat-item {
  opacity: 1;
  transform: translateY(0) scale(1);
}

.stat-icon-ring {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  border: 2px solid var(--cinnabar);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  flex-shrink: 0;
}

.stat-icon-ring::after {
  content: '';
  position: absolute;
  inset: -4px;
  border-radius: 50%;
  border: 1px dashed var(--cinnabar);
  opacity: 0.2;
  animation: spinSlow 20s linear infinite;
}

.stat-icon {
  font-size: 16px;
  font-weight: 900;
  color: var(--cinnabar);
}

.stat-number {
  font-size: 26px;
  font-weight: 900;
  color: var(--ink-black);
  line-height: 1;
}

.stat-suffix {
  font-size: 13px;
  color: var(--ink-light);
  font-weight: 500;
  margin-left: 2px;
}

.stat-label {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
  letter-spacing: 1px;
}

/* ── 区间标题 ── */
.section-title {
  font-size: 30px;
  font-weight: 700;
  margin-bottom: 48px;
  letter-spacing: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  opacity: 0;
  transform: translateY(20px);
  transition: opacity 0.6s ease, transform 0.6s cubic-bezier(0.22, 1, 0.36, 1);
}

.section-title.visible {
  opacity: 1;
  transform: translateY(0);
}

.title-deco-line {
  display: inline-block;
  width: 60px;
  height: 2px;
  border-radius: 2px;
  opacity: 0;
  transition: width 0.8s ease 0.3s, opacity 0.6s ease 0.3s;
}

.title-deco-line.left {
  background: linear-gradient(90deg, transparent, var(--cinnabar));
}

.title-deco-line.right {
  background: linear-gradient(90deg, var(--indigo), transparent);
}

.section-title.visible .title-deco-line {
  opacity: 0.5;
}

/* ── Features ── */
.features {
  margin-top: 48px;
  position: relative;
  z-index: 1;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
}

.feature-card {
  position: relative;
  border-radius: var(--radius-lg);
  overflow: hidden;
  opacity: 0;
  transform: translateY(35px) scale(0.95);
  transition: opacity 0.6s ease,
              transform 0.5s cubic-bezier(0.22, 1, 0.36, 1);
  cursor: default;
}

.feature-card.visible {
  opacity: 1;
  transform: translateY(0) scale(1);
}

.feature-card:hover {
  transform: translateY(-8px) scale(1.02);
}

.card-bg-gradient {
  position: absolute;
  inset: 0;
  opacity: 0;
  transition: opacity 0.5s ease;
  z-index: 0;
}

.feature-card:hover .card-bg-gradient {
  opacity: 1;
}

.card-inner {
  position: relative;
  z-index: 1;
  text-align: center;
  padding: 36px 24px 32px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  transition: border-color 0.4s ease, box-shadow 0.4s ease;
}

.feature-card:hover .card-inner {
  border-color: var(--border-active);
  box-shadow: var(--shadow-md), 0 0 30px var(--cinnabar-glow);
}

.card-border-glow {
  position: absolute;
  inset: -1px;
  border-radius: var(--radius-lg);
  padding: 1px;
  background: linear-gradient(135deg, var(--cinnabar), transparent, var(--indigo));
  -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  opacity: 0;
  transition: opacity 0.5s ease;
  z-index: 2;
  pointer-events: none;
}

.feature-card:hover .card-border-glow {
  opacity: 0.6;
}

.feature-stamp-wrap {
  position: relative;
  display: inline-block;
  margin-bottom: 16px;
}

.feature-stamp {
  width: 50px;
  height: 50px;
  border: 2.5px solid var(--cinnabar);
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 900;
  color: var(--cinnabar);
  transform: rotate(-3deg);
  transition: all 0.4s cubic-bezier(0.22, 1, 0.36, 1);
  position: relative;
  z-index: 2;
}

.feature-stamp.active {
  background: var(--cinnabar);
  color: #fff;
  transform: rotate(0deg) scale(1.15);
  box-shadow: 0 4px 20px var(--cinnabar-glow);
}

.stamp-ring {
  position: absolute;
  inset: -8px;
  border-radius: 50%;
  border: 1.5px solid var(--cinnabar);
  opacity: 0;
  transition: opacity 0.3s ease;
}

.stamp-ring.active {
  opacity: 0.3;
  animation: ringPulse 1.5s ease-out infinite;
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

.feature-arrow {
  margin-top: 14px;
  font-size: 18px;
  color: var(--cinnabar);
  opacity: 0;
  transform: translateX(-8px);
  transition: all 0.35s ease;
}

.feature-card:hover .feature-arrow {
  opacity: 0.6;
  transform: translateX(0);
}

/* ── Workflow · Timeline ── */
.workflow {
  margin-top: 72px;
  text-align: center;
  position: relative;
  z-index: 1;
}

.workflow-timeline {
  position: relative;
  max-width: 700px;
  margin: 0 auto;
  padding: 20px 0 40px;
}

.timeline-track {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 50%;
  width: 2px;
  background: linear-gradient(180deg, var(--cinnabar), var(--ink-faint), var(--indigo));
  opacity: 0;
  transform: scaleY(0);
  transform-origin: top;
  transition: transform 1.2s cubic-bezier(0.22, 1, 0.36, 1) 0.2s,
              opacity 0.5s ease 0.2s;
}

.timeline-track.visible {
  opacity: 0.25;
  transform: scaleY(1);
}

.timeline-item {
  display: flex;
  align-items: flex-start;
  gap: 20px;
  margin-bottom: 32px;
  position: relative;
  opacity: 0;
  transition: opacity 0.5s ease, transform 0.5s cubic-bezier(0.22, 1, 0.36, 1);
}

.timeline-item.left {
  flex-direction: row;
  padding-right: 52%;
  transform: translateX(-30px);
}

.timeline-item.right {
  flex-direction: row-reverse;
  padding-left: 52%;
  transform: translateX(30px);
}

.timeline-item.visible {
  opacity: 1;
  transform: translateX(0);
}

.timeline-node {
  position: absolute;
  left: 50%;
  transform: translateX(-50%);
  z-index: 2;
}

.node-number {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: var(--rice-paper);
  border: 2.5px solid var(--cinnabar);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
  font-weight: 700;
  color: var(--cinnabar);
  transition: all 0.4s cubic-bezier(0.22, 1, 0.36, 1);
  position: relative;
  z-index: 2;
}

.timeline-item:hover .node-number {
  background: var(--cinnabar);
  color: #fff;
  transform: scale(1.15);
  box-shadow: 0 4px 20px var(--cinnabar-glow);
}

.node-pulse {
  position: absolute;
  inset: -6px;
  border-radius: 50%;
  border: 1.5px solid var(--cinnabar);
  opacity: 0;
  z-index: 1;
}

.timeline-item:hover .node-pulse {
  animation: ringPulse 1.5s ease-out infinite;
}

.timeline-card {
  text-align: left;
  padding: 18px 22px;
  flex: 1;
  transition: box-shadow 0.35s ease, border-color 0.35s ease;
}

.timeline-item:hover .timeline-card {
  box-shadow: var(--shadow-md);
  border-color: var(--border-active);
}

.timeline-card h4 {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 6px;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.timeline-card p {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.6;
}

/* ── 底部 CTA ── */
.bottom-cta {
  margin-top: 80px;
  position: relative;
  z-index: 1;
  opacity: 0;
  transform: translateY(25px);
  transition: opacity 0.7s ease, transform 0.7s cubic-bezier(0.22, 1, 0.36, 1);
}

.bottom-cta.visible {
  opacity: 1;
  transform: translateY(0);
}

.cta-content {
  text-align: center;
  padding: 56px 40px;
  border-radius: var(--radius-xl);
  background: linear-gradient(135deg, rgba(197,61,67,0.04), rgba(61,90,128,0.04));
  border: 1px solid var(--border-color);
  position: relative;
  overflow: hidden;
}

.cta-brush-bg {
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at 30% 50%, var(--cinnabar-glow), transparent 60%),
              radial-gradient(ellipse at 70% 50%, var(--indigo-glow), transparent 60%);
  opacity: 0.5;
  animation: ctaBgShift 8s ease-in-out infinite alternate;
}

.cta-title {
  font-size: 28px;
  font-weight: 700;
  margin-bottom: 12px;
  letter-spacing: 3px;
  position: relative;
}

.cta-desc {
  font-size: 15px;
  color: var(--text-secondary);
  margin-bottom: 28px;
  position: relative;
}

.cta-btn {
  position: relative;
}

/* ── Footer ── */
.home-footer {
  margin-top: 48px;
  text-align: center;
  position: relative;
  z-index: 1;
  opacity: 0;
  transform: translateY(10px);
  transition: opacity 0.6s ease 0.3s, transform 0.6s ease 0.3s;
}

.home-footer.visible {
  opacity: 1;
  transform: translateY(0);
}

.auth-modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(33, 33, 33, 0.36);
  backdrop-filter: blur(8px);
}

.auth-modal-card {
  width: min(560px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  position: relative;
}

.auth-modal-close {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 32px;
  height: 32px;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.9);
  color: var(--text-secondary);
  font-size: 24px;
  line-height: 1;
  cursor: pointer;
  z-index: 2;
  transition: var(--transition-fast);
}

.auth-modal-close:hover {
  color: var(--cinnabar);
  background: #fff;
}

.footer-brush {
  height: 1px;
  max-width: 180px;
  margin: 0 auto 16px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
}

.footer-text {
  font-size: 13px;
  color: var(--ink-faint);
  letter-spacing: 6px;
  animation: breathe 5s ease-in-out infinite;
}

/* ── Keyframes ── */

@keyframes sealGlow {
  0%, 100% { opacity: 0.4; transform: scale(1); }
  50% { opacity: 0.8; transform: scale(1.1); }
}

@keyframes shimmer {
  0% { left: -100%; }
  50%, 100% { left: 100%; }
}

@keyframes cloudFloat {
  0%, 100% { transform: translateX(0) translateY(0); }
  25% { transform: translateX(30px) translateY(-10px); }
  75% { transform: translateX(-20px) translateY(5px); }
}

@keyframes dotPulse {
  0%, 100% { opacity: 0.4; transform: scale(1); }
  50% { opacity: 0.8; transform: scale(1.4); }
}

@keyframes lineExpand {
  from { transform: scaleX(0); }
  to { transform: scaleX(1); }
}

@keyframes spinSlow {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@keyframes ringPulse {
  0% { opacity: 0.4; transform: scale(1); }
  100% { opacity: 0; transform: scale(1.8); }
}

@keyframes ctaBgShift {
  0% { transform: translateX(-10px); }
  100% { transform: translateX(10px); }
}

@keyframes breathe {
  0%, 100% { opacity: 0.4; letter-spacing: 6px; }
  50% { opacity: 0.7; letter-spacing: 8px; }
}

@keyframes washDrift {
  0%, 100% { transform: translate3d(0, 0, 0) scale(1); opacity: 0.55; }
  50% { transform: translate3d(16px, -10px, 0) scale(1.08); opacity: 0.75; }
}

@keyframes beamShift {
  from { transform: translateX(0) rotate(var(--beam-angle)); opacity: 0.12; }
  to { transform: translateX(24px) rotate(calc(var(--beam-angle) + 2deg)); opacity: 0.24; }
}

.auth-modal-enter-active,
.auth-modal-leave-active {
  transition: opacity 0.24s ease;
}

.auth-modal-enter-from,
.auth-modal-leave-to {
  opacity: 0;
}

/* ── 响应式 ── */
@media (max-width: 900px) {
  .hero-main {
    grid-template-columns: 1fr;
    gap: 24px;
  }
  .hero-copy {
    text-align: center;
  }
  .hero-seal-wrap {
    display: inline-block;
  }
  .hero-actions {
    justify-content: center;
  }
  .hero-auth-panel {
    width: min(520px, 100%);
    margin: 0 auto;
  }
  .feature-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .hero-title {
    font-size: 38px;
  }
  .timeline-item.left,
  .timeline-item.right {
    flex-direction: column;
    padding: 0 0 0 60px;
    transform: translateX(0);
  }
  .timeline-item.visible {
    transform: translateX(0);
  }
  .timeline-track {
    left: 22px;
  }
  .timeline-node {
    left: 22px;
    transform: translateX(-50%);
  }
  .stats-bar {
    gap: 20px;
    flex-wrap: wrap;
    padding: 24px;
  }
}

@media (max-width: 600px) {
  .home-page {
    padding: 0 20px 32px;
  }
  .deco-wash {
    filter: blur(42px);
    opacity: 0.6;
  }
  .deco-beam {
    width: 320px;
    opacity: 0.14;
  }
  .feature-grid {
    grid-template-columns: 1fr;
  }
  .hero-title {
    font-size: 30px;
    letter-spacing: 2px;
  }
  .stats-bar {
    gap: 16px;
  }
  .stat-number {
    font-size: 22px;
  }
  .section-title {
    font-size: 24px;
  }
}
</style>
