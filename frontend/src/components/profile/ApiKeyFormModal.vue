<template>
  <teleport to="body">
    <div v-if="visible" class="modal-mask" @click.self="$emit('close')" @keydown.esc="$emit('close')" role="dialog" aria-modal="true" :aria-label="mode === 'create' ? '新增模型配置' : '编辑模型配置'">
      <div class="modal-container">
        <div class="modal-header">
          <span class="icon-seal">{{ mode === 'create' ? '增' : '编' }}</span>
          {{ mode === 'create' ? '新增模型配置' : '编辑模型配置' }}
        </div>

        <div class="modal-body">
          <!-- 从默认配置导入 -->
          <div v-if="mode === 'create' && configType !== 'default' && defaultApiKeys.length > 0" class="form-group">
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
          <div v-if="mode === 'create' && supportsTextModel" class="form-group config-tabs inline-tabs">
            <button class="config-tab" :class="{ active: form.modelCategory === 'text' }"
              @click="form.modelCategory = 'text'; form.model_type = 'text'; selectFirstPreset()" type="button">
              文本模型
            </button>
            <button class="config-tab" :class="{ active: form.modelCategory === 'multimodal' }"
              @click="form.modelCategory = 'multimodal'; form.model_type = 'image'; selectFirstPreset()" type="button">
              多模态模型
            </button>
          </div>

          <div v-if="form.modelCategory === 'multimodal' || (mode === 'edit' && form.model_type !== 'text')" class="form-group">
            <label class="form-label">多模态类别</label>
            <div class="config-tabs inline-tabs">
              <button v-for="mt in multimodalModelTypes" :key="mt.id" class="config-tab"
                :class="{ active: form.model_type === mt.id }" @click="form.model_type = mt.id; selectFirstPreset()" type="button">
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
                :placeholder="mode === 'edit' ? '留空则不修改' : (form.import_from_id ? '已导入 (直接保存,或输入新Key覆盖)' : 'sk-xxxxxxxx')" />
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
              <button v-for="m in currentPreset.models" :key="m" class="model-hint-tag" @click="form.model_name = m" type="button">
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
          <button class="btn btn-ghost" @click="$emit('close')">取消</button>
          <button class="btn btn-primary" :disabled="saving" @click="handleSubmit">
            {{ saving ? '保存中...' : '保存' }}
          </button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { llmProviderPresets as textPresets } from '../../config/llmProviders'
import { multimodalPresets, multimodalModelTypes } from '../../config/multimodal'

const props = defineProps({
  visible: { type: Boolean, default: false },
  mode: { type: String, default: 'create' },
  editingKey: { type: Object, default: null },
  configType: { type: String, default: 'default' },
  defaultApiKeys: { type: Array, default: () => [] },
  displayedModelTypes: { type: Array, default: () => [] },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'submit'])

const showKey = ref(false)
const form = ref(createEmptyForm())

const supportsTextModel = computed(() => props.displayedModelTypes.includes('text'))

const currentAvailablePresets = computed(() => {
  if (form.value.modelCategory === 'text') return textPresets
  return multimodalPresets.filter(p => p.model_type === form.value.model_type)
})

const currentPreset = computed(() =>
  currentAvailablePresets.value.find(p => p.provider === form.value.provider)
)

function createEmptyForm() {
  return {
    modelCategory: 'text',
    model_type: 'text',
    provider: '',
    provider_name: '',
    api_key: '',
    base_url: '',
    model_name: '',
    config_type: 'default',
    notes: '',
    import_from_id: null,
  }
}

watch(() => props.visible, (val) => {
  if (!val) return
  showKey.value = false
  if (props.mode === 'edit' && props.editingKey) {
    form.value = {
      modelCategory: props.editingKey.model_type === 'text' ? 'text' : 'multimodal',
      model_type: props.editingKey.model_type || 'text',
      provider: props.editingKey.provider,
      provider_name: props.editingKey.provider_name,
      api_key: '',
      base_url: props.editingKey.base_url,
      model_name: props.editingKey.model_name,
      config_type: props.editingKey.config_type,
      notes: props.editingKey.notes || '',
      import_from_id: null,
    }
  } else {
    const defaultModelType = props.displayedModelTypes[0] || 'text'
    form.value = {
      ...createEmptyForm(),
      model_type: defaultModelType,
      modelCategory: defaultModelType === 'text' ? 'text' : 'multimodal',
      config_type: props.configType,
    }
    selectFirstPreset()
  }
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

function selectPreset(preset) {
  form.value.provider = preset.provider
  form.value.provider_name = preset.name
  form.value.base_url = preset.base_url
  form.value.model_name = preset.default_model
  form.value.import_from_id = null
  if (preset.model_type) {
    form.value.model_type = preset.model_type
  }
}

function selectFirstPreset() {
  if (currentAvailablePresets.value.length > 0) {
    selectPreset(currentAvailablePresets.value[0])
  } else {
    selectPreset({ provider: 'other', name: '自定义', base_url: '', default_model: '' })
  }
}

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

function handleSubmit() {
  if (!form.value.api_key && props.mode === 'create' && !form.value.import_from_id) {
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
  emit('submit', { ...form.value })
}
</script>

<style scoped>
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
.form-group { margin-bottom: 18px; }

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

.form-label-row .form-label { margin-bottom: 0; }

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

.provider-link:hover { opacity: 0.8; }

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

.input-with-toggle { position: relative; }
.input-with-toggle .form-input { padding-right: 60px; }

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

.toggle-btn:hover { color: var(--cinnabar); }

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

/* ===== Tabs ===== */
.config-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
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

/* ===== Buttons ===== */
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

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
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

.type-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(61, 90, 128, 0.08);
  color: var(--text-muted);
}

.active-tag-sm {
  background: var(--cinnabar);
  color: #fff;
  border-radius: 12px;
  padding: 2px 6px;
  font-size: 10px;
  font-weight: 700;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}
</style>
