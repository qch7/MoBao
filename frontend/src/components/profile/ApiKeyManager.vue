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
        :title="'\u5f53\u524d\u7c7b\u578b\u5c1a\u672a\u914d\u7f6e\u4efb\u4f55 API Key'"
        :description="'\u6dfb\u52a0\u76f8\u5e94\u4f9b\u5e94\u5546\u914d\u7f6e\u540e\uff0c\u5c31\u53ef\u4ee5\u5728\u8fd9\u91cc\u7ba1\u7406\u81ea\u5b9a\u4e49\u6a21\u578b\u3002'"
      />
    </div>

    <!-- API Key 列表 -->
    <div v-else class="key-list">
      <div v-for="key in displayedApiKeys" :key="key.id" class="key-card" :class="{ active: key.is_active }">
        <div class="key-card-header">
          <div class="provider-badge" :class="key.provider" v-html="providerIcon(key.provider)">
          </div>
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
    <teleport to="body">
      <div v-if="showModal" class="modal-mask" @click.self="showModal = false">
        <div class="modal-container">
          <div class="modal-header">
            <span class="icon-seal">{{ modalMode === 'create' ? '增' : '编' }}</span>
            {{ modalMode === 'create' ? '新增模型配置' : '编辑模型配置' }}
          </div>

          <div class="modal-body">
            <!-- 从默认配置导入 -->
            <div v-if="modalMode === 'create' && activeConfigType !== 'default' && defaultApiKeys.length > 0"
              class="form-group">
              <label class="form-label">从默认配置快速导入</label>
              <div class="import-actions">
                <button v-for="dk in defaultApiKeys" :key="dk.id" class="btn btn-ghost btn-sm import-btn"
                  @click="importFromDefault(dk)" type="button">
                  <span class="provider-option-icon" v-html="providerIcon(dk.provider)"></span>
                  {{ dk.provider_name }} <span class="import-btn-model">({{ dk.model_name }})</span>
                  <span class="type-badge">{{ modelTypeName(dk.model_type) }}</span>
                  <span v-if="dk.is_active" class="active-tag-sm">当前使用</span>
                </button>
              </div>
            </div>

            <!-- 模型类型选择 -->
            <div v-if="modalMode === 'create' && supportsTextModel" class="form-group config-tabs inline-tabs">
              <button class="config-tab" :class="{ active: form.modelCategory === 'text' }"
                @click="form.modelCategory = 'text'; form.model_type = 'text'; selectFirstPreset()" type="button">
                文本模型
              </button>
              <button class="config-tab" :class="{ active: form.modelCategory === 'multimodal' }"
                @click="form.modelCategory = 'multimodal'; form.model_type = 'image'; selectFirstPreset()"
                type="button">
                多模态模型
              </button>
            </div>

            <div v-if="form.modelCategory === 'multimodal' || (modalMode === 'edit' && form.model_type !== 'text')"
              class="form-group">
              <label class="form-label">多模态类别</label>
              <div class="config-tabs inline-tabs">
                <button v-for="mt in multimodalModelTypes" :key="mt.id" class="config-tab"
                  :class="{ active: form.model_type === mt.id }" @click="form.model_type = mt.id; selectFirstPreset()"
                  type="button">
                  {{ mt.name }}
                </button>
              </div>
            </div>

            <!-- 供应商选择 -->
            <div class="form-group">
              <label class="form-label">供应商</label>
              <div class="provider-selector">
                <button v-for="p in currentAvailablePresets" :key="p.provider" class="provider-option"
                  :class="{ selected: form.provider === p.provider }" @click="selectPreset(p)" type="button">
                  <span class="provider-option-icon" v-html="p.icon"></span>
                  {{ p.name }}
                </button>
              </div>
            </div>

            <!-- 自定义供应商名 -->
            <div v-if="form.provider === 'other'" class="form-group">
              <label class="form-label">供应商名称</label>
              <input v-model="form.provider_name" class="form-input" placeholder="例如：Anthropic Claude" />
            </div>

            <!-- API Key -->
            <div class="form-group">
              <div class="form-label-row">
                <label class="form-label">API Key</label>
                <a v-if="currentPreset?.website" :href="currentPreset.website" target="_blank" class="provider-link">
                  去官网获取 <span class="icon-link">↗</span>
                </a>
              </div>
              <div class="input-with-toggle">
                <input v-model="form.api_key" :type="showKey ? 'text' : 'password'" class="form-input"
                  :placeholder="modalMode === 'edit' ? '留空则不修改' : (form.import_from_id ? '已导入 (直接保存,或输入新Key覆盖)' : 'sk-xxxxxxxx')" />
                <button class="toggle-btn" @click="showKey = !showKey" type="button">
                  {{ showKey ? '隐藏' : '显示' }}
                </button>
              </div>
            </div>

            <!-- Base URL -->
            <div class="form-group">
              <label class="form-label">Base URL</label>
              <input v-model="form.base_url" class="form-input" placeholder="https://api.example.com/v1" />
            </div>

            <!-- 模型名称 -->
            <div class="form-group">
              <label class="form-label">模型名称</label>
              <input v-model="form.model_name" class="form-input" placeholder="例如：qwen-plus" />
              <div v-if="currentPreset?.models" class="model-hints">
                <span class="hint-label">推荐：</span>
                <button v-for="m in currentPreset.models" :key="m" class="model-hint-tag" @click="form.model_name = m"
                  type="button">
                  {{ m }}
                </button>
              </div>
            </div>

            <!-- 备注 -->
            <div class="form-group">
              <label class="form-label">备注</label>
              <input v-model="form.notes" class="form-input" placeholder="例如：公司专用账号" />
            </div>
          </div>

          <div class="modal-footer">
            <button class="btn btn-ghost" @click="showModal = false">取消</button>
            <button class="btn btn-primary" :disabled="saving" @click="handleSubmit">
              {{ saving ? '保存中...' : '保存' }}
            </button>
          </div>
        </div>
      </div>
    </teleport>
  </section>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { profileApi } from '../../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import EmptyStateArt from '../EmptyStateArt.vue'
