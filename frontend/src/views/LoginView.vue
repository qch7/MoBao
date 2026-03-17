<template>
  <div class="landing-page">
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
          <button class="btn-primary hero-btn" @click="showModal = true">
            开始使用
          </button>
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

    <!-- 底部装饰 -->
    <footer class="landing-footer">
      <div class="footer-ornament"></div>
      <p class="footer-text serif">笔墨丹青 · 教学相长</p>
    </footer>

    <!-- 登录模态弹窗 -->
    <Transition name="modal">
      <div v-if="showModal" class="modal-overlay" @click.self="showModal = false">
        <div class="modal-card glass-card">
          <!-- 关闭按钮 -->
          <button class="modal-close" @click="showModal = false">&times;</button>

          <!-- 印章 Logo -->
          <div class="login-header">
            <div class="login-seal">墨</div>
            <h1 class="serif">墨韵书卷</h1>
            <p class="login-subtitle">AI教学智能体</p>
          </div>

          <!-- 切换标签 -->
          <div class="login-tabs">
            <button
              :class="{ active: mode === 'login' }"
              @click="mode = 'login'"
            >登录</button>
            <button
              :class="{ active: mode === 'register' }"
              @click="mode = 'register'"
            >注册</button>
          </div>

          <!-- 表单 -->
          <form @submit.prevent="handleSubmit" class="login-form">
            <div class="form-group">
              <label class="serif">用户名</label>
              <el-input
                v-model="form.username"
                placeholder="请输入用户名"
                size="large"
                :prefix-icon="User"
              />
            </div>

            <div v-if="mode === 'register'" class="form-group">
              <label class="serif">显示名称</label>
              <el-input
                v-model="form.displayName"
                placeholder="可选，默认与用户名相同"
                size="large"
              />
            </div>

            <div class="form-group">
              <label class="serif">密码</label>
              <el-input
                v-model="form.password"
                type="password"
                placeholder="请输入密码"
                size="large"
                :prefix-icon="Lock"
                show-password
              />
            </div>

            <el-button
              type="primary"
              native-type="submit"
              size="large"
              :loading="loading"
              class="submit-btn"
            >
              {{ mode === 'login' ? '登录' : '注册' }}
            </el-button>
          </form>

          <div class="login-footer">
            <div class="login-ornament"></div>
            <p class="login-hint serif">笔墨丹青 · 教学相长</p>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const showModal = ref(false)
const mode = ref('login')
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
  displayName: '',
})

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

