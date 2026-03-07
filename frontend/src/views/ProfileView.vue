<template>
  <div class="profile-page">
    <!-- 页面标题 -->
    <div class="profile-header">
      <h1 class="serif">个人中心</h1>
      <p class="subtitle">完善您的身份卡，让AI更了解您的教学风格</p>
    </div>

    <div class="profile-container">
      <!-- 左侧：身份卡预览 -->
      <aside class="profile-card-preview">
        <div class="card-wrapper" :class="{ 'is-edited': isEdited }">
          <div class="card-header">
            <div class="avatar-section">
              <img 
                v-if="profile.avatar_url" 
                :src="profile.avatar_url" 
                :alt="profile.display_name"
                class="avatar"
              />
              <div v-else class="avatar-placeholder">
                {{ profile.display_name?.charAt(0) || '教' }}
              </div>
              <span v-if="isEdited" class="edit-badge">编辑中</span>
            </div>
          </div>

          <div class="card-body">
            <h3 class="teacher-name serif">{{ profile.display_name || '未设置' }}</h3>
            <div class="teacher-meta">
              <span v-if="profile.school" class="meta-item">
                <i class="icon">🏫</i>{{ profile.school }}
              </span>
              <span v-if="profile.subjects?.length" class="meta-item">
                <i class="icon">📚</i>{{ profile.subjects.join(' / ') }}
              </span>
              <span v-if="profile.teaching_experience" class="meta-item">
                <i class="icon">✏️</i>{{ profile.teaching_experience }}年教龄
              </span>
            </div>

            <div v-if="profile.teaching_style" class="teaching-style">
              <p class="label">教学风格</p>
              <p class="content">{{ profile.teaching_style }}</p>
            </div>

            <div class="grade-subjects">
              <div v-if="profile.grade_levels?.length" class="item">
                <span class="label">年级</span>
                <div class="tags">
                  <span v-for="grade in profile.grade_levels" :key="grade" class="tag">
                    {{ grade }}
                  </span>
                </div>
              </div>
              <div v-if="profile.subjects?.length" class="item">
                <span class="label">学科</span>
                <div class="tags">
                  <span v-for="subject in profile.subjects" :key="subject" class="tag subject-tag">
                    {{ subject }}
                  </span>
                </div>
              </div>
            </div>

            <div v-if="profile.certifications?.length" class="certifications">
              <span class="label">资格认证</span>
              <div class="certs">
                <span v-for="cert in profile.certifications" :key="cert" class="cert-badge">
                  🏆 {{ cert }}
                </span>
              </div>
            </div>

            <div class="card-footer">
              <span class="update-time">最近更新: {{ formatDate(profile.updated_at) }}</span>
            </div>
          </div>
        </div>
      </aside>

      <!-- 右侧：编辑表单 -->
      <main class="profile-editor">
        <div class="editor-section">
          <h2 class="section-title">基本信息</h2>
          
          <div class="form-group">
            <label>显示名称 <span class="required">*</span></label>
            <input
              v-model="formData.display_name"
              type="text"
              placeholder="请输入您的显示名称"
              class="form-input"
              @input="markEdited"
            />
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>性别</label>
              <select v-model="formData.gender" class="form-input" @input="markEdited">
                <option value="">未设置</option>
                <option value="男">男</option>
                <option value="女">女</option>
                <option value="其他">其他</option>
              </select>
            </div>

            <div class="form-group">
              <label>年龄</label>
              <input
                v-model.number="formData.age"
                type="number"
                placeholder="请输入年龄"
                min="18"
                max="100"
                class="form-input"
                @input="markEdited"
              />
            </div>
          </div>

          <div class="form-group">
            <label>个人简介</label>
            <textarea
              v-model="formData.bio"
              placeholder="介绍一下您自己..."
              rows="3"
              class="form-input"
              @input="markEdited"
            ></textarea>
          </div>

          <div class="form-group">
            <label>头像URL</label>
            <input
              v-model="formData.avatar_url"
              type="url"
              placeholder="https://..."
              class="form-input"
              @input="markEdited"
            />
          </div>
        </div>

        <div class="editor-section">
          <h2 class="section-title">教学信息</h2>

          <div class="form-group">
            <label>所属学校</label>
            <input
              v-model="formData.school"
              type="text"
              placeholder="例如：北京中学"
              class="form-input"
              @input="markEdited"
            />
          </div>

          <div class="form-group">
            <label>所属部门</label>
            <input
              v-model="formData.department"
              type="text"
              placeholder="例如：数学组"
              class="form-input"
              @input="markEdited"
            />
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>教学年限</label>
              <input
                v-model.number="formData.teaching_experience"
                type="number"
                placeholder="年"
                min="0"
                max="60"
                class="form-input"
                @input="markEdited"
              />
            </div>

            <div class="form-group">
              <label>教授年级 <span class="required">*</span></label>
              <div class="multi-select">
                <label v-for="grade in gradeOptions" :key="grade" class="checkbox-label">
                  <input
                    type="checkbox"
                    :value="grade"
                    :checked="formData.grade_levels?.includes(grade)"
                    @change="toggleMultiSelect('grade_levels', grade)"
                  />
                  {{ grade }}
                </label>
              </div>
            </div>
          </div>

          <div class="form-group">
            <label>教授学科 <span class="required">*</span></label>
            <div class="multi-select">
              <label v-for="subject in subjectOptions" :key="subject" class="checkbox-label">
                <input
                  type="checkbox"
                  :value="subject"
                  :checked="formData.subjects?.includes(subject)"
                  @change="toggleMultiSelect('subjects', subject)"
                />
                {{ subject }}
              </label>
            </div>
          </div>

          <div class="form-group">
            <label>教学风格</label>
            <textarea
              v-model="formData.teaching_style"
              placeholder="描述您的教学风格和特点，帮助AI更好地理解您的需求..."
              rows="4"
              class="form-input"
              @input="markEdited"
            ></textarea>
          </div>

          <div class="form-group">
            <label>资格认证</label>
            <div class="cert-input-group">
              <div v-for="(cert, i) in formData.certifications || []" :key="i" class="cert-item">
                <input
                  v-model="formData.certifications[i]"
                  type="text"
                  placeholder="例如：高级教师"
                  class="form-input cert-input"
                  @input="markEdited"
                />
                <button
                  @click="removeCert(i)"
                  class="btn-remove"
                  type="button"
                >
                  ✕
                </button>
              </div>
              <button
                @click="addCert"
                class="btn-add-cert"
                type="button"
              >
                + 添加认证
              </button>
            </div>
          </div>
        </div>

        <!-- 联系方式 -->
        <div class="editor-section">
          <h2 class="section-title">联系方式</h2>
          
          <div class="form-group">
            <label>电话</label>
            <input
              v-model="formData.phone"
              type="tel"
              placeholder="例如：13800138000"
              class="form-input"
              @input="markEdited"
            />
          </div>
        </div>

        <!-- 操作按钮 -->
        <div class="form-actions">
          <button
            @click="saveProfile"
            :disabled="!isEdited || isSaving"
            class="btn btn-primary"
          >
            <span v-if="!isSaving">保存修改</span>
            <span v-else>保存中...</span>
          </button>
          <button
            @click="resetForm"
            :disabled="!isEdited"
            class="btn btn-secondary"
          >
            取消编辑
          </button>
        </div>

        <!-- 提示信息 -->
        <div v-if="successMessage" class="message message-success">
          ✓ {{ successMessage }}
        </div>
        <div v-if="errorMessage" class="message message-error">
          ✕ {{ errorMessage }}
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { userApi } from '@/api'