import { llmProviderPresets as textPresets, llmConfigTypes as configTypes } from '../../config/llmProviders'
import { multimodalPresets, multimodalModelTypes } from '../../config/multimodal'

// ─── 数据 ────────────────────────────────────────
const activeConfigType = ref('default')
const activeModelType = ref('text')

// Filter out multimodal options from base config if only 'text' makes sense for agents
// But currently, agents might need both text and other models (like image generation).
const activeConfigTypeOptions = computed(() => {
  return configTypes
})

const currentConfigTypeData = computed(() =>
  configTypes.find(t => t.id === activeConfigType.value)
)

const FULL_DISPLAY_ORDER = ['text', 'image', 'vision', 'video', 'audio', 'embedding']

const displayedModelTypes = computed(() => {
  const allowed = currentConfigTypeData.value?.allowed_model_types
  return Array.isArray(allowed) && allowed.length > 0 ? allowed : FULL_DISPLAY_ORDER
})

const supportsTextModel = computed(() => displayedModelTypes.value.includes('text'))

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
  const keys = apiKeys.value.filter(k => k.config_type === 'default' && (k.model_type || 'text') === form.value.model_type)
  return keys.sort((a, b) => {
    if (a.is_active !== b.is_active) return a.is_active ? -1 : 1
    return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  })
})

function importFromDefault(dk) {
  form.value.provider = dk.provider
  form.value.provider_name = dk.provider_name
  form.value.base_url = dk.base_url
  form.value.model_name = dk.model_name
  form.value.notes = dk.notes || ''
  form.value.import_from_id = dk.id
  form.value.api_key = ''
  ElMessage.success(`导入成功: ${dk.provider_name}`)
}