const handleSubmit = async () => {
  if (!form.username.trim() || !form.password.trim()) {
    ElMessage.warning('请填写用户名和密码')
    return
  }

  loading.value = true
  try {
    if (mode.value === 'login') {
      await authStore.login(form.username, form.password)
      ElMessage.success('登录成功')
    } else {
      await authStore.register(form.username, form.password, form.displayName)
      ElMessage.success('注册成功')
    }
    router.push('/lobby')
  } catch (e) {
    const msg = e.response?.data?.detail || '操作失败，请重试'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* ══════════════════════════════════════
   Landing Page · 全屏着陆页
   ══════════════════════════════════════ */
.landing-page {
  min-height: 100vh;
  padding: 0 48px 64px;
  position: relative;
  overflow-x: hidden;
  background: var(--bg-body);
}

/* ── 水墨背景 ── */
.ink-bg {
  position: fixed;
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

@keyframes float {
  0%, 100% { transform: translate(0, 0); }
  50% { transform: translate(20px, -20px); }
}

/* ── Hero ── */
.hero {
  position: relative;
  padding: 100px 0 48px;
  text-align: center;
  z-index: 1;
}

.hero-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 32px;
  color: var(--cinnabar);
  margin-bottom: 28px;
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
  margin-bottom: 44px;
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
  padding: 16px 48px;
  font-size: 16px;
  text-decoration: none;
  letter-spacing: 3px;
  font-weight: 700;
  border: none;
  cursor: pointer;
  background: var(--cinnabar);
  color: #fff;
  border-radius: var(--radius-sm, 8px);
  transition: all 0.3s ease;
  box-shadow: 0 4px 20px rgba(197, 61, 67, 0.3);
}

.hero-btn:hover {
  background: var(--cinnabar-light, #d44a50);
  transform: translateY(-2px);
  box-shadow: 0 6px 28px rgba(197, 61, 67, 0.4);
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
  max-width: 960px;
  margin-left: auto;
  margin-right: auto;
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
  transition: all 0.3s ease;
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
  transition: all 0.3s ease;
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
  transition: all 0.3s ease;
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
  transition: all 0.3s ease;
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

/* ── Footer ── */
.landing-footer {
  margin-top: 72px;
  text-align: center;
  position: relative;
  z-index: 1;
  padding-bottom: 24px;
}

.footer-ornament {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin-bottom: 16px;
  max-width: 400px;
  margin-left: auto;
  margin-right: auto;
}

.footer-text {
  color: var(--text-muted);
  font-size: 13px;
  letter-spacing: 4px;
}

/* ══════════════════════════════════════
   Modal · 登录弹窗
   ══════════════════════════════════════ */
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.modal-card {
  position: relative;
  width: 420px;
  max-width: calc(100% - 40px);
  max-height: calc(100vh - 60px);
  overflow-y: auto;
  padding: 40px 36px;
  animation: modalSlideIn 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

@keyframes modalSlideIn {
  from {
    opacity: 0;
    transform: translateY(24px) scale(0.96);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.modal-close {
  position: absolute;
  top: 14px;
  right: 18px;
  width: 32px;
  height: 32px;
  border: none;
  background: none;
  font-size: 24px;
  color: var(--text-muted);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  transition: all 0.2s ease;
  line-height: 1;
}

.modal-close:hover {
  background: rgba(197, 61, 67, 0.08);
  color: var(--cinnabar);
}

/* ── Login Card 内部 ── */
.login-header {
  text-align: center;
  margin-bottom: 28px;
}

.login-seal {
  width: 56px;
  height: 56px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 26px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  margin-bottom: 14px;
  position: relative;
}

.login-seal::before {
  content: '';
  position: absolute;
  inset: 3px;
  border: 1px solid var(--cinnabar);
  border-radius: 4px;
  opacity: 0.3;
}

.login-header h1 {
  font-size: 22px;
  color: var(--ink-black);
  letter-spacing: 4px;
  margin: 0 0 4px;
}

.login-subtitle {
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 2px;
}

/* 切换标签 */
.login-tabs {
  display: flex;
  gap: 0;
  margin-bottom: 22px;
  border-bottom: 1px solid var(--border-color);
}

.login-tabs button {
  flex: 1;
  padding: 10px 0;
  border: none;
  background: none;
  font-family: var(--font-body);
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.25s ease;
  border-bottom: 2px solid transparent;
  letter-spacing: 2px;
}

.login-tabs button.active {
  color: var(--cinnabar);
  border-bottom-color: var(--cinnabar);
  font-weight: 700;
}

.login-tabs button:hover {
  color: var(--cinnabar);
}

/* 表单 */
.login-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group label {
  display: block;
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-black);
  margin-bottom: 6px;
  letter-spacing: 1px;
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
  background: var(--cinnabar) !important;
  border-color: var(--cinnabar) !important;
  font-weight: 700 !important;
  font-size: 15px !important;
  letter-spacing: 4px;
  height: 44px;
}

.submit-btn:hover {
  background: var(--cinnabar-light) !important;
  border-color: var(--cinnabar-light) !important;
}

/* 底部装饰 */
.login-footer {
  margin-top: 24px;
  text-align: center;
}

.login-ornament {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin-bottom: 12px;
}

.login-hint {
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 4px;
}

/* ── Modal Transition ── */
.modal-enter-active {
  transition: opacity 0.3s ease;
}
.modal-leave-active {
  transition: opacity 0.2s ease;
}
.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
.modal-enter-from .modal-card {
  transform: translateY(24px) scale(0.96);
}
.modal-leave-to .modal-card {
  transform: translateY(12px) scale(0.98);
}

/* ── 响应式 ── */
@media (max-width: 960px) {
  .landing-page {
    padding: 0 24px 48px;
  }
  .hero {
    padding: 60px 0 36px;
  }
  .hero-title {
    font-size: 36px;
  }
  .feature-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .workflow-steps {
    flex-wrap: wrap;
    gap: 24px;
    justify-content: center;
  }
  .scroll-track { display: none; }
}

@media (max-width: 600px) {
  .landing-page {
    padding: 0 16px 36px;
  }
  .hero-title {
    font-size: 28px;
  }
  .feature-grid {
    grid-template-columns: 1fr;
  }
  .hero-btn {
    padding: 14px 32px;
    font-size: 15px;
  }
}
</style>