// 状态
const profile = reactive({
  id: '',
  username: '',
  display_name: '',
  gender: '',
  age: null,
  grade_levels: [],
  subjects: [],
  teaching_style: '',
  bio: '',
  avatar_url: '',
  phone: '',
  school: '',
  department: '',
  teaching_experience: null,
  certifications: [],
  created_at: null,
  updated_at: null,
})

const formData = reactive({
  display_name: '',
  gender: '',
  age: null,
  grade_levels: [],
  subjects: [],
  teaching_style: '',
  bio: '',
  avatar_url: '',
  phone: '',
  school: '',
  department: '',
  teaching_experience: null,
  certifications: [],
})

const isEdited = ref(false)
const isSaving = ref(false)
const successMessage = ref('')
const errorMessage = ref('')

// 选项
const gradeOptions = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '初一', '初二', '初三', '高一', '高二', '高三']
const subjectOptions = ['语文', '数学', '英语', '物理', '化学', '生物', '历史', '地理', '政治', '音乐', '美术', '体育', '信息技术', '心理健康', '劳动实践']

// 方法
const loadProfile = async () => {
  try {
    const response = await userApi.getProfile()
    const data = response.data
    
    // 更新 profile
    Object.assign(profile, data)
    
    // 复制到 formData
    Object.assign(formData, data)
    
    isEdited.value = false
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '加载个人信息失败'
    console.error('加载个人信息错误:', error)
  }
}

const markEdited = () => {
  isEdited.value = true
  successMessage.value = ''
  errorMessage.value = ''
}