const apiKeys = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)
const showKey = ref(false)
const modalMode = ref('create')
const editingId = ref(null)
const form = ref({
  modelCategory: 'text',  // UI toggle state
  model_type: 'text',     // API field
  provider: 'qianwen',
  provider_name: '通义千问',
  api_key: '',
  base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
  model_name: 'qwen-plus',
  config_type: 'default',
  notes: '',
  import_from_id: null,
})

const currentAvailablePresets = computed(() => {
  if (form.value.modelCategory === 'text') {
    return textPresets
  }
  return multimodalPresets.filter(p => p.model_type === form.value.model_type)
})

const currentPreset = computed(() =>
  currentAvailablePresets.value.find(p => p.provider === form.value.provider)
)

// ─── 显示格式化 ──────────────────────────────
function modelTypeName(typeId) {
  if (!typeId || typeId === 'text') return '文本模型'
  const mt = multimodalModelTypes.find(t => t.id === typeId)
  return mt ? mt.name : typeId
}

// ─── 供应商图标 & 官网 ──────────────────────────────
function getPresetConfig(provider, model_type) {
  if (model_type === 'text' || !model_type) {
    return textPresets.find(p => p.provider === provider)
  }
  return multimodalPresets.find(p => p.provider === provider && p.model_type === model_type)
}

function providerIcon(provider) {
  // Simplistic fallback ignoring type for list view icon lookup
  let preset = textPresets.find(p => p.provider === provider) || multimodalPresets.find(p => p.provider === provider)
  return preset?.icon || '…'
}

function getWebsite(provider) {
  let preset = textPresets.find(p => p.provider === provider) || multimodalPresets.find(p => p.provider === provider)
  return preset?.website || ''
}

// ─── 生命周期 ───────────────────────────────────
onMounted(() => loadApiKeys())

watch(currentConfigTypeData, (configType) => {
  const allowed = Array.isArray(configType?.allowed_model_types) && configType.allowed_model_types.length > 0
    ? configType.allowed_model_types
    : FULL_DISPLAY_ORDER
  if (!allowed.includes(activeModelType.value)) {
    activeModelType.value = configType?.default_model_type || allowed[0] || 'text'
  }
}, { immediate: true })

// ─── 加载数据 ───────────────────────────────────
async function loadApiKeys() {
  loading.value = true
  try {
    const { data } = await profileApi.getApiKeys()
    apiKeys.value = data
  } catch (e) {
    console.error('加载 API Key 列表失败:', e)
  } finally {
    loading.value = false
  }
}

// ─── 弹窗操作 ───────────────────────────────────
function openCreateModal() {
  modalMode.value = 'create'
  editingId.value = null
  showKey.value = false
  const defaultModelType = currentConfigTypeData.value?.default_model_type || activeModelType.value
  const normalizedModelType = displayedModelTypes.value.includes(activeModelType.value)
    ? activeModelType.value
    : defaultModelType
  form.value = {
    modelCategory: normalizedModelType === 'text' ? 'text' : 'multimodal',
    model_type: normalizedModelType,
    provider: '',
    provider_name: '',
    api_key: '',
    base_url: '',
    model_name: '',
    config_type: activeConfigType.value,
    notes: '',
    import_from_id: null,
  }
  selectFirstPreset()
  showModal.value = true
}

function openEditModal(key) {
  modalMode.value = 'edit'
  editingId.value = key.id
  showKey.value = false
  form.value = {
    modelCategory: key.model_type === 'text' ? 'text' : 'multimodal',
    model_type: key.model_type || 'text',
    provider: key.provider,
    provider_name: key.provider_name,
    api_key: '',
    base_url: key.base_url,
    model_name: key.model_name,
    config_type: key.config_type,
    notes: key.notes || '',
    import_from_id: null,
  }
  showModal.value = true
}

