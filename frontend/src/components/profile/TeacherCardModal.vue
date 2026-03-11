<template>
  <div class="modal-overlay" :class="{ show: visible }" @click.self="close">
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
            popper-class="profile-select-dropdown" class="profile-select">
            <el-option v-for="g in gradeOptions" :key="g" :label="g" :value="g" />
          </el-select>
        </div>
        <div class="form-group">
          <label>学科 / 专业</label>
          <el-select v-model="form._subjectSelect" placeholder="请选择" clearable
            popper-class="profile-select-dropdown" class="profile-select"
            @change="onSubjectChange">
            <el-option v-for="s in subjectOptions" :key="s" :label="s" :value="s" />
          </el-select>
          <input v-if="form._subjectSelect === '其他'" class="form-input" type="text"
            v-model="form.subject" placeholder="请输入科目名称" style="margin-top:6px;">
        </div>
        <div class="form-group">
          <label>性别</label>
          <el-select v-model="form.gender" placeholder="请选择" clearable
            popper-class="profile-select-dropdown" class="profile-select">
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
          <label>教学风格（选择或自定义 1-4 项）</label>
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
              placeholder="输入自定义风格，按回车添加"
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
const subjectOptions = computed(() =>
  form.grade === '大学' ? universitySubjectOptions : k12SubjectOptions
)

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
.profile-select :deep(.el-select__selected-item) {
  color: var(--text-primary);
  font-size: 14px;
}
.profile-select :deep(.el-select__placeholder) {
  color: var(--text-muted);
  font-size: 14px;
}
.profile-select :deep(.el-select__caret) {
  color: var(--text-muted);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1), color 0.25s ease;
  font-size: 14px;
}
.profile-select :deep(.el-select__wrapper.is-focused .el-select__caret) {
  color: var(--cinnabar);
}
.profile-select :deep(.el-select__caret.el-icon .el-select__icon) {
  font-size: 13px;
}
.profile-select :deep(.el-select__suffix) {
  gap: 4px;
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

/* 悬停态 */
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