const toggleMultiSelect = (field, value) => {
  if (!formData[field]) {
    formData[field] = []
  }
  
  const index = formData[field].indexOf(value)
  if (index > -1) {
    formData[field].splice(index, 1)
  } else {
    formData[field].push(value)
  }
  
  markEdited()
}

const addCert = () => {
  if (!formData.certifications) {
    formData.certifications = []
  }
  formData.certifications.push('')
  markEdited()
}

const removeCert = (index) => {
  formData.certifications.splice(index, 1)
  markEdited()
}

const saveProfile = async () => {
  // 验证必填字段
  if (!formData.display_name?.trim()) {
    errorMessage.value = '请输入显示名称'
    return
  }

  if (!formData.grade_levels?.length) {
    errorMessage.value = '请选择至少一个教授年级'
    return
  }

  if (!formData.subjects?.length) {
    errorMessage.value = '请选择至少一个教授学科'
    return
  }

  isSaving.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    // 过滤空的认证
    const certifications = formData.certifications?.filter(c => c.trim()) || []

    const response = await userApi.updateProfile({
      display_name: formData.display_name,
      gender: formData.gender || null,
      age: formData.age || null,
      grade_levels: formData.grade_levels,
      subjects: formData.subjects,
      teaching_style: formData.teaching_style || null,
      bio: formData.bio || null,
      avatar_url: formData.avatar_url || null,
      phone: formData.phone || null,
      school: formData.school || null,
      department: formData.department || null,
      teaching_experience: formData.teaching_experience || null,
      certifications: certifications,
    })

    // 更新 profile
    Object.assign(profile, response.data)
    Object.assign(formData, response.data)
    
    isEdited.value = false
    successMessage.value = '个人信息已保存'
    
    // 触发事件通知 UserCard 更新
    window.dispatchEvent(new Event('profile-updated'))
    
    setTimeout(() => {
      successMessage.value = ''
    }, 3000)
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '保存失败，请重试'
    console.error('保存个人信息错误:', error)
  } finally {
    isSaving.value = false
  }
}

const resetForm = () => {
  Object.assign(formData, profile)
  isEdited.value = false
  successMessage.value = ''
  errorMessage.value = ''
}

const formatDate = (dateString) => {
  if (!dateString) return '暂无'
  try {
    return new Date(dateString).toLocaleDateString('zh-CN')
  } catch {
    return dateString
  }
}

// 生命周期
onMounted(() => {
  loadProfile()
})
</script>

<style scoped>
.profile-page {
  min-height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
  padding: 2rem;
}

.profile-header {
  max-width: 1400px;
  margin: 0 auto 2rem;
  text-align: center;
  animation: fadeInDown 0.6s ease;
}

.profile-header h1 {
  font-size: 2.5rem;
  color: #2c3e50;
  margin-bottom: 0.5rem;
  letter-spacing: 2px;
}

.subtitle {
  font-size: 1rem;
  color: #7f8c8d;
  font-weight: 300;
}

.profile-container {
  max-width: 1400px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 2rem;
  animation: fadeInUp 0.6s ease;
}

/* 身份卡预览 */
.profile-card-preview {
  position: sticky;
  top: 2rem;
  height: fit-content;
}

.card-wrapper {
  background: var(--bg-sidebar);
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  transition: all 0.3s ease;
  border: 2px solid transparent;
}

.card-wrapper.is-edited {
  border-color: #f39c12;
  box-shadow: 0 8px 32px rgba(243, 156, 18, 0.2);
}