function selectPreset(preset) {
  form.value.provider = preset.provider
  form.value.provider_name = preset.name
  form.value.base_url = preset.base_url
  form.value.model_name = preset.default_model
  form.value.import_from_id = null
  // Do not alter model_type on preset select unless specified by preset itself (for multimodal forms)
  if (preset.model_type) {
    form.value.model_type = preset.model_type;
  }
}

function selectFirstPreset() {
  if (currentAvailablePresets.value.length > 0) {
    selectPreset(currentAvailablePresets.value[0])
  } else {
    // Fallback to custom if no presets for this category
    selectPreset({
      provider: 'other',
      name: '自定义',
      base_url: '',
      default_model: '',
    })
  }
}

// ─── 提交表单 ───────────────────────────────────
async function handleSubmit() {
  if (!form.value.api_key && modalMode.value === 'create' && !form.value.import_from_id) {
    ElMessage.warning('请输入 API Key')
    return
  }
  if (!form.value.base_url) {
    ElMessage.warning('请输入 Base URL')
    return
  }
  if (!form.value.model_name) {
    ElMessage.warning('请输入模型名称')
    return
  }

  saving.value = true
  try {
    if (modalMode.value === 'create') {
      await profileApi.createApiKey({
        provider: form.value.provider,
        provider_name: form.value.provider_name,
        api_key: form.value.api_key,
        base_url: form.value.base_url,
        model_name: form.value.model_name,
        model_type: form.value.model_type,
        config_type: form.value.config_type,
        notes: form.value.notes,
        import_from_id: form.value.import_from_id,
        is_active: currentApiKeys.value.length === 0,
      })
      ElMessage.success('配置创建成功')
    } else {
      const payload = {
        provider: form.value.provider,
        provider_name: form.value.provider_name,
        base_url: form.value.base_url,
        model_name: form.value.model_name,
        model_type: form.value.model_type,
        config_type: form.value.config_type,
        notes: form.value.notes,
      }
      if (form.value.api_key) {
        payload.api_key = form.value.api_key
      }
      await profileApi.updateApiKey(editingId.value, payload)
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

// ─── 激活配置 ───────────────────────────────────
async function handleActivate(key) {
  try {
    await profileApi.activateApiKey(key.id)
    await loadApiKeys()
    ElMessage.success(`已切换到 ${key.provider_name}`)
  } catch (e) {
    ElMessage.error('切换失败: ' + (e.response?.data?.detail || e.message))
  }
}

// ─── 删除配置 ───────────────────────────────────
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
/* ===== 卡片（复用 ProfileView 风格） ===== */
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

/* ===== Tab ===== */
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

/* ===== 空状态 ===== */
.empty-state {
  padding: 8px 0 12px;
}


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

.sub-tab.active {
  border-color: var(--cinnabar);
}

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

.provider-badge.other {
  font-size: 16px;
}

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

.key-value.link:hover {
  text-decoration: underline;
}

.key-card-actions {
  display: flex;
  gap: 8px;
  border-top: 1px solid var(--border-color);
  padding-top: 12px;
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

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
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

/* ===== 弹窗 ===== */
.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  animation: fadeIn 0.2s ease;
}

.modal-container {
  background: #f7f3ed;
  /* Completely opaque background */
  border-radius: var(--radius-lg, 16px);
  width: 520px;
  max-width: 90vw;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.2);
  border: 1px solid var(--border-color);
  animation: slideUp 0.3s ease;
}

.modal-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 24px 28px 0;
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2px;
}

.modal-header .icon-seal {
  width: 28px;
  height: 28px;
  border: 2px solid var(--cinnabar);
  border-radius: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: var(--cinnabar);
  font-weight: 700;
  transform: rotate(-3deg);
}

.modal-body {
  padding: 20px 28px;
}

.modal-footer {
  padding: 16px 28px 24px;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

/* ===== 表单 ===== */
.form-group {
  margin-bottom: 18px;
}

.form-label {
  display: block;
  font-family: var(--font-display);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 2px;
  margin-bottom: 8px;
  color: var(--ink-black);
}

.form-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.form-label-row .form-label {
  margin-bottom: 0;
}

.provider-link {
  font-size: 12px;
  color: var(--cinnabar);
  text-decoration: none;
  font-family: var(--font-body);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 4px;
  transition: opacity 0.2s ease;
}

.provider-link:hover {
  opacity: 0.8;
}

.icon-link {
  font-size: 10px;
  font-family: 'SF Mono', 'Cascadia Code', monospace;
}

.form-input {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 14px;
  border: 1.5px solid var(--border-color);
  border-radius: var(--radius-sm, 6px);
  font-family: 'SF Mono', 'Cascadia Code', monospace;
  font-size: 14px;
  background: var(--bg-body);
  color: var(--text-primary);
  transition: border-color 0.3s ease;
}

.form-input:focus {
  outline: none;
  border-color: var(--cinnabar);
  box-shadow: 0 0 0 3px var(--cinnabar-glow);
}

.input-with-toggle {
  position: relative;
}

.input-with-toggle .form-input {
  padding-right: 60px;
}

.toggle-btn {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
  letter-spacing: 1px;
  font-weight: 600;
}

.toggle-btn:hover {
  color: var(--cinnabar);
}

/* ===== 供应商选择器 ===== */
.provider-selector {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.provider-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 8px;
  border: 1.5px solid var(--border-color);
  border-radius: var(--radius-sm, 6px);
  background: var(--bg-body);
  cursor: pointer;
  transition: all 0.3s ease;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 1px;
  color: var(--text-muted);
}

.provider-option:hover {
  border-color: var(--border-strong);
  color: var(--text-primary);
}

.provider-option.selected {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: rgba(191, 72, 46, 0.04);
}

.provider-option-icon {
  width: 32px;
  height: 32px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 900;
  font-size: 20px;
  background: var(--bg-body);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  transition: all 0.3s ease;
}

.provider-option.selected .provider-option-icon {
  border-color: var(--cinnabar);
}

.provider-notes {
  margin-top: 8px;
  font-size: 11px;
  color: var(--text-muted);
  background: var(--bg-body);
  padding: 6px 10px;
  border-radius: var(--radius-sm, 6px);
  border: 1px dashed var(--border-color);
  letter-spacing: 1px;
}

/* ===== 模型推荐 ===== */
.model-hints {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  flex-wrap: wrap;
}

.hint-label {
  font-size: 12px;
  color: var(--text-muted);
  letter-spacing: 1px;
}

.model-hint-tag {
  padding: 2px 10px;
  border: 1px solid var(--border-color);
  border-radius: 20px;
  font-size: 12px;
  font-family: 'SF Mono', 'Cascadia Code', monospace;
  background: var(--bg-body);
  color: var(--text-muted);
  cursor: pointer;
  transition: all 0.2s ease;
}

.model-hint-tag:hover {
  border-color: var(--cinnabar);
  color: var(--cinnabar);
  background: rgba(191, 72, 46, 0.04);
}

/* ===== 动画 ===== */
@keyframes fadeIn {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(24px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.anim-1 {
  animation: fadeInUp 0.6s 0.05s ease both;
}

/* ===== 导入 ===== */
.import-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 6px;
}

.import-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
}

.import-btn .provider-option-icon {
  width: 20px;
  height: 20px;
  font-size: 14px;
  border: none;
  background: transparent;
}

.import-btn-model {
  font-family: 'SF Mono', 'Cascadia Code', monospace;
  font-size: 11px;
  color: var(--text-muted);
  font-weight: normal;
}

.active-tag-sm {
  background: var(--cinnabar);
  color: #fff;
  border-radius: 12px;
  padding: 2px 6px;
  font-size: 10px;
  font-weight: 700;
}
</style>
