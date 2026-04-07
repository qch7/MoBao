<template>
  <section class="card anim-1">
    <div class="card-title">
      <span class="icon-seal">钥</span>
      模型配置
      <div class="card-title-actions">
        <button class="btn btn-primary btn-sm" @click="openCreateModal">
          新增配置
        </button>
      </div>
    </div>

    <!-- 配置板块 Tab 导航 -->
    <div class="config-tabs">
      <button v-for="ctype in activeConfigTypeOptions" :key="ctype.id" class="config-tab"
        :class="{ active: activeConfigType === ctype.id }" @click="activeConfigType = ctype.id">
        {{ ctype.name }}
      </button>
    </div>

    <!-- 模型类型 Tab 导航 -->
    <div class="config-tabs sub-tabs">
      <button v-for="mtype in displayedModelTypes" :key="mtype" class="config-tab sub-tab"
        :class="{ active: activeModelType === mtype }" @click="activeModelType = mtype">
        {{ modelTypeName(mtype) }}
      </button>
    </div>

    <div class="config-desc" v-if="currentConfigTypeData">
      <span class="icon-seal">注</span>
      {{ currentConfigTypeData.desc }}
    </div>

    <!-- 空状态 -->
    <div v-if="!loading && displayedApiKeys.length === 0" class="empty-state">
      <EmptyStateArt
        size="sm"
        title="当前类型尚未配置任何 API Key"
        description="添加相应供应商配置后，就可以在这里管理自定义模型。"
      />
    </div>

    <!-- API Key 列表 -->
    <div v-else class="key-list">
      <div v-for="key in displayedApiKeys" :key="key.id" class="key-card" :class="{ active: key.is_active }">
        <div class="key-card-header">
          <div class="provider-badge" :class="key.provider" v-html="providerIcon(key.provider)"></div>
          <div class="key-info">
            <span class="key-provider-name">
              {{ key.provider_name }}
              <span class="type-badge">{{ modelTypeName(key.model_type) }}</span>
            </span>
            <span class="key-model">{{ key.model_name }}</span>
          </div>
          <span v-if="key.is_active" class="active-badge">当前使用</span>
        </div>

        <div class="key-card-body">
          <div class="key-detail" v-if="key.notes">
            <span class="key-label">备注</span>
            <span class="key-value text-muted">{{ key.notes }}</span>
          </div>
          <div class="key-detail">
            <span class="key-label">API Key</span>
            <code class="key-value">{{ key.api_key_masked }}</code>
          </div>
          <div class="key-detail">
            <span class="key-label">Base URL</span>
            <code class="key-value url">{{ key.base_url }}</code>
          </div>
          <div class="key-detail" v-if="getWebsite(key.provider)">
            <span class="key-label">官网链接</span>
            <a :href="getWebsite(key.provider)" target="_blank" class="key-value link">
              前往 <span class="icon-link">↗</span>
            </a>
          </div>
        </div>

        <div class="key-card-actions">
          <button v-if="!key.is_active" class="btn btn-ghost btn-sm" @click="handleActivate(key)">
            设为使用
          </button>
          <button class="btn btn-ghost btn-sm" @click="openEditModal(key)">
            编辑
          </button>
          <button class="btn btn-danger-ghost btn-sm" @click="handleDelete(key)">
            删除
          </button>
        </div>
      </div>
    </div>

    <!-- 新增 / 编辑弹窗 -->
    <ApiKeyFormModal
      :visible="showModal"
      :mode="modalMode"
      :editing-key="editingKeyData"
      :config-type="activeConfigType"
      :default-api-keys="defaultApiKeys"
      :displayed-model-types="displayedModelTypes"
      :saving="saving"
      @close="showModal = false"
      @submit="handleSubmit"
    />
  </section>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { profileApi } from '../../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import EmptyStateArt from '../EmptyStateArt.vue'
import ApiKeyFormModal from './ApiKeyFormModal.vue'
import { llmProviderPresets as textPresets, llmConfigTypes as configTypes } from '../../config/llmProviders'
import { multimodalPresets, multimodalModelTypes } from '../../config/multimodal'

const activeConfigType = ref('default')
const activeModelType = ref('text')
const apiKeys = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)
const modalMode = ref('create')
const editingKeyData = ref(null)

const activeConfigTypeOptions = computed(() => configTypes)

