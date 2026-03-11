<template>
  <div class="profile-page">
    <div class="page-container">
      <!-- 页头 -->
      <header class="page-header">
        <div class="seal">墨</div>
        <h1 class="serif">个人中心</h1>
        <span class="breadcrumb">墨韵书卷 / 个人中心</span>
      </header>

      <!-- 顶部 Tab 导航 -->
      <nav class="profile-tabs">
        <button
          v-for="tab in tabs" :key="tab.key"
          class="profile-tab" :class="{ active: activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          <span class="tab-seal">{{ tab.icon }}</span>
          {{ tab.label }}
        </button>
      </nav>

      <!-- ==================== Tab 1: 个性化 ==================== -->
      <div v-show="activeTab === 'personal'">

      <!-- 身份卡管理 -->
      <section class="card anim-1">
        <div class="card-title">
          <span class="icon-seal">师</span>
          教师身份卡
          <div class="card-title-actions">
            <button class="btn btn-primary btn-sm" @click="openCreateModal">新建身份卡</button>
          </div>
        </div>

        <div class="id-card-list">
          <div
            v-for="card in cards"
            :key="card.id"
            class="id-card"
            :class="{ 'is-default': card.is_default }"
          >
            <span class="id-card-badge" :class="card.is_default ? 'badge-default' : 'badge-normal'">
              {{ card.is_default ? '默认' : '备用' }}
            </span>
            <div class="id-card-header">
              <div class="id-card-seal" :style="card.is_default ? '' : ''">
                {{ card.subject ? card.subject.charAt(0) : '师' }}
              </div>
              <div>
                <div class="id-card-name">{{ card.name }}</div>
                <div class="id-card-sub">创建于 {{ formatDate(card.created_at) }}</div>
              </div>
            </div>
            <div class="id-card-tags">
              <div class="id-tag">
                <div class="id-tag-label">年级</div>
                <div class="id-tag-value">{{ card.grade || '-' }}</div>
              </div>
              <div class="id-tag">
                <div class="id-tag-label">学科</div>
                <div class="id-tag-value">{{ card.subject || '-' }}</div>
              </div>
              <div class="id-tag">
                <div class="id-tag-label">性别</div>
                <div class="id-tag-value">{{ card.gender || '-' }}</div>
              </div>
              <div class="id-tag">
                <div class="id-tag-label">年龄</div>
                <div class="id-tag-value">{{ card.age ?? '-' }}</div>
              </div>
              <div class="id-tag">
                <div class="id-tag-label">教龄</div>
                <div class="id-tag-value">{{ card.teaching_years != null ? card.teaching_years + '年' : '-' }}</div>
              </div>
              <div class="id-tag">
                <div class="id-tag-label">地区</div>
                <div class="id-tag-value">{{ card.region || '-' }}</div>
              </div>
            </div>
            <div class="id-card-styles">
              <span
                v-for="(style, si) in card.teaching_styles"
                :key="si"
                class="style-pill"
                :class="'s' + ((si % 4) + 1)"
              >{{ style }}</span>
            </div>
            <div class="id-card-footer">
              <button
                v-if="!card.is_default"
                class="btn-text"
                style="margin-right:auto; color:var(--cinnabar);"
                @click="handleSetDefault(card.id)"
              >设为默认</button>
              <button class="btn-text" @click="openEditModal(card)">编辑</button>
              <button class="btn-text danger" @click="handleDelete(card)">删除</button>
            </div>
          </div>

          <!-- 新增卡片占位 -->
          <div class="id-card-add" @click="openCreateModal">
            <div class="add-icon">+</div>
            <span>新建身份卡</span>
          </div>
        </div>
      </section>

      <!-- 个人信息编辑 -->
      <section class="card anim-2">
        <div class="card-title">
          <span class="icon-seal">档</span>
          个人信息
        </div>
        <div class="form-grid">
          <div class="form-group">
            <label>用户名</label>
            <input class="form-input" type="text" :value="profile.username" readonly style="opacity:0.6;">
          </div>
          <div class="form-group">
            <label>显示名称</label>
            <input class="form-input" type="text" v-model="profileForm.display_name">
          </div>
          <div class="form-group">
            <label>邮箱</label>
            <input class="form-input" type="email" v-model="profileForm.email">
          </div>
          <div class="form-group">
            <label>手机号</label>
            <input class="form-input" type="tel" v-model="profileForm.phone">
          </div>
          <div class="form-group full-width">
            <label>个人简介</label>
            <textarea class="form-input" rows="3" v-model="profileForm.bio"
              placeholder="介绍一下自己的教学理念..."></textarea>
          </div>
        </div>
        <div class="card-actions">
          <button class="btn btn-ghost" @click="resetProfileForm">取消</button>
          <button class="btn btn-primary" @click="handleSaveProfile" :disabled="saving">
            {{ saving ? '保存中...' : '保存修改' }}
          </button>
        </div>
      </section>
      </div><!-- end tab: personal -->

      <!-- ==================== Tab 2: 数据概览 ==================== -->
      <div v-show="activeTab === 'data'">
      <section class="card anim-1">
        <div class="card-title">
          <span class="icon-seal">数</span>
          教学数据
        </div>
        <div class="stats-bar">
          <div class="stat-item">
            <div class="stat-number c1">{{ stats.coursewares }}</div>
            <div class="stat-label">生成课件</div>
          </div>
          <div class="stat-item">
            <div class="stat-number c2">{{ stats.dialogues }}</div>
            <div class="stat-label">对话轮次</div>
          </div>
          <div class="stat-item">
            <div class="stat-number c3">{{ stats.documents }}</div>
            <div class="stat-label">知识库文档</div>
          </div>
          <div class="stat-item">
            <div class="stat-number c4">{{ cards.length }}</div>
            <div class="stat-label">身份卡</div>
          </div>
        </div>
      </section>
      </div><!-- end tab: data -->

      <!-- ==================== Tab 3: 账号 ==================== -->
      <div v-show="activeTab === 'account'">
      <section class="card anim-4">
        <div class="card-title">
          <span class="icon-seal">安</span>
          账号安全
        </div>
        <div class="security-item">
          <div class="security-info">
            <span class="security-title">登录密码</span>
            <span class="security-desc">已设置，建议定期更换密码</span>
          </div>
          <button class="btn btn-ghost btn-sm">修改密码</button>
        </div>
        <div class="security-item">
          <div class="security-info">
            <span class="security-title">API 密钥管理</span>
            <span class="security-desc">管理您的大模型 API 密钥</span>
          </div>
          <button class="btn btn-ghost btn-sm">管理密钥</button>
        </div>
      </section>
      </div><!-- end tab: account -->
    </div>

    <!-- ==================== 新建身份卡弹窗 ==================== -->
    <div class="modal-overlay" :class="{ show: showCreateModal }" @click.self="showCreateModal = false">
      <div class="modal-content card">
        <div class="card-title">
          <span class="icon-seal">新</span>
          新建身份卡
        </div>
        <div class="form-grid">
          <div class="form-group full-width">
            <label>身份卡名称</label>
            <input class="form-input" type="text" v-model="cardForm.name" placeholder="如：高二语文教师">
          </div>
          <div class="form-group">
            <label>年级</label>
            <el-select v-model="cardForm.grade" placeholder="请选择年级" clearable
              popper-class="profile-select-dropdown" class="profile-select">
              <el-option v-for="g in gradeOptions" :key="g" :label="g" :value="g" />
            </el-select>
          </div>
          <div class="form-group">
            <label>学科</label>
            <el-select v-model="cardForm._subjectSelect" placeholder="请选择" clearable
              popper-class="profile-select-dropdown" class="profile-select"
              @change="onSubjectChange(cardForm)">
              <el-option v-for="s in getSubjectOptions(cardForm.grade)" :key="s" :label="s" :value="s" />
            </el-select>
            <input v-if="cardForm._subjectSelect === '其他'" class="form-input" type="text"
              v-model="cardForm.subject" placeholder="请输入科目名称" style="margin-top:6px;">
          </div>
          <div class="form-group">
            <label>性别</label>
            <el-select v-model="cardForm.gender" placeholder="请选择" clearable
              popper-class="profile-select-dropdown" class="profile-select">
              <el-option label="男" value="男" />
              <el-option label="女" value="女" />
            </el-select>
          </div>
          <div class="form-group">
            <label>年龄</label>
            <input class="form-input" type="number" v-model.number="cardForm.age" placeholder="如：38" min="18" max="80">
          </div>
          <div class="form-group">
            <label>教龄（年）</label>
            <input class="form-input" type="number" v-model.number="cardForm.teaching_years" placeholder="如：15" min="0" max="50">
          </div>
          <div class="form-group">
            <label>所在地区</label>
            <input class="form-input" type="text" v-model="cardForm.region" placeholder="如：北京市">
          </div>
          <div class="form-group full-width">
            <label>教学风格</label>
            <div class="style-selector">
              <label
                v-for="s in getAllStyleOptions(cardForm)"
                :key="s"
                class="style-option"
                :class="{ selected: cardForm.teaching_styles.includes(s) }"
                @click.prevent="toggleStyle(cardForm, s)"
              >{{ s }}</label>
            </div>
            <div class="custom-style-input">
              <input
                type="text"
                v-model="customStyleInput"
                placeholder="输入自定义风格，按回车添加"
                maxlength="20"
                @keydown.enter.prevent="addCustomStyle(cardForm)"
              >
              <button type="button" class="btn btn-ghost btn-sm" @click="addCustomStyle(cardForm)">添加</button>
            </div>
          </div>
          <div class="form-group full-width" style="flex-direction:row; align-items:center; gap:8px;">
            <input type="checkbox" v-model="cardForm.is_default" id="setDefault"
              style="accent-color:var(--cinnabar); width:16px; height:16px;">
            <label for="setDefault" style="font-size:13px; color:var(--text-primary); letter-spacing:1px;">设为默认身份卡</label>
          </div>
        </div>
        <div class="card-actions" style="margin-top: 20px;">
          <button class="btn btn-ghost" @click="showCreateModal = false">取消</button>
          <button class="btn btn-primary" @click="handleCreateCard" :disabled="saving">
            {{ saving ? '创建中...' : '创建身份卡' }}
          </button>
        </div>
      </div>
    </div>

    <!-- ==================== 编辑身份卡弹窗 ==================== -->
    <div class="modal-overlay" :class="{ show: showEditModal }" @click.self="showEditModal = false">
      <div class="modal-content card">
        <div class="card-title">
          <span class="icon-seal">编</span>
          编辑身份卡
        </div>
        <div class="form-grid">
          <div class="form-group full-width">
            <label>身份卡名称</label>
            <input class="form-input" type="text" v-model="editForm.name">
          </div>
          <div class="form-group">
            <label>年级</label>
            <el-select v-model="editForm.grade" placeholder="请选择年级" clearable
              popper-class="profile-select-dropdown" class="profile-select">
              <el-option v-for="g in gradeOptions" :key="g" :label="g" :value="g" />
            </el-select>
          </div>
          <div class="form-group">
            <label>学科 / 专业</label>
            <el-select v-model="editForm._subjectSelect" placeholder="请选择" clearable
              popper-class="profile-select-dropdown" class="profile-select"
              @change="onSubjectChange(editForm)">
              <el-option v-for="s in getSubjectOptions(editForm.grade)" :key="s" :label="s" :value="s" />
            </el-select>
            <input v-if="editForm._subjectSelect === '其他'" class="form-input" type="text"
              v-model="editForm.subject" placeholder="请输入科目名称" style="margin-top:6px;">
          </div>
          <div class="form-group">
            <label>性别</label>
            <el-select v-model="editForm.gender" placeholder="请选择" clearable
              popper-class="profile-select-dropdown" class="profile-select">
              <el-option label="男" value="男" />
              <el-option label="女" value="女" />
            </el-select>
          </div>
          <div class="form-group">
            <label>年龄</label>
            <input class="form-input" type="number" v-model.number="editForm.age" min="18" max="80">
          </div>
          <div class="form-group">
            <label>教龄（年）</label>
            <input class="form-input" type="number" v-model.number="editForm.teaching_years" min="0" max="50">
          </div>
          <div class="form-group">
            <label>所在地区</label>
            <input class="form-input" type="text" v-model="editForm.region">
          </div>
          <div class="form-group full-width">
            <label>教学风格（选择或自定义 1-4 项）</label>
            <div class="style-selector">
              <label
                v-for="s in getAllStyleOptions(editForm)"
                :key="s"
                class="style-option"
                :class="{ selected: editForm.teaching_styles.includes(s) }"
                @click.prevent="toggleStyle(editForm, s)"
              >{{ s }}</label>
            </div>
            <div class="custom-style-input">
              <input
                type="text"
                v-model="customStyleInput"
                placeholder="输入自定义风格，按回车添加"
                maxlength="20"
                @keydown.enter.prevent="addCustomStyle(editForm)"
              >
              <button type="button" class="btn btn-ghost btn-sm" @click="addCustomStyle(editForm)">添加</button>
            </div>
          </div>
        </div>
        <div class="card-actions" style="margin-top: 20px;">
          <button class="btn btn-ghost" @click="showEditModal = false">取消</button>
          <button class="btn btn-primary" @click="handleUpdateCard" :disabled="saving">
            {{ saving ? '保存中...' : '保存修改' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch } from 'vue'
import { profileApi } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'

// ─── Tab 导航 ─────────────────────────────────────
const activeTab = ref('personal')
const tabs = [
  { key: 'personal', label: '个性化', icon: '师' },
  { key: 'data',     label: '数据概览', icon: '数' },
  { key: 'account',  label: '账号',   icon: '安' },
]

// ─── 选项列表 ───────────────────────────────────
const gradeOptions = [
  '小学一年级', '小学二年级', '小学三年级', '小学四年级', '小学五年级', '小学六年级',
  '初一', '初二', '初三', '高一', '高二', '高三', '大学',
]
const k12SubjectOptions = [
  '语文', '数学', '英语', '物理', '化学', '生物',
  '历史', '地理', '政治', '信息技术', '美术', '音乐', '其他',
]
const universitySubjectOptions = [
  '文学', '理学', '工学', '医学', '法学', '经济学',
  '管理学', '教育学', '艺术学', '哲学', '历史学', '农学',
  '计算机科学', '电子信息', '机械工程', '其他',
]
const styleOptions = [
  '启发引导', '互动讨论', '案例教学', '情境创设', '讲授为主',
  '项目驱动', '翻转课堂', '游戏化教学', '分层教学', '探究式学习',
  '逻辑推导', '题型精讲',
]
const customStyleInput = ref('')

// ─── 数据 ───────────────────────────────────────
const profile = reactive({
  id: '', username: '', display_name: '', email: '', phone: '', bio: '',
})
const profileForm = reactive({
  display_name: '', email: '', phone: '', bio: '',
})
const cards = ref([])
const stats = reactive({
  coursewares: 0, dialogues: 0, documents: 0,
})
const saving = ref(false)

// ─── 弹窗状态 ───────────────────────────────────
const showCreateModal = ref(false)
const showEditModal = ref(false)
const editingCardId = ref('')

const cardForm = reactive({
  name: '', grade: '', subject: '', gender: '', age: null,
  teaching_years: null, region: '', teaching_styles: [], is_default: false,
  _subjectSelect: '',
})

const editForm = reactive({
  name: '', grade: '', subject: '', gender: '', age: null,
  teaching_years: null, region: '', teaching_styles: [],
  _subjectSelect: '',
})

// ─── 学科动态切换 ────────────────────────────────
function getSubjectOptions(grade) {
  return grade === '大学' ? universitySubjectOptions : k12SubjectOptions
}

function onSubjectChange(form) {
  if (form._subjectSelect !== '其他') {
    form.subject = form._subjectSelect
  } else {
    form.subject = ''
  }
}

// 切换年级时重置学科选择
watch(() => cardForm.grade, () => { cardForm._subjectSelect = ''; cardForm.subject = '' })
watch(() => editForm.grade, () => { editForm._subjectSelect = ''; editForm.subject = '' })

// ─── 生命周期 ───────────────────────────────────
onMounted(async () => {
  await loadProfile()
  await loadStats()
})

// ─── 加载数据 ───────────────────────────────────
async function loadProfile() {
  try {
    const { data } = await profileApi.getMe()
    Object.assign(profile, {
      id: data.id,
      username: data.username,
      display_name: data.display_name,
      email: data.email,
      phone: data.phone,
      bio: data.bio,
    })
    Object.assign(profileForm, {
      display_name: data.display_name,
      email: data.email,
      phone: data.phone,
      bio: data.bio,
    })
    cards.value = data.teacher_profiles || []
  } catch (e) {
    console.error('加载个人资料失败:', e)
  }
}

async function loadStats() {
  try {
    // 尝试从现有 API 获取统计数据
    const [sessionsRes, knowledgeRes] = await Promise.allSettled([
      profileApi.getMe(), // 重复使用，粗略获得 cards 数
      import('../api').then(m => m.knowledgeApi.getStats()),
    ])
    if (knowledgeRes.status === 'fulfilled') {
      stats.documents = knowledgeRes.value?.data?.total_documents ?? 0
    }
  } catch { /* 统计数据非关键 */ }
}

// ─── 个人信息 ───────────────────────────────────
function resetProfileForm() {
  Object.assign(profileForm, {
    display_name: profile.display_name,
    email: profile.email,
    phone: profile.phone,
    bio: profile.bio,
  })
}

async function handleSaveProfile() {
  saving.value = true
  try {
    await profileApi.updateMe(profileForm)
    await loadProfile()
    ElMessage.success('个人信息已更新')
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

// ─── 身份卡操作 ─────────────────────────────────
function getAllStyleOptions(form) {
  const custom = (form.teaching_styles || []).filter(s => !styleOptions.includes(s))
  return [...styleOptions, ...custom]
}

function addCustomStyle(form) {
  const val = (customStyleInput.value || '').trim()
  if (!val) return
  if (form.teaching_styles.includes(val)) {
    ElMessage.warning('该风格已存在')
    return
  }
  if (form.teaching_styles.length >= 4) {
    ElMessage.warning('最多选择 4 项教学风格')
    return
  }
  form.teaching_styles.push(val)
  customStyleInput.value = ''
}

function toggleStyle(form, style) {
  const idx = form.teaching_styles.indexOf(style)
  if (idx > -1) {
    form.teaching_styles.splice(idx, 1)
  } else if (form.teaching_styles.length < 4) {
    form.teaching_styles.push(style)
  } else {
    ElMessage.warning('最多选择 4 项教学风格')
  }
}

function openCreateModal() {
  customStyleInput.value = ''
  Object.assign(cardForm, {
    name: '', grade: '', subject: '', gender: '', age: null,
    teaching_years: null, region: '', teaching_styles: [], is_default: false,
    _subjectSelect: '',
  })
  showCreateModal.value = true
}

function openEditModal(card) {
  customStyleInput.value = ''
  editingCardId.value = card.id
  // 判断卡片的 subject 是否在选项列表中
  const opts = getSubjectOptions(card.grade)
  const isPreset = opts.includes(card.subject)
  Object.assign(editForm, {
    name: card.name,
    grade: card.grade,
    subject: card.subject,
    gender: card.gender,
    age: card.age,
    teaching_years: card.teaching_years,
    region: card.region,
    teaching_styles: [...card.teaching_styles],
    _subjectSelect: isPreset ? card.subject : '其他',
  })
  showEditModal.value = true
}

async function handleCreateCard() {
  if (!cardForm.name.trim()) {
    ElMessage.warning('请输入身份卡名称')
    return
  }
  saving.value = true
  try {
    await profileApi.createCard(cardForm)
    showCreateModal.value = false
    await loadProfile()
    ElMessage.success('身份卡创建成功')
  } catch (e) {
    ElMessage.error('创建失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

async function handleUpdateCard() {
  if (!editForm.name.trim()) {
    ElMessage.warning('请输入身份卡名称')
    return
  }
  saving.value = true
  try {
    await profileApi.updateCard(editingCardId.value, editForm)
    showEditModal.value = false
    await loadProfile()
    ElMessage.success('身份卡已更新')
  } catch (e) {
    ElMessage.error('更新失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

async function handleSetDefault(cardId) {
  try {
    await profileApi.setDefault(cardId)
    await loadProfile()
    ElMessage.success('已设为默认身份卡')
  } catch (e) {
    ElMessage.error('操作失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function handleDelete(card) {
  try {
    await ElMessageBox.confirm(
      `确定删除身份卡「${card.name}」吗？此操作不可撤销。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' },
    )
    await profileApi.deleteCard(card.id)
    await loadProfile()
    ElMessage.success('身份卡已删除')
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败: ' + (e.response?.data?.detail || e.message))
    }
  }
}

// ─── 工具函数 ───────────────────────────────────
function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}
</script>

<style scoped>
/* ===== 页面布局 ===== */
.profile-page {
  min-height: 100vh;
  background: var(--bg-body);
}

.page-container {
  max-width: 100%;
  margin: 0 auto;
  padding: 40px 36px 60px;
}

/* ===== 页头 ===== */
.page-header {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 36px;
  animation: fadeInUp 0.6s ease forwards;
}

.page-header .seal {
  width: 44px;
  height: 44px;
  border: 2.5px solid var(--cinnabar);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 20px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.page-header h1 {
  font-family: var(--font-display);
  font-size: 22px;
  letter-spacing: 3px;
}

.page-header .breadcrumb {
  margin-left: auto;
  font-size: 13px;
  color: var(--text-muted);
  letter-spacing: 1px;
}

/* ===== 通用卡片 ===== */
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

.card-title-actions {
  margin-left: auto;
}

.card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 18px;
}

/* ===== 身份卡列表 ===== */
.id-card-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 320px));
  gap: 16px;
}

.id-card {
  position: relative;
  padding: 20px;
  border: 1.5px solid var(--border-color);
  border-radius: var(--radius-md, 10px);
  background: var(--bg-input, #FFFCF5);
  transition: var(--transition);
  overflow: hidden;
}

.id-card:hover {
  border-color: var(--border-strong);
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.id-card.is-default {
  border-color: var(--cinnabar);
  box-shadow: 0 0 0 1px var(--cinnabar), var(--shadow-sm);
}

.id-card.is-default::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--cinnabar), var(--cinnabar-light));
}

.id-card-badge {
  position: absolute;
  top: 10px;
  right: 10px;
  font-size: 10px;
  letter-spacing: 1px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 20px;
}

.badge-default {
  background: var(--cinnabar);
  color: #fff;
}

.badge-normal {
  background: var(--bg-card);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

.id-card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.id-card-seal {
  width: 42px;
  height: 42px;
  border: 2.5px solid var(--cinnabar);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 18px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
  flex-shrink: 0;
}

.id-card.is-default .id-card-seal {
  background: var(--cinnabar);
  color: #fff;
}

.id-card-name {
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 2px;
}

.id-card-sub {
  font-size: 12px;
  color: var(--text-muted);
  letter-spacing: 1px;
}

.id-card-tags {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-bottom: 12px;
}

.id-tag {
  text-align: center;
  padding: 6px 4px;
  background: rgba(255, 255, 255, 0.6);
  border-radius: var(--radius-sm, 6px);
  border: 1px solid rgba(44, 44, 44, 0.05);
}

.id-tag-label {
  font-size: 10px;
  color: var(--text-muted);
  letter-spacing: 1px;
}

.id-tag-value {
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.id-card-styles {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.style-pill {
  font-size: 11px;
  padding: 2px 10px;
  border-radius: 20px;
  letter-spacing: 1px;
  font-weight: 500;
}

.style-pill.s1 { background: var(--cinnabar-glow); color: var(--cinnabar); }
.style-pill.s2 { background: var(--indigo-glow); color: var(--indigo); }
.style-pill.s3 { background: var(--jade-glow); color: var(--jade); }
.style-pill.s4 { background: var(--amber-glow); color: var(--amber); }

.id-card-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid rgba(44, 44, 44, 0.06);
}

/* 新增卡片占位 */
.id-card-add {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 200px;
  border: 2px dashed var(--border-color);
  border-radius: var(--radius-md, 10px);
  background: transparent;
  cursor: pointer;
  transition: var(--transition);
  color: var(--text-muted);
}

.id-card-add:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: var(--cinnabar-glow);
}

.id-card-add .add-icon {
  width: 48px;
  height: 48px;
  border: 2px solid currentColor;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 300;
  line-height: 1;
  transition: var(--transition);
}

.id-card-add:hover .add-icon {
  transform: scale(1.1);
}

.id-card-add span {
  font-size: 13px;
  letter-spacing: 2px;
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
}

.btn-text:hover {
  color: var(--cinnabar);
}

.btn-text.danger:hover {
  color: #d32f2f;
}

/* ===== 表单 ===== */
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

/* ElSelect 触发器样式（与 form-input 统一） */
.profile-select {
  width: 100%;
}
.profile-select :deep(.el-select__wrapper) {
  padding: 10px 14px;
  min-height: 42px;
  border-radius: var(--radius-sm, 6px);
  border: 1px solid var(--border-color);
  background: var(--bg-input, #FFFCF5);
  box-shadow: none;
  font-family: var(--font-body);
  font-size: 14px;
  letter-spacing: 1px;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
  cursor: pointer;
}
.profile-select :deep(.el-select__wrapper:hover) {
  border-color: var(--border-strong);
}
.profile-select :deep(.el-select__wrapper.is-focused) {
  border-color: var(--cinnabar);
  box-shadow: 0 0 0 3px var(--cinnabar-glow);
}
/* 已选中的文字 */
.profile-select :deep(.el-select__selected-item) {
  color: var(--text-primary);
  font-size: 14px;
}
/* 占位符 */
.profile-select :deep(.el-select__placeholder) {
  color: var(--text-muted);
  font-size: 14px;
}
/* 下拉箭头 */
.profile-select :deep(.el-select__caret) {
  color: var(--text-muted);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1), color 0.25s ease;
  font-size: 14px;
}
.profile-select :deep(.el-select__wrapper.is-focused .el-select__caret) {
  color: var(--cinnabar);
}
/* 清空按钮 */
.profile-select :deep(.el-select__caret.el-icon .el-select__icon) {
  font-size: 13px;
}
.profile-select :deep(.el-select__suffix) {
  gap: 4px;
}

textarea.form-input {
  resize: vertical;
  min-height: 80px;
}

/* ElSelect 下拉选项样式（popper 在 body，需全局） */

/* ===== 统计 ===== */
.stats-bar {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}

.stat-item {
  text-align: center;
  padding: 18px 10px;
  background: var(--bg-input, #FFFCF5);
  border-radius: var(--radius-md, 10px);
  border: 1px solid var(--border-color);
  transition: var(--transition);
}

.stat-item:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-sm);
}

.stat-number {
  font-family: var(--font-display);
  font-size: 28px;
  font-weight: 900;
  line-height: 1;
  margin-bottom: 6px;
}

.stat-number.c1 { color: var(--cinnabar); }
.stat-number.c2 { color: var(--indigo); }
.stat-number.c3 { color: var(--jade); }
.stat-number.c4 { color: var(--amber); }

.stat-label {
  font-size: 12px;
  color: var(--text-muted);
  letter-spacing: 2px;
}

/* ===== 安全 ===== */
.security-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 0;
}

.security-item + .security-item {
  border-top: 1px solid var(--border-color);
}

.security-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.security-title {
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 1px;
}

.security-desc {
  font-size: 12px;
  color: var(--text-muted);
}

/* ===== 弹窗 ===== */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(44, 44, 44, 0.35);
  backdrop-filter: blur(4px);
  z-index: 1000;
  overflow-y: auto;
  padding: 20px;
  display: none;
}

.modal-overlay.show {
  display: block;
}

.modal-content {
  max-width: 520px;
  margin: 50px auto;
  animation: fadeInUp 0.4s ease;
}

/* 教学风格选择器 */
.style-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}

.custom-style-input {
  display: flex;
  gap: 8px;
  margin-top: 10px;
  align-items: center;
}

.custom-style-input input {
  flex: 1;
  min-width: 0;
  padding: 8px 12px;
  border: 1.5px solid var(--border-color);
  border-radius: 8px;
  font-size: 13px;
  letter-spacing: 1px;
  background: var(--card-bg);
  color: var(--text-primary);
}

.custom-style-input input:focus {
  outline: none;
  border-color: var(--cinnabar);
}

.custom-style-input .btn-sm {
  padding: 6px 14px;
  font-size: 12px;
  white-space: nowrap;
}

.style-option {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 14px;
  border: 1.5px solid var(--border-color);
  border-radius: 20px;
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
  user-select: none;
  letter-spacing: 1px;
}

.style-option:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
}

.style-option.selected {
  background: var(--cinnabar-glow);
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  font-weight: 700;
}

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.6s 0.05s ease both; }
.anim-2 { animation: fadeInUp 0.6s 0.15s ease both; }
.anim-3 { animation: fadeInUp 0.6s 0.25s ease both; }
.anim-4 { animation: fadeInUp 0.6s 0.35s ease both; }

/* ===== 响应式 ===== */
@media (max-width: 700px) {
  .id-card-list { grid-template-columns: 1fr; }
  .id-card-tags { grid-template-columns: repeat(2, 1fr); }
  .form-grid { grid-template-columns: 1fr; }
  .form-group.full-width { grid-column: span 1; }
  .stats-bar { grid-template-columns: repeat(2, 1fr); }
}

/* ===== Tab 导航 ===== */
.profile-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 28px;
  border-bottom: 1.5px solid var(--border-color);
  padding-bottom: 0;
  animation: fadeInUp 0.5s ease forwards;
}

.profile-tab {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px;
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 2px;
  color: var(--text-muted);
  background: none;
  border: none;
  cursor: pointer;
  position: relative;
  transition: color 0.3s ease;
}

.profile-tab::after {
  content: '';
  position: absolute;
  bottom: -1.5px;
  left: 50%;
  transform: translateX(-50%);
  width: 0;
  height: 2.5px;
  background: var(--cinnabar);
  border-radius: 2px;
  transition: width 0.3s ease;
}

.profile-tab:hover {
  color: var(--ink-black);
}

.profile-tab.active {
  color: var(--cinnabar);
}

.profile-tab.active::after {
  width: 60%;
}

.tab-seal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border: 1.5px solid currentColor;
  border-radius: 3px;
  font-size: 10px;
  font-weight: 700;
  transform: rotate(-3deg);
}
</style>

<style>
/* ElSelect 下拉选项样式（popper 渲染在 body，需全局） */
.profile-select-dropdown.el-select-dropdown {
  --el-bg-color-overlay: #FFFCF5;
  border: 1px solid rgba(44, 44, 44, 0.10);
  border-radius: 10px;
  box-shadow:
    0 4px 6px -1px rgba(44, 44, 44, 0.06),
    0 10px 24px -4px rgba(44, 44, 44, 0.10);
  padding: 6px 4px;
  animation: selectDropIn 0.2s cubic-bezier(0.34, 1.56, 0.64, 1) both;
  overflow: hidden;
}

@keyframes selectDropIn {
  from {
    opacity: 0;
    transform: translateY(-6px) scaleY(0.96);
  }
  to {
    opacity: 1;
    transform: translateY(0) scaleY(1);
  }
}

/* 下拉面板滚动条 */
.profile-select-dropdown .el-select-dropdown__wrap {
  scrollbar-width: thin;
  scrollbar-color: rgba(44, 44, 44, 0.15) transparent;
}
.profile-select-dropdown .el-select-dropdown__wrap::-webkit-scrollbar {
  width: 5px;
}
.profile-select-dropdown .el-select-dropdown__wrap::-webkit-scrollbar-track {
  background: transparent;
}
.profile-select-dropdown .el-select-dropdown__wrap::-webkit-scrollbar-thumb {
  background: rgba(44, 44, 44, 0.15);
  border-radius: 10px;
}
.profile-select-dropdown .el-select-dropdown__wrap::-webkit-scrollbar-thumb:hover {
  background: rgba(44, 44, 44, 0.25);
}

/* 选项基础样式 */
.profile-select-dropdown .el-select-dropdown__item {
  position: relative;
  padding: 10px 16px 10px 16px;
  font-size: 14px;
  font-family: var(--font-body);
  letter-spacing: 1px;
  color: var(--text-primary);
  transition:
    background 0.2s ease,
    color 0.2s ease,
    padding-left 0.2s ease;
  min-height: 40px;
  line-height: 1.5;
  display: flex;
  align-items: center;
  border-radius: 6px;
  margin: 2px 0;
}

/* 悬停态 —— 温暖的朱砂底色 + 左侧小装饰条 */
.profile-select-dropdown .el-select-dropdown__item:hover {
  background: rgba(197, 61, 67, 0.08);
  color: var(--cinnabar);
  padding-left: 20px;
}
.profile-select-dropdown .el-select-dropdown__item:hover::before {
  content: '';
  position: absolute;
  left: 6px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 2px;
  background: var(--cinnabar);
  opacity: 0.6;
}

/* 选中态 */
.profile-select-dropdown .el-select-dropdown__item.is-selected,
.profile-select-dropdown .el-select-dropdown__item.selected {
  background: rgba(197, 61, 67, 0.10);
  color: var(--cinnabar);
  font-weight: 600;
  padding-left: 20px;
}
.profile-select-dropdown .el-select-dropdown__item.is-selected::before,
.profile-select-dropdown .el-select-dropdown__item.selected::before {
  content: '';
  position: absolute;
  left: 6px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 2px;
  background: var(--cinnabar);
}

/* 选中态勾选标 */
.profile-select-dropdown .el-select-dropdown__item.is-selected::after,
.profile-select-dropdown .el-select-dropdown__item.selected::after {
  content: '✓';
  position: absolute;
  right: 14px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 12px;
  color: var(--cinnabar);
  font-weight: 700;
}

/* 空态提示 */
.profile-select-dropdown .el-select-dropdown__empty {
  padding: 20px 16px;
  color: var(--text-muted);
  font-size: 13px;
  text-align: center;
  letter-spacing: 1px;
}
</style>
