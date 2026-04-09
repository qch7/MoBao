<template>
  <div class="modal-overlay" :class="{ show: visible }" @click.self="close" @keydown.esc="close" role="dialog" aria-modal="true" :aria-label="mode === 'create' ? '新建身份卡' : '编辑身份卡'">
    <div class="modal-content card">
      <div class="card-title">
        <span class="icon-seal">{{ mode === 'create' ? '新' : '编' }}</span>
        {{ mode === 'create' ? '新建身份卡' : '编辑身份卡' }}
      </div>
      <div class="form-grid">
        <div class="form-group full-width">
          <label>身份卡名称</label>
          <input class="form-input" type="text" v-model="form.name"
            :placeholder="mode === 'create' ? '如：高二语文教师' : ''">
        </div>
        <div class="form-group">
          <label>年级</label>
          <el-select v-model="form.grade" placeholder="请选择年级" clearable
            popper-class="ink-select-dropdown" class="ink-select">
            <el-option v-for="g in gradeOptions" :key="g" :label="g" :value="g" />
          </el-select>
        </div>
        <div class="form-group">
          <label>学科 / 专业</label>
          <el-select v-model="form._subjectSelect" placeholder="请选择" clearable
            popper-class="ink-select-dropdown" class="ink-select"
            @change="onSubjectChange">
            <el-option v-for="s in subjectOptions" :key="s" :label="s" :value="s" />
          </el-select>
          <input v-if="form._subjectSelect === '其他'" class="form-input" type="text"
            v-model="form.subject" placeholder="请输入科目名称" style="margin-top:6px;">
        </div>
        <div class="form-group">
          <label>性别</label>
          <el-select v-model="form.gender" placeholder="请选择" clearable
            popper-class="ink-select-dropdown" class="ink-select">
            <el-option label="男" value="男" />
            <el-option label="女" value="女" />
          </el-select>
        </div>
        <div class="form-group">
          <label>年龄</label>
          <input class="form-input" type="number" v-model.number="form.age"
            :placeholder="mode === 'create' ? '如：38' : ''" min="18" max="80">
        </div>
        <div class="form-group">
          <label>教龄（年）</label>
          <input class="form-input" type="number" v-model.number="form.teaching_years"
            :placeholder="mode === 'create' ? '如：15' : ''" min="0" max="50">
        </div>
        <div class="form-group">
          <label>所在地区</label>
          <input class="form-input" type="text" v-model="form.region"
            :placeholder="mode === 'create' ? '如：北京市' : ''">
        </div>
        <div class="form-group full-width">
          <label>教学风格</label>
          <div class="style-selector">
            <label
              v-for="s in allStyleOptions"
              :key="s"
              class="style-option"
              :class="{ selected: form.teaching_styles.includes(s) }"
              @click.prevent="toggleStyle(s)"
            >{{ s }}</label>
          </div>
          <div class="custom-style-input">
            <input
              type="text"
              v-model="customStyleInput"
              placeholder="输入自定义风格"
              maxlength="20"
              @keydown.enter.prevent="addCustomStyle"
            >
            <button type="button" class="btn btn-ghost btn-sm" @click="addCustomStyle">添加</button>
          </div>
        </div>
        <div v-if="mode === 'create'" class="form-group full-width"
          style="flex-direction:row; align-items:center; gap:8px;">
          <input type="checkbox" v-model="form.is_default" id="setDefault"
            style="accent-color:var(--cinnabar); width:16px; height:16px;">
          <label for="setDefault" style="font-size:13px; color:var(--text-primary); letter-spacing:1px;">
            设为默认身份卡
          </label>
        </div>
      </div>
      <div class="card-actions" style="margin-top: 20px;">
        <button class="btn btn-ghost" @click="close">取消</button>
        <button class="btn btn-primary" @click="handleSubmit" :disabled="saving">
          {{ saving
            ? (mode === 'create' ? '创建中...' : '保存中...')
            : (mode === 'create' ? '创建身份卡' : '保存修改') }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  GRADE_OPTIONS as gradeOptions,
  TEACHING_STYLE_OPTIONS as styleOptions,
  getSubjectOptions,
} from '../../constants/education'

const props = defineProps({
  visible: Boolean,
  mode: {
    type: String,
    default: 'create', // 'create' | 'edit'
  },
  initialData: {
    type: Object,
    default: null,
  },
  saving: Boolean,
})

const emit = defineEmits(['update:visible', 'submit'])

// ─── 选项列表 ───────────────────────────────────
const customStyleInput = ref('')

// ─── 表单 ────────────────────────────────────────
const form = reactive({
  name: '', grade: '', subject: '', gender: '', age: null,
  teaching_years: null, region: '', teaching_styles: [], is_default: false,
  _subjectSelect: '',
})

// 当弹窗打开或 initialData 变化时，重置表单
watch(() => props.visible, (val) => {
  if (val) {
    customStyleInput.value = ''
    if (props.mode === 'edit' && props.initialData) {
      const card = props.initialData
      const opts = subjectOptions.value
      const isPreset = opts.includes(card.subject)
      Object.assign(form, {
        name: card.name,
        grade: card.grade,
        subject: card.subject,
        gender: card.gender,
        age: card.age,
        teaching_years: card.teaching_years,
        region: card.region,
        teaching_styles: [...(card.teaching_styles || [])],
        _subjectSelect: isPreset ? card.subject : (card.subject ? '其他' : ''),
      })
    } else {
      Object.assign(form, {
        name: '', grade: '', subject: '', gender: '', age: null,
        teaching_years: null, region: '', teaching_styles: [], is_default: false,
        _subjectSelect: '',
      })
    }
  }
})

// ─── 学科联动 ────────────────────────────────────
const subjectOptions = computed(() => getSubjectOptions(form.grade))

function onSubjectChange() {
  if (form._subjectSelect !== '其他') {
    form.subject = form._subjectSelect
  } else {
    form.subject = ''
  }
}

// 切换年级时重置学科
watch(() => form.grade, () => {
  form._subjectSelect = ''
  form.subject = ''
})

// ─── 教学风格 ────────────────────────────────────
const allStyleOptions = computed(() => {
  const custom = (form.teaching_styles || []).filter(s => !styleOptions.includes(s))
  return [...styleOptions, ...custom]
})

function toggleStyle(style) {
  const idx = form.teaching_styles.indexOf(style)
  if (idx > -1) {
    form.teaching_styles.splice(idx, 1)
  } else if (form.teaching_styles.length < 4) {
    form.teaching_styles.push(style)
  } else {
    ElMessage.warning('最多选择 4 项教学风格')
  }
}

function addCustomStyle() {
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

// ─── 提交 ────────────────────────────────────────
function close() {
  emit('update:visible', false)
}

function handleSubmit() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入身份卡名称')
    return
  }
  emit('submit', { ...form, teaching_styles: [...form.teaching_styles] })
}
</script>

<style scoped>
/* ===== 卡片通用 ===== */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  padding: 28px 32px;
  transition: var(--transition);
  position: relative;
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

/* ===== 教学风格选择器 ===== */
.style-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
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

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

/* ===== 响应式 ===== */
@media (max-width: 700px) {
  .form-grid { grid-template-columns: 1fr; }
  .form-group.full-width { grid-column: span 1; }
}
</style>
