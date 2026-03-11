<template>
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
        <div class="id-card-seal">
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
          @click="$emit('set-default', card.id)"
        >设为默认</button>
        <button class="btn-text" @click="$emit('edit', card)">编辑</button>
        <button class="btn-text danger" @click="$emit('delete', card)">删除</button>
      </div>
    </div>

    <!-- 新增卡片占位 -->
    <div class="id-card-add" @click="$emit('create')">
      <div class="add-icon">+</div>
      <span>新建身份卡</span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  cards: {
    type: Array,
    default: () => [],
  },
})

defineEmits(['create', 'edit', 'delete', 'set-default'])

function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}
</script>

<style scoped>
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

/* ===== 响应式 ===== */
@media (max-width: 700px) {
  .id-card-list { grid-template-columns: 1fr; }
  .id-card-tags { grid-template-columns: repeat(2, 1fr); }
}
</style>