.card-header {
  background: var(--parchment);
  padding: 2rem;
  position: relative;
  min-height: 120px;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.avatar-section {
  position: relative;
  margin-bottom: 1rem;
}

.avatar,
.avatar-placeholder {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
  font-size: 2rem;
  border: 4px solid white;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.avatar {
  object-fit: cover;
}

.avatar-placeholder {
  background: var(--cinnabar);
  color: white;
}

.edit-badge {
  position: absolute;
  top: 0;
  right: 0;
  background: #f39c12;
  color: white;
  padding: 0.25rem 0.75rem;
  border-radius: 12px;
  font-size: 0.75rem;
  font-weight: bold;
}

.card-body {
  padding: 2rem;
}

.teacher-name {
  font-size: 1.5rem;
  color: #2c3e50;
  margin-bottom: 0.5rem;
}

.teacher-meta {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-bottom: 1.5rem;
  font-size: 0.9rem;
  color: #7f8c8d;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.icon {
  font-size: 1.1rem;
}

.teaching-style {
  margin-bottom: 1.5rem;
  padding: 1rem;
  background: #f8f9fa;
  border-radius: 8px;
  border-left: 3px solid var(--cinnabar);
}

.teaching-style .label {
  font-weight: 600;
  color: #2c3e50;
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}

.teaching-style .content {
  color: #555;
  line-height: 1.6;
  font-size: 0.9rem;
}

.grade-subjects {
  margin-bottom: 1.5rem;
}

.grade-subjects .item {
  margin-bottom: 1rem;
}

.label {
  display: block;
  font-weight: 600;
  color: #2c3e50;
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.tag {
  display: inline-block;
  padding: 0.4rem 0.8rem;
  background: #e3f2fd;
  color: #1976d2;
  border-radius: 16px;
  font-size: 0.85rem;
  font-weight: 500;
}

.tag.subject-tag {
  background: #f3e5f5;
  color: #7b1fa2;
}

.certifications {
  margin-bottom: 1rem;
}

.certs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.cert-badge {
  display: inline-block;
  padding: 0.4rem 0.8rem;
  background: #fff3e0;
  color: #e65100;
  border-radius: 16px;
  font-size: 0.85rem;
  font-weight: 500;
}

.card-footer {
  text-align: center;
  padding-top: 1rem;
  border-top: 1px solid #ecf0f1;
  font-size: 0.8rem;
  color: #95a5a6;
}

.update-time {
  display: block;
}

/* 编辑表单 */
.profile-editor {
  background: white;
  border-radius: 16px;
  padding: 2rem;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
}

.editor-section {
  margin-bottom: 2rem;
}

.editor-section:last-of-type {
  margin-bottom: 1.5rem;
}

.section-title {
  font-size: 1.25rem;
  color: #2c3e50;
  margin-bottom: 1.5rem;
  padding-bottom: 0.5rem;
  border-bottom: 2px solid #ecf0f1;
}

.form-group {
  margin-bottom: 1.5rem;
}

.required {
  color: #e74c3c;
  font-weight: bold;
}

.form-input,
select,
textarea {
  width: 100%;
  padding: 0.75rem 1rem;
  border: 1px solid #ddd;
  border-radius: 8px;
  font-size: 1rem;
  font-family: inherit;
  transition: all 0.3s ease;
}

.form-input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: var(--cinnabar);
  box-shadow: 0 0 0 3px rgba(197, 61, 67, 0.1);
}

textarea {
  resize: vertical;
  min-height: 100px;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.5rem;
}

.multi-select {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  padding: 1rem;
  background: #f8f9fa;
  border-radius: 8px;
  border: 1px solid #ecf0f1;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  font-size: 0.95rem;
  user-select: none;
}

.checkbox-label input[type="checkbox"] {
  width: auto;
  cursor: pointer;
  accent-color: var(--cinnabar);
}

/* 认证输入 */
.cert-input-group {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.cert-item {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}

.cert-input {
  flex: 1;
}

.btn-remove {
  padding: 0.75rem 1rem;
  background: #e74c3c;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 1rem;
  transition: background 0.3s ease;
  min-width: 44px;
}

.btn-remove:hover {
  background: #c0392b;
}

.btn-add-cert {
  padding: 0.75rem 1rem;
  background: #27ae60;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.95rem;
  transition: background 0.3s ease;
  text-align: center;
}

.btn-add-cert:hover {
  background: #229954;
}

/* 操作按钮 */
.form-actions {
  display: flex;
  gap: 1rem;
  margin: 2rem 0 1.5rem;
}

.btn {
  flex: 1;
  padding: 0.875rem 1.5rem;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.3s ease;
  text-transform: none;
}

.btn-primary {
  background: var(--cinnabar);
  color: white;
}

.btn-primary:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 16px rgba(102, 126, 234, 0.3);
}

.btn-secondary {
  background: #ecf0f1;
  color: #2c3e50;
}

.btn-secondary:hover:not(:disabled) {
  background: #bdc3c7;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 提示信息 */
.message {
  padding: 1rem;
  border-radius: 8px;
  margin-top: 1rem;
  animation: slideInUp 0.3s ease;
}

.message-success {
  background: #d4edda;
  color: #155724;
  border: 1px solid #c3e6cb;
}

.message-error {
  background: #f8d7da;
  color: #721c24;
  border: 1px solid #f5c6cb;
}

/* 响应式设计 */
@media (max-width: 1024px) {
  .profile-container {
    grid-template-columns: 1fr;
  }

  .profile-card-preview {
    position: static;
  }
}

@media (max-width: 768px) {
  .profile-page {
    padding: 1rem;
  }

  .profile-header h1 {
    font-size: 1.75rem;
  }

  .form-row {
    grid-template-columns: 1fr;
  }

  .form-actions {
    flex-direction: column;
  }

  .btn {
    width: 100%;
  }
}

/* 动画 */
@keyframes fadeInDown {
  from {
    opacity: 0;
    transform: translateY(-20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideInUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
