<template>
  <section class="card anim-2">
    <div class="card-title">
      <span class="icon-seal">档</span>
      个人信息
    </div>
    <div class="avatar-group">
      <div class="avatar-uploader" @click="triggerAvatarUpload">
        <img v-if="profile.avatar" :src="profile.avatar" class="avatar-preview" />
        <div v-else class="avatar-placeholder">
          <span>{{ profile.display_name?.charAt(0) || profile.username?.charAt(0) || 'U' }}</span>
        </div>
        <div class="avatar-overlay">
          <span>更换</span>
        </div>
      </div>
      <input type="file" ref="fileInput" class="hidden-input" accept="image/*" @change="handleAvatarChange" />
    </div>
    <div class="form-grid">
      <div class="form-group">
        <label>用户名</label>
        <input class="form-input" type="text" :value="profile.username" readonly style="opacity:0.6;">
      </div>
      <div class="form-group">
        <label>显示名称</label>
        <input class="form-input" type="text" v-model="form.display_name">
      </div>
      <div class="form-group">
        <label>邮箱</label>
        <input class="form-input" type="email" v-model="form.email">
      </div>
      <div class="form-group">
        <label>手机号</label>
        <input class="form-input" type="tel" v-model="form.phone">
      </div>
      <div class="form-group full-width">
        <label>个人简介</label>
        <textarea class="form-input" rows="3" v-model="form.bio"
          placeholder="介绍一下自己的教学理念..."></textarea>
      </div>
    </div>
    <div class="card-actions">
      <button class="btn btn-ghost" @click="resetForm">取消</button>
      <button class="btn btn-primary" @click="handleSave" :disabled="saving">
        {{ saving ? '保存中...' : '保存修改' }}
      </button>
    </div>
  </section>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'

const props = defineProps({
  profile: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['save', 'upload-avatar'])

const saving = ref(false)
const fileInput = ref(null)

const form = reactive({
  display_name: '',
  email: '',
  phone: '',
  bio: '',
})

// 同步 profile 到表单
watch(() => props.profile, (val) => {
  if (val) {
    Object.assign(form, {
      display_name: val.display_name || '',
      email: val.email || '',
      phone: val.phone || '',
      bio: val.bio || '',
    })
  }
}, { immediate: true, deep: true })

function resetForm() {
  Object.assign(form, {
    display_name: props.profile.display_name || '',
    email: props.profile.email || '',
    phone: props.profile.phone || '',
    bio: props.profile.bio || '',
  })
}

function triggerAvatarUpload() {
  if (fileInput.value) {
    fileInput.value.click()
  }
}

async function handleAvatarChange(event) {
  const file = event.target.files[0]
  if (!file) return

  const formData = new FormData()
  formData.append('file', file)

  saving.value = true
  try {
    emit('upload-avatar', formData)
  } finally {
    event.target.value = ''
    saving.value = false
  }
}

async function handleSave() {
  saving.value = true
  try {
    await emit('save', { ...form })
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
/* ===== 卡片 ===== */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  padding: 28px 32px;
  transition: var(--transition);
  position: relative;
  margin-bottom: 24px;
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

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 2px;
  margin-bottom: 20px;
  color: var(--ink-black);
}

.card-title .icon-seal {
  width: 24px;
  height: 24px;
  border: 2px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  color: var(--cinnabar);
  font-weight: 700;
  transform: rotate(-3deg);
}

.card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 18px;
}

/* ===== 表单 ===== */
.avatar-group {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 24px;
}

.avatar-uploader {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: var(--bg-input, #FFFCF5);
  border: 2px dashed var(--border-color);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transition: var(--transition);
}

.avatar-uploader:hover {
  border-color: var(--cinnabar);
}

.avatar-preview {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-placeholder {
  font-size: 32px;
  color: var(--cinnabar);
  font-weight: 700;
  font-family: var(--font-display);
}

.avatar-overlay {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  background: rgba(0, 0, 0, 0.5);
  color: white;
  font-size: 11px;
  padding: 4px 0;
  text-align: center;
  opacity: 0;
  transition: opacity 0.3s;
}

.avatar-uploader:hover .avatar-overlay {
  opacity: 1;
}

.hidden-input {
  display: none;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group.full-width {
  grid-column: span 2;
}

.form-group label {
  font-size: 12px;
  color: var(--text-muted);
  letter-spacing: 2px;
  font-weight: 700;
}

.form-input {
  padding: 10px 14px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm, 6px);
  background: var(--bg-input, #FFFCF5);
  font-family: var(--font-body);
  font-size: 14px;
  color: var(--text-primary);
  transition: var(--transition);
  outline: none;
}

.form-input:focus {
  border-color: var(--cinnabar);
  box-shadow: 0 0 0 3px var(--cinnabar-glow);
}

.form-input:hover {
  border-color: var(--border-strong);
}

textarea.form-input {
  resize: vertical;
  min-height: 80px;
}

/* ===== 按钮 ===== */
.btn {
  border: none;
  padding: 8px 24px;
  border-radius: var(--radius-sm, 6px);
  font-family: var(--font-body);
  font-weight: 700;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  letter-spacing: 2px;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-primary {
  background: var(--cinnabar);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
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

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-2 { animation: fadeInUp 0.6s 0.15s ease both; }

/* ===== 响应式 ===== */
@media (max-width: 700px) {
  .form-grid { grid-template-columns: 1fr; }
  .form-group.full-width { grid-column: span 1; }
}
</style>
