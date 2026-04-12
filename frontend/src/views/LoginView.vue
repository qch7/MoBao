<template>
  <div class="login-panel glass-card">
    <div class="login-header">
      <div class="login-seal">墨</div>
      <h2 class="serif">墨韵书卷</h2>
      <p class="login-subtitle">AI 教学智能体</p>
    </div>

    <div class="login-tabs" role="tablist" aria-label="登录注册切换">
      <button
        role="tab"
        :aria-selected="mode === 'login'"
        :class="{ active: mode === 'login' }"
        @click="mode = 'login'"
      >
        登录
      </button>
      <button
        role="tab"
        :aria-selected="mode === 'register'"
        :class="{ active: mode === 'register' }"
        @click="mode = 'register'"
      >
        注册
      </button>
    </div>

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
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElNotification } from 'element-plus'
import { Lock, User } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const mode = ref('login')
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
  displayName: '',
})

// ── 每日运势 / 彩蛋 ──

const fortunes = [
  '今日，忌忘记保存',
  '今日，宜整理教案',
  '今日，忌熬夜备课',
  '今日，宜喝杯咖啡',
  '今日，忌焦躁',
  '今日，宜学习新技术',
  '今日，忌拖延症发作',
  '今日，宜完成一个小目标',
  '今日，忌不吃东西',
  '今日，宜讲新课',
]

const easterEggs = {
  friday: '周五快乐！今天是摸鱼的好日子，建议早点下班，放松一下～',
  weekend: '周末到了！好好休息，充电准备下周的工作～',
}

const generateFortune = () => {
  const today = new Date().toDateString()
  const lastDate = localStorage.getItem('last_fortune_date')

  if (lastDate !== today) {
    let fortune = ''
    const dayOfWeek = new Date().getDay()

    if (dayOfWeek === 5) {
      fortune = easterEggs.friday
    } else if (dayOfWeek === 0 || dayOfWeek === 6) {
      fortune = easterEggs.weekend
    } else {
      fortune = fortunes[Math.floor(Math.random() * fortunes.length)]
    }

    localStorage.setItem('today_fortune', fortune)
    localStorage.setItem('last_fortune_date', today)
    return fortune
  }

  return localStorage.getItem('today_fortune') || '今日运势已生成'
}

const showFortune = () => {
  const fortune = generateFortune()
  const dayOfWeek = new Date().getDay()
  const isSpecial = dayOfWeek === 0 || dayOfWeek === 5 || dayOfWeek === 6
  const sealChar = isSpecial ? '彩' : '运'
  const titleText = isSpecial ? '今日彩蛋' : '今日运势'

  ElNotification({
    title: '',
    dangerouslyUseHTMLString: true,
    message: `
      <div class="fortune-body">
        <div class="fortune-header">
          <div class="fortune-seal">${sealChar}</div>
          <div class="fortune-title-group">
            <div class="fortune-title">${titleText}</div>
            <div class="fortune-date">${new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })}</div>
          </div>
        </div>
        <div class="fortune-divider"></div>
        <p class="fortune-text">${fortune}</p>
        <div class="fortune-footer">墨韵书卷 · 笔墨丹青</div>
      </div>
    `,
    duration: 8000,
    position: 'top-right',
    offset: 24,
    customClass: 'fortune-notification',
    showClose: true,
  })
}

// ── 登录/注册 ──

const handleSubmit = async () => {
  if (!form.username.trim()) {
    ElMessage.warning('请填写用户名')
    return
  }
  if (!form.password.trim()) {
    ElMessage.warning('请填写密码')
    return
  }
  if (mode.value === 'register' && form.password.length < 6) {
    ElMessage.warning('密码长度至少 6 位')
    return
  }

  loading.value = true
  try {
    if (mode.value === 'login') {
      await authStore.login(form.username, form.password)
      ElMessage.success('登录成功')
      showFortune()
    } else {
      await authStore.register(form.username, form.password, form.displayName)
      ElMessage.success('注册成功')
    }
    router.push('/lobby')
  } catch (error) {
    const msg = error.response?.data?.detail || '操作失败，请重试'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-panel {
  width: min(460px, 100%);
  padding: 32px 30px;
  margin: 0 auto;
}

.login-header {
  text-align: center;
  margin-bottom: 22px;
}

.login-seal {
  width: 52px;
  height: 52px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 24px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  margin-bottom: 12px;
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

.login-header h2 {
  font-size: 22px;
  color: var(--ink-black);
  letter-spacing: 2px;
  margin: 0 0 4px;
}

.login-subtitle {
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 1px;
}

.login-tabs {
  display: flex;
  margin-bottom: 20px;
  border-bottom: 1px solid var(--border-color);
}

.login-tabs button {
  flex: 1;
  padding: 10px 0;
  border: none;
  background: none;
  font-family: var(--font-body);
  font-size: 14px;
  color: var(--text-secondary);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: var(--transition-fast);
}

.login-tabs button.active {
  color: var(--cinnabar);
  border-bottom-color: var(--cinnabar);
  font-weight: 700;
}

.login-tabs button:hover {
  color: var(--cinnabar);
}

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
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
  font-weight: 700 !important;
  letter-spacing: 2px;
}

.login-footer {
  margin-top: 22px;
  text-align: center;
}

.login-ornament {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin-bottom: 10px;
}

.login-hint {
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 2px;
}

@media (max-width: 600px) {
  .login-panel {
    padding: 24px 18px;
  }

  .login-header h2 {
    font-size: 20px;
  }
}
</style>
