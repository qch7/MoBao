<template>
  <div class="login-page">
    <div class="login-card glass-card">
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
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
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
    router.push('/')
  } catch (e) {
    const msg = e.response?.data?.detail || '操作失败，请重试'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-body);
  padding: 20px;
}

.login-card {
  width: 400px;
  max-width: 100%;
  padding: 40px 36px;
  animation: fadeIn 0.5s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.login-header {
  text-align: center;
  margin-bottom: 32px;
}

.login-seal {
  width: 60px;
  height: 60px;
  border: 3px solid var(--cinnabar);
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 28px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  margin-bottom: 16px;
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
  font-size: 24px;
  color: var(--ink-black);
  letter-spacing: 4px;
  margin: 0 0 4px;
}

.login-subtitle {
  color: var(--text-muted);
  font-size: 13px;
  letter-spacing: 2px;
}

/* 切换标签 */
.login-tabs {
  display: flex;
  gap: 0;
  margin-bottom: 24px;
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
  transition: var(--transition);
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
  gap: 18px;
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
  margin-top: 8px;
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
  margin-top: 28px;
  text-align: center;
}

.login-ornament {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin-bottom: 14px;
}

.login-hint {
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 4px;
}
</style>
