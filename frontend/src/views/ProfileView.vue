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
      <nav class="profile-tabs" role="tablist" aria-label="个人中心导航">
        <button
          v-for="tab in tabs" :key="tab.key"
          role="tab"
          :aria-selected="activeTab === tab.key"
          :aria-controls="`panel-${tab.key}`"
          :id="`tab-${tab.key}`"
          class="profile-tab" :class="{ active: activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          <span class="tab-seal" aria-hidden="true">{{ tab.icon }}</span>
          {{ tab.label }}
        </button>
      </nav>

      <!-- ==================== Tab 1: 个性化 ==================== -->
      <div v-show="activeTab === 'personal'" id="panel-personal" role="tabpanel" aria-labelledby="tab-personal">

        <!-- 身份卡管理 -->
        <section class="card anim-1">
          <div class="card-title">
            <span class="icon-seal">师</span>
            教师身份卡
            <div class="card-title-actions">
              <button class="btn btn-primary btn-sm" @click="showCardModal = true; cardModalMode = 'create'">
                新建身份卡
              </button>
            </div>
          </div>
          <TeacherCardList
            :cards="cards"
            @create="showCardModal = true; cardModalMode = 'create'"
            @edit="openEditModal"
            @delete="handleDelete"
            @set-default="handleSetDefault"
          />
        </section>

        <!-- 个人信息编辑 -->
        <ProfileInfo :profile="profile" @save="handleSaveProfile" @upload-avatar="handleUploadAvatar" />
      </div><!-- end tab: personal -->

      <!-- ==================== Tab 2: 数据概览 ==================== -->
      <div v-show="activeTab === 'data'" id="panel-data" role="tabpanel" aria-labelledby="tab-data">
        <DataOverview :stats="stats" :cardCount="cards.length" />
      </div><!-- end tab: data -->

      <!-- ==================== Tab 3: 模型配置 ==================== -->
      <div v-show="activeTab === 'apikeys'" id="panel-apikeys" role="tabpanel" aria-labelledby="tab-apikeys">
        <PptEngineSettings />
        <ApiKeyManager />
      </div><!-- end tab: apikeys -->

      <!-- ==================== Tab 4: 账号 ==================== -->
      <div v-show="activeTab === 'account'" id="panel-account" role="tabpanel" aria-labelledby="tab-account">
        <AccountSecurity />
      </div><!-- end tab: account -->
    </div>

    <!-- ==================== 身份卡弹窗 ==================== -->
    <TeacherCardModal
      v-model:visible="showCardModal"
      :mode="cardModalMode"
      :initialData="editingCard"
      :saving="saving"
      @submit="handleCardSubmit"
    />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { knowledgeApi, profileApi, workspaceApi } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'

import TeacherCardList from '../components/profile/TeacherCardList.vue'
import TeacherCardModal from '../components/profile/TeacherCardModal.vue'
import ProfileInfo from '../components/profile/ProfileInfo.vue'
import DataOverview from '../components/profile/DataOverview.vue'
import AccountSecurity from '../components/profile/AccountSecurity.vue'
import ApiKeyManager from '../components/profile/ApiKeyManager.vue'
import PptEngineSettings from '../components/profile/PptEngineSettings.vue'

// ─── Tab 导航 ─────────────────────────────────────
const activeTab = ref('personal')
const tabs = [
  { key: 'personal', label: '个性化', icon: '师' },
  { key: 'data',     label: '数据概览', icon: '数' },
  { key: 'apikeys',  label: '模型配置', icon: '钥' },
  { key: 'account',  label: '账号',   icon: '安' },
]

// ─── 数据 ───────────────────────────────────────
const profile = reactive({
  id: '', username: '', display_name: '', email: '', phone: '', bio: '', avatar: '',
})
const cards = ref([])
const stats = reactive({
  coursewares: 0, dialogues: 0, documents: 0,
  sessions: 0,
  uploaded: 0,
  outputs: 0,
  libraries: 0,
  chunks: 0,
  systemDocuments: 0,
  personalDocuments: 0,
  typeDistribution: [],
  coursewareStatus: [],
  activity7d: [],
})
const saving = ref(false)

