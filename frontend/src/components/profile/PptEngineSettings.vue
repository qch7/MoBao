<template>
  <section class="card anim-1">
    <div class="card-title">
      <span class="icon-seal">引</span>
      PPT 生成引擎
      <span v-if="state" class="effective-tip">当前生效：{{ engineName(state.effective) }}</span>
    </div>

    <div class="config-desc">
      <span class="icon-seal">注</span>
      选择生成课件 PPT 时使用的引擎。所选引擎生成失败时会自动改用「模板快速生成」，保证能够出稿。
    </div>

    <div v-if="loading" class="state-text">正在读取引擎配置…</div>
    <div v-else-if="loadError" class="state-text error">
      {{ loadError }}
      <button class="btn btn-ghost btn-sm" @click="loadState">重试</button>
    </div>

    <template v-else-if="state">
      <div v-if="selectedUnavailable" class="warn-tip">
        你选择的「{{ engineName(state.selected) }}」当前不可用，生成时将使用「{{ engineName(state.effective) }}」。
      </div>

      <div class="engine-grid" role="radiogroup" aria-label="PPT 生成引擎">
        <button
          type="button"
          class="engine-card"
          role="radio"
          :aria-checked="state.selected === null"
          :class="{ active: state.selected === null }"
          :disabled="saving"
          @click="selectEngine(null)"
        >
          <div class="engine-head">
            <span class="engine-name">跟随系统默认</span>
            <span v-if="state.selected === null" class="badge on">已选择</span>
          </div>
          <p class="engine-desc">
            使用服务器配置的默认引擎（当前为「{{ engineName(state.default) }}」），由管理员统一调整。
          </p>
        </button>

        <button
          v-for="engine in state.engines"
          :key="engine.id"
          type="button"
          class="engine-card"
          role="radio"
          :aria-checked="state.selected === engine.id"
          :class="{ active: state.selected === engine.id, unavailable: !engine.available }"
          :disabled="saving || !engine.available"
          @click="selectEngine(engine.id)"
        >
          <div class="engine-head">
            <span class="engine-name">{{ engine.name }}</span>
            <span v-if="engine.is_default" class="badge default">系统默认</span>
            <span v-if="!engine.available" class="badge off">不可用</span>
            <span v-else-if="state.selected === engine.id" class="badge on">已选择</span>
          </div>
          <p class="engine-desc">{{ engine.description }}</p>
          <p v-if="!engine.available" class="engine-reason">{{ engine.reason }}</p>
        </button>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { profileApi } from '../../api'

const state = ref(null)
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)

const engineName = (id) => {
  if (!id) return '跟随系统默认'
  return state.value?.engines?.find((e) => e.id === id)?.name || id
}

const selectedUnavailable = computed(() => {
  const selected = state.value?.selected
  if (!selected) return false
  return !state.value.engines.find((e) => e.id === selected)?.available
})

async function loadState() {
  loading.value = true
  loadError.value = ''
  try {
    const { data } = await profileApi.getPptEngine()
    state.value = data
  } catch (e) {
    loadError.value = '读取 PPT 引擎配置失败：' + (e.response?.data?.detail || e.message)
  } finally {
    loading.value = false
  }
}

async function selectEngine(engineId) {
  if (saving.value || state.value?.selected === engineId) return
  saving.value = true
  try {
    const { data } = await profileApi.setPptEngine(engineId)
    state.value = data
    ElMessage.success(engineId ? `已切换为「${engineName(engineId)}」` : '已改为跟随系统默认')
  } catch (e) {
    ElMessage.error('切换失败：' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

onMounted(loadState)
</script>

<style scoped>
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  padding: 28px 32px;
  transition: var(--transition);
  margin-bottom: 24px;
}

.card:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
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

.icon-seal {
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

.effective-tip {
  margin-left: auto;
  font-family: var(--font-body);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 1px;
  color: var(--text-muted);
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
  flex-shrink: 0;
}

.state-text {
  font-size: 13px;
  color: var(--text-muted);
  padding: 8px 0;
  display: flex;
  align-items: center;
  gap: 12px;
}

.state-text.error { color: #b45309; }

.warn-tip {
  font-size: 12px;
  color: #92400e;
  background: rgba(245, 158, 11, 0.08);
  border: 1px solid rgba(245, 158, 11, 0.35);
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 16px;
}

.engine-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 14px;
}

.engine-card {
  text-align: left;
  font: inherit;
  color: inherit;
  background: transparent;
  border: 1.5px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  padding: 16px 18px;
  cursor: pointer;
  transition: all 0.25s ease;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.engine-card:hover:not(:disabled) {
  border-color: var(--border-strong);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

.engine-card:focus-visible {
  outline: 2px solid var(--cinnabar);
  outline-offset: 2px;
}

.engine-card.active {
  border-color: var(--cinnabar);
  background: linear-gradient(135deg, rgba(191, 72, 46, 0.05), rgba(191, 72, 46, 0.01));
}

.engine-card:disabled { cursor: not-allowed; }

.engine-card.unavailable { opacity: 0.6; }

.engine-head {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.engine-name {
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
  margin-right: auto;
}

.badge {
  font-size: 10px;
  padding: 2px 8px;
  border-radius: 20px;
  font-weight: 700;
  letter-spacing: 1px;
  white-space: nowrap;
}

.badge.on { background: var(--cinnabar); color: #fff; }
.badge.default { background: rgba(61, 90, 128, 0.1); color: var(--indigo, #3d5a80); }
.badge.off { background: rgba(107, 114, 128, 0.12); color: var(--text-muted); }

.engine-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
}

.engine-reason {
  margin: 0;
  font-size: 12px;
  color: #b45309;
}

.btn {
  border: none;
  border-radius: var(--radius-sm, 6px);
  font-family: var(--font-body);
  font-weight: 700;
  cursor: pointer;
  transition: var(--transition);
}

.btn-ghost {
  background: transparent;
  border: 1.5px solid var(--border-strong);
  color: var(--text-primary);
}

.btn-sm {
  padding: 4px 14px;
  font-size: 11px;
  letter-spacing: 1px;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.6s 0.05s ease both; }
</style>
