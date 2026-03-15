<template>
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
        <div class="stat-number c4">{{ cardCount }}</div>
        <div class="stat-label">身份卡</div>
      </div>
    </div>
  </section>
</template>

<script setup>
defineProps({
  stats: {
    type: Object,
    default: () => ({ coursewares: 0, dialogues: 0, documents: 0 }),
  },
  cardCount: {
    type: Number,
    default: 0,
  },
})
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

/* ===== 动画 ===== */
@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 { animation: fadeInUp 0.6s 0.05s ease both; }

/* ===== 响应式 ===== */
@media (max-width: 700px) {
  .stats-bar { grid-template-columns: repeat(2, 1fr); }
}
</style>