// ─── 弹窗状态 ───────────────────────────────────
const showCardModal = ref(false)
const cardModalMode = ref('create')
const editingCard = ref(null)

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
      avatar: data.avatar,
    })
    cards.value = data.teacher_profiles || []
  } catch (e) {
    ElMessage.error('加载个人资料失败')
  }
}

async function loadStats() {
  const [workspaceRes, knowledgeRes] = await Promise.allSettled([
    workspaceApi.getStats(),
    knowledgeApi.getStats(),
  ])

  if (workspaceRes.status === 'fulfilled') {
    const workspaceStats = workspaceRes.value?.data || {}
    stats.coursewares = workspaceStats.total_coursewares ?? workspaceStats.total_primary_outputs ?? workspaceStats.total_produced ?? 0
    stats.dialogues = workspaceStats.total_messages ?? workspaceStats.total_sessions ?? 0
    stats.sessions = workspaceStats.total_sessions ?? 0
    stats.uploaded = workspaceStats.total_uploaded ?? 0
    stats.outputs = workspaceStats.total_primary_outputs ?? workspaceStats.total_produced ?? 0
    stats.typeDistribution = workspaceStats.type_distribution ?? []
    stats.coursewareStatus = workspaceStats.courseware_status ?? []
    stats.activity7d = workspaceStats.activity_7d ?? []
  }

  if (knowledgeRes.status === 'fulfilled') {
    const knowledgeStats = knowledgeRes.value?.data || {}
    const systemDocuments = knowledgeStats.system?.total_documents ?? 0
    const personalDocuments = knowledgeStats.personal?.total_documents ?? 0
    const systemChunks = knowledgeStats.system?.total_chunks ?? 0
    const personalChunks = knowledgeStats.personal?.total_chunks ?? 0
    stats.documents = systemDocuments + personalDocuments
    stats.systemDocuments = systemDocuments
    stats.personalDocuments = personalDocuments
    stats.libraries = knowledgeStats.personal?.total_libraries ?? 0
    stats.chunks = systemChunks + personalChunks
  }
}

// ─── 个人信息 ───────────────────────────────────
async function handleSaveProfile(formData) {
  saving.value = true
  try {
    await profileApi.updateMe(formData)
    await loadProfile()
    ElMessage.success('个人信息已更新')
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

async function handleUploadAvatar(formData) {
  saving.value = true
  try {
    await profileApi.uploadAvatar(formData)
    await loadProfile()
    ElMessage.success('头像上传成功')
  } catch (e) {
    ElMessage.error('上传头像失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

// ─── 身份卡操作 ─────────────────────────────────
function openEditModal(card) {
  editingCard.value = card
  cardModalMode.value = 'edit'
  showCardModal.value = true
}

async function handleCardSubmit(formData) {
  saving.value = true
  try {
    if (cardModalMode.value === 'create') {
      await profileApi.createCard(formData)
      ElMessage.success('身份卡创建成功')
    } else {
      await profileApi.updateCard(editingCard.value.id, formData)
      ElMessage.success('身份卡已更新')
    }
    showCardModal.value = false
    await loadProfile()
  } catch (e) {
    ElMessage.error(
      (cardModalMode.value === 'create' ? '创建' : '更新') +
      '失败: ' + (e.response?.data?.detail || e.message)
    )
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

.btn-primary {
  background: var(--cinnabar);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  background: var(--cinnabar-light);
  transform: translateY(-1px);
  box-shadow: 0 4px 16px var(--cinnabar-glow);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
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
  width: 20px;
  height: 20px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  color: var(--cinnabar);
  font-weight: 700;
  transform: rotate(-3deg);
}

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.6s 0.05s ease both; }
</style>