const currentConfigTypeData = computed(() =>
  configTypes.find(t => t.id === activeConfigType.value)
)

const FULL_DISPLAY_ORDER = ['text', 'image', 'vision', 'video', 'audio', 'embedding']

const displayedModelTypes = computed(() => {
  const allowed = currentConfigTypeData.value?.allowed_model_types
  return Array.isArray(allowed) && allowed.length > 0 ? allowed : FULL_DISPLAY_ORDER
})

const currentApiKeys = computed(() => {
  const keys = apiKeys.value.filter(k => k.config_type === activeConfigType.value)
  return keys.sort((a, b) => {
    if (a.is_active !== b.is_active) return a.is_active ? -1 : 1
    return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  })
})

const displayedApiKeys = computed(() => {
  return currentApiKeys.value.filter(k => (k.model_type || 'text') === activeModelType.value)
})

const defaultApiKeys = computed(() => {
  const keys = apiKeys.value.filter(k => k.config_type === 'default' && (k.model_type || 'text') === activeModelType.value)
  return keys.sort((a, b) => {
    if (a.is_active !== b.is_active) return a.is_active ? -1 : 1
    return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  })
})

function modelTypeName(typeId) {
  if (!typeId || typeId === 'text') return '文本模型'
  const mt = multimodalModelTypes.find(t => t.id === typeId)
  return mt ? mt.name : typeId
}

function providerIcon(provider) {
  let preset = textPresets.find(p => p.provider === provider) || multimodalPresets.find(p => p.provider === provider)
  return preset?.icon || '…'
}

function getWebsite(provider) {
  let preset = textPresets.find(p => p.provider === provider) || multimodalPresets.find(p => p.provider === provider)
  return preset?.website || ''
}

onMounted(() => loadApiKeys())

watch(currentConfigTypeData, (configType) => {
  const allowed = Array.isArray(configType?.allowed_model_types) && configType.allowed_model_types.length > 0
    ? configType.allowed_model_types
    : FULL_DISPLAY_ORDER
  if (!allowed.includes(activeModelType.value)) {
    activeModelType.value = configType?.default_model_type || allowed[0] || 'text'
  }
}, { immediate: true })

async function loadApiKeys() {
  loading.value = true
  try {
    const { data } = await profileApi.getApiKeys()
    apiKeys.value = data
  } catch (e) {
    ElMessage.error('加载 API Key 列表失败')
  } finally {
    loading.value = false
  }
}

function openCreateModal() {
  modalMode.value = 'create'
  editingKeyData.value = null
  showModal.value = true
}

function openEditModal(key) {
  modalMode.value = 'edit'
  editingKeyData.value = key
  showModal.value = true
}

async function handleSubmit(formData) {
  saving.value = true
  try {
    if (modalMode.value === 'create') {
      await profileApi.createApiKey({
        provider: formData.provider,
        provider_name: formData.provider_name,
        api_key: formData.api_key,
        base_url: formData.base_url,
        model_name: formData.model_name,
        model_type: formData.model_type,
        config_type: formData.config_type,
        notes: formData.notes,
        import_from_id: formData.import_from_id,
        is_active: currentApiKeys.value.length === 0,
      })
      ElMessage.success('配置创建成功')
    } else {
      const payload = {
        provider: formData.provider,
        provider_name: formData.provider_name,
        base_url: formData.base_url,
        model_name: formData.model_name,
        model_type: formData.model_type,
        config_type: formData.config_type,
        notes: formData.notes,
      }
      if (formData.api_key) {
        payload.api_key = formData.api_key
      }
      await profileApi.updateApiKey(editingKeyData.value.id, payload)
      ElMessage.success('配置已更新')
    }
    showModal.value = false
    await loadApiKeys()
  } catch (e) {
    ElMessage.error('操作失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

async function handleActivate(key) {
  try {
    await profileApi.activateApiKey(key.id)
    await loadApiKeys()
    ElMessage.success(`已切换到 ${key.provider_name}`)
  } catch (e) {
    ElMessage.error('切换失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function handleDelete(key) {
  try {
    await ElMessageBox.confirm(
      `确定删除「${key.provider_name}」配置吗？此操作不可撤销。`,
      '删除确认',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    await profileApi.deleteApiKey(key.id)
    await loadApiKeys()
    ElMessage.success('配置已删除')
  } catch (e) {
    if (e !== 'cancel') {
      ElMessage.error('删除失败: ' + (e.response?.data?.detail || e.message))
    }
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

.card-title-actions { margin-left: auto; }

/* ===== Tabs ===== */
.config-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
  border-bottom: 1.5px solid var(--border-color);
  padding-bottom: 8px;
  overflow-x: auto;
}

.config-tab {
  background: none;
  border: none;
  padding: 6px 16px;
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 600;
  color: var(--text-muted);
  cursor: pointer;
  border-radius: 6px;
  transition: all 0.3s ease;
  white-space: nowrap;
}

.config-tab:hover {
  color: var(--ink-black);
  background: var(--bg-body);
}

.config-tab.active {
  color: var(--cinnabar);
  background: rgba(191, 72, 46, 0.06);
}

.config-desc {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 20px;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  background: var(--bg-body);
  border-radius: 6px;
  border: 1px dashed var(--border-color);
}

.config-desc .icon-seal {
  width: 16px;
  height: 16px;
  font-size: 9px;
}

.empty-state { padding: 8px 0 12px; }

/* ===== Key 卡片列表 ===== */
.key-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sub-tabs {
  margin-bottom: 24px;
  border-bottom: none;
  gap: 12px;
}

.sub-tab {
  font-size: 13px;
  padding: 4px 12px;
  border-radius: 20px;
  border: 1px solid var(--border-color);
}

.sub-tab.active { border-color: var(--cinnabar); }

.key-card {
  border: 1.5px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  padding: 20px 24px;
  transition: all 0.3s ease;
  position: relative;
}

.key-card:hover {
  border-color: var(--border-strong);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.key-card.active {
  border-color: var(--cinnabar);
  background: linear-gradient(135deg, rgba(191, 72, 46, 0.03), rgba(191, 72, 46, 0.01));
}

.key-card.active::after {
  content: '';
  position: absolute;
  top: 0;
  left: 24px;
  right: 24px;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--cinnabar), transparent);
  border-radius: 2px;
}

.key-card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.provider-badge {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 22px;
  color: var(--text-primary);
  flex-shrink: 0;
  background: var(--bg-body);
  border: 1px solid var(--border-color);
}

.provider-badge.other { font-size: 16px; }

.key-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.key-provider-name {
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
}

.type-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(61, 90, 128, 0.08);
  color: var(--text-muted);
}

.key-model {
  font-size: 12px;
  color: var(--text-muted);
  font-family: 'SF Mono', 'Cascadia Code', monospace;
}

.active-badge {
  margin-left: auto;
  padding: 3px 10px;
  background: var(--cinnabar);
  color: #fff;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 1px;
}

.key-card-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 14px;
}

.key-detail {
  display: flex;
  align-items: center;
  gap: 8px;
}

.key-label {
  font-size: 12px;
  color: var(--text-muted);
  min-width: 60px;
  letter-spacing: 1px;
}

.key-value {
  font-size: 13px;
  font-family: 'SF Mono', 'Cascadia Code', monospace;
  background: var(--bg-body);
  padding: 2px 8px;
  border-radius: 4px;
  color: var(--text-primary);
  border: 1px solid var(--border-color);
}

.key-value.url {
  font-size: 12px;
  max-width: 400px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.key-value.text-muted {
  background: transparent;
  border: none;
  padding: 0;
  color: var(--text-muted);
  font-family: var(--font-body);
}

.key-value.link {
  text-decoration: none;
  color: var(--cinnabar);
  background: transparent;
  border: none;
  padding: 0;
  font-family: var(--font-body);
}

.key-value.link:hover { text-decoration: underline; }

.key-card-actions {
  display: flex;
  gap: 8px;
  border-top: 1px solid var(--border-color);
  padding-top: 12px;
}

.icon-link {
  font-size: 10px;
  font-family: 'SF Mono', 'Cascadia Code', monospace;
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

.btn-danger-ghost {
  background: transparent;
  border: 1.5px solid var(--border-strong);
  color: var(--text-muted);
}

.btn-danger-ghost:hover {
  border-color: #ef4444;
  color: #ef4444;
  background: rgba(239, 68, 68, 0.05);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
}

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 {
  animation: fadeInUp 0.6s 0.05s ease both;
}
</style>
