<template>
  <section class="overview-shell anim-1">
    <div class="overview-header">
      <div class="card-title">
        <span class="icon-seal">数</span>
        教学数据
      </div>
      <div class="range-pill">近 7 天</div>
    </div>

    <div class="kpi-grid">
      <div v-for="item in kpis" :key="item.key" class="kpi-card" :class="item.className">
        <div class="kpi-meta">
          <span class="kpi-icon">{{ item.icon }}</span>
          <span>{{ item.label }}</span>
        </div>
        <div class="kpi-number">{{ formatNumber(item.value) }}</div>
        <div class="kpi-sub">{{ item.sub }}</div>
      </div>
    </div>

    <div class="chart-grid">
      <section class="panel trend-panel">
        <div class="panel-head">
          <h3>活跃趋势</h3>
          <span>{{ formatNumber(weekTotal) }} 次活动</span>
        </div>
        <div class="trend-chart" aria-label="近七天活跃趋势">
          <div v-for="day in activityRows" :key="day.date" class="trend-day">
            <div class="bar-stack">
              <span
                class="bar messages"
                :style="{ height: barHeight(day.messages) }"
                :title="`对话 ${day.messages}`"
              />
              <span
                class="bar coursewares"
                :style="{ height: barHeight(day.coursewares) }"
                :title="`课件 ${day.coursewares}`"
              />
              <span
                class="bar uploads"
                :style="{ height: barHeight(day.uploads) }"
                :title="`上传 ${day.uploads}`"
              />
            </div>
            <span class="day-label">{{ day.label }}</span>
          </div>
        </div>
        <div class="legend-row">
          <span><i class="legend-dot messages" />对话</span>
          <span><i class="legend-dot coursewares" />课件</span>
          <span><i class="legend-dot uploads" />上传</span>
        </div>
      </section>

      <section class="panel type-panel">
        <div class="panel-head">
          <h3>产物类型</h3>
          <span>{{ formatNumber(totalTypes) }} 个主产物</span>
        </div>
        <div class="donut-layout">
          <div class="donut" :style="{ background: donutGradient }">
            <div class="donut-core">
              <strong>{{ formatNumber(totalTypes) }}</strong>
              <span>产物</span>
            </div>
          </div>
          <div class="type-list">
            <div v-if="typeItems.length === 0" class="empty-line">暂无产物</div>
            <div v-for="item in typeItems" :key="item.type" class="type-row">
              <span class="type-name">
                <i :style="{ background: item.color }" />
                {{ item.label }}
              </span>
              <span class="type-count">{{ formatNumber(item.count) }}</span>
            </div>
          </div>
        </div>
      </section>
    </div>

    <div class="detail-grid">
      <section class="panel knowledge-panel">
        <div class="panel-head">
          <h3>知识库构成</h3>
          <span>{{ formatNumber(stats.chunks || 0) }} 个知识块</span>
        </div>
        <div class="split-bars">
          <div class="split-row">
            <div class="split-label">
              <span>系统文档</span>
              <strong>{{ formatNumber(stats.systemDocuments || 0) }}</strong>
            </div>
            <div class="track">
              <span class="fill system" :style="{ width: splitWidth(stats.systemDocuments) }" />
            </div>
          </div>
          <div class="split-row">
            <div class="split-label">
              <span>个人文档</span>
              <strong>{{ formatNumber(stats.personalDocuments || 0) }}</strong>
            </div>
            <div class="track">
              <span class="fill personal" :style="{ width: splitWidth(stats.personalDocuments) }" />
            </div>
          </div>
        </div>
      </section>

      <section class="panel signal-panel">
        <div class="panel-head">
          <h3>使用效率</h3>
          <span>{{ formatNumber(stats.sessions || 0) }} 个会话</span>
        </div>
        <div class="signal-list">
          <div class="signal-item">
            <span>平均对话</span>
            <strong>{{ averageDialogues }}</strong>
          </div>
          <div class="signal-item">
            <span>素材上传</span>
            <strong>{{ formatNumber(stats.uploaded || 0) }}</strong>
          </div>
          <div class="signal-item">
            <span>身份卡</span>
            <strong>{{ formatNumber(cardCount) }}</strong>
          </div>
          <div class="signal-item">
            <span>个人库</span>
            <strong>{{ formatNumber(stats.libraries || 0) }}</strong>
          </div>
        </div>
      </section>

      <section class="panel status-panel">
        <div class="panel-head">
          <h3>课件状态</h3>
          <span>{{ formatNumber(stats.coursewares || 0) }} 次生成</span>
        </div>
        <div class="status-list">
          <div v-if="statusItems.length === 0" class="empty-line">暂无记录</div>
          <div v-for="item in statusItems" :key="item.status" class="status-row">
            <span>{{ item.label }}</span>
            <strong>{{ formatNumber(item.count) }}</strong>
          </div>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  stats: {
    type: Object,
    default: () => ({
      coursewares: 0,
      dialogues: 0,
      documents: 0,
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
    }),
  },
  cardCount: {
    type: Number,
    default: 0,
  },
})

const typeColors = ['var(--cinnabar)', 'var(--indigo)', 'var(--jade)', 'var(--amber)', '#8A6E4E']

const typeLabels = {
  ppt: '演示文稿',
  word: '讲义文档',
  game: '互动游戏',
  html: '网页课件',
  script: '脚本',
  image: '图片',
  pdf: 'PDF',
}

const statusLabels = {
  pending: '排队中',
  running: '生成中',
  success: '已完成',
  completed: '已完成',
  failed: '失败',
  error: '失败',
}

const kpis = computed(() => [
  { key: 'coursewares', label: '生成课件', value: props.stats.coursewares || 0, sub: `${formatNumber(props.stats.outputs || 0)} 个主产物`, icon: '课', className: 'tone-red' },
  { key: 'dialogues', label: '对话轮次', value: props.stats.dialogues || 0, sub: `${formatNumber(props.stats.sessions || 0)} 个会话`, icon: '问', className: 'tone-blue' },
  { key: 'documents', label: '知识文档', value: props.stats.documents || 0, sub: `${formatNumber(props.stats.chunks || 0)} 个知识块`, icon: '知', className: 'tone-green' },
  { key: 'cards', label: '身份卡', value: props.cardCount, sub: `${formatNumber(props.stats.libraries || 0)} 个个人库`, icon: '师', className: 'tone-gold' },
])

const activityRows = computed(() => {
  const rows = Array.isArray(props.stats.activity7d) ? props.stats.activity7d : []
  return rows.map((day) => ({
    date: day.date,
    label: day.label,
    messages: day.messages || 0,
    coursewares: day.coursewares || 0,
    uploads: day.uploads || 0,
    outputs: day.outputs || 0,
  }))
})

const weekTotal = computed(() => activityRows.value.reduce(
  (sum, day) => sum + day.messages + day.coursewares + day.uploads,
  0,
))

const maxActivity = computed(() => Math.max(
  1,
  ...activityRows.value.map((day) => day.messages + day.coursewares + day.uploads),
))

const typeItems = computed(() => {
  const rows = Array.isArray(props.stats.typeDistribution) ? props.stats.typeDistribution : []
  return rows.slice(0, 5).map((item, index) => ({
    type: item.type || 'unknown',
    label: typeLabels[item.type] || item.type || '未知',
    count: item.count || 0,
    color: typeColors[index % typeColors.length],
  }))
})

const totalTypes = computed(() => typeItems.value.reduce((sum, item) => sum + item.count, 0))

const donutGradient = computed(() => {
  if (!totalTypes.value) return 'conic-gradient(#EFE7DA 0% 100%)'

  let start = 0
  const stops = typeItems.value.map((item) => {
    const end = start + (item.count / totalTypes.value) * 100
    const stop = `${item.color} ${start}% ${end}%`
    start = end
    return stop
  })
  return `conic-gradient(${stops.join(', ')})`
})

const statusItems = computed(() => {
  const rows = Array.isArray(props.stats.coursewareStatus) ? props.stats.coursewareStatus : []
  return rows.map((item) => ({
    status: item.status || 'unknown',
    label: statusLabels[item.status] || item.status || '未知',
    count: item.count || 0,
  }))
})

const averageDialogues = computed(() => {
  const sessions = props.stats.sessions || 0
  if (!sessions) return '0.0'
  return ((props.stats.dialogues || 0) / sessions).toFixed(1)
})

const totalKnowledgeDocuments = computed(() => Math.max(1, props.stats.documents || 0))

function formatNumber(value) {
  return new Intl.NumberFormat('zh-CN').format(value || 0)
}

function barHeight(value) {
  if (!value) return '4px'
  return `${Math.max(10, (value / maxActivity.value) * 100)}%`
}

function splitWidth(value) {
  if (!value) return '4px'
  return `${Math.max(8, (value / totalKnowledgeDocuments.value) * 100)}%`
}
</script>

<style scoped>
.overview-shell {
  background: var(--bg-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg, 16px);
  padding: 28px 32px;
  transition: var(--transition);
  position: relative;
  margin-bottom: 24px;
}

.overview-shell::before {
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

.overview-shell:hover {
  border-color: var(--border-strong);
  box-shadow: var(--shadow-md);
}

.overview-shell:hover::before {
  opacity: 0.6;
}

.overview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 2px;
  color: var(--ink-black);
}

.icon-seal,
.kpi-icon {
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

.range-pill {
  padding: 5px 10px;
  border: 1px solid var(--border-color);
  border-radius: 999px;
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 1px;
  background: var(--bg-input, #FFFCF5);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

.kpi-card,
.panel {
  border: 1px solid var(--border-color);
  background: var(--bg-input, #FFFCF5);
  border-radius: var(--radius-md, 10px);
}

.kpi-card {
  padding: 16px;
  transition: var(--transition);
}

.kpi-card:hover,
.panel:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-sm);
}

.kpi-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-muted);
  font-size: 12px;
  letter-spacing: 1px;
}

.kpi-icon {
  width: 22px;
  height: 22px;
  font-size: 10px;
  border-width: 1.5px;
}

.kpi-number {
  margin-top: 12px;
  font-family: var(--font-display);
  font-size: 30px;
  font-weight: 900;
  line-height: 1;
}

.kpi-sub {
  margin-top: 8px;
  color: var(--text-muted);
  font-size: 12px;
}

.tone-red .kpi-number { color: var(--cinnabar); }
.tone-blue .kpi-number { color: var(--indigo); }
.tone-green .kpi-number { color: var(--jade); }
.tone-gold .kpi-number { color: var(--amber); }

.chart-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(280px, 0.65fr);
  gap: 16px;
  margin-bottom: 16px;
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.panel {
  padding: 18px;
  min-width: 0;
  transition: var(--transition);
}

.panel-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.panel-head h3 {
  margin: 0;
  font-family: var(--font-display);
  font-size: 15px;
  letter-spacing: 2px;
  color: var(--ink-black);
}

.panel-head span {
  color: var(--text-muted);
  font-size: 12px;
  white-space: nowrap;
}

.trend-chart {
  height: 150px;
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  align-items: end;
  gap: 10px;
  padding: 8px 4px 0;
  border-bottom: 1px solid var(--border-color);
}

.trend-day {
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  height: 100%;
}

.bar-stack {
  flex: 1;
  width: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 4px;
}

.bar {
  width: 16px;
  min-height: 4px;
  border-radius: 5px 5px 0 0;
  display: inline-block;
}

.bar.messages,
.legend-dot.messages {
  background: var(--indigo);
}

.bar.coursewares,
.legend-dot.coursewares {
  background: var(--cinnabar);
}

.bar.uploads,
.legend-dot.uploads {
  background: var(--jade);
}

.day-label {
  height: 16px;
  color: var(--text-muted);
  font-size: 11px;
  white-space: nowrap;
}

.legend-row {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 12px;
  color: var(--text-muted);
  font-size: 12px;
}

.legend-row span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.donut-layout {
  display: grid;
  grid-template-columns: 132px minmax(0, 1fr);
  align-items: center;
  gap: 18px;
}

.donut {
  width: 132px;
  height: 132px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.04);
}

.donut-core {
  width: 82px;
  height: 82px;
  border-radius: 50%;
  background: var(--bg-card);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.donut-core strong {
  font-family: var(--font-display);
  font-size: 22px;
  line-height: 1;
  color: var(--ink-black);
}

.donut-core span {
  margin-top: 5px;
  font-size: 11px;
  color: var(--text-muted);
}

.type-list,
.status-list,
.signal-list {
  display: grid;
  gap: 10px;
}

.type-row,
.status-row,
.signal-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: var(--text-muted);
  font-size: 13px;
}

.type-name {
  min-width: 0;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.type-name i {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  display: inline-block;
  flex: 0 0 auto;
}

.type-count,
.status-row strong,
.signal-item strong {
  color: var(--ink-black);
  font-family: var(--font-display);
  font-size: 16px;
}

.split-bars {
  display: grid;
  gap: 16px;
}

.split-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
  color: var(--text-muted);
  font-size: 13px;
}

.split-label strong {
  color: var(--ink-black);
}

.track {
  height: 10px;
  border-radius: 999px;
  background: rgba(138, 110, 78, 0.14);
  overflow: hidden;
}

.fill {
  height: 100%;
  min-width: 4px;
  border-radius: inherit;
  display: block;
}

.fill.system {
  background: var(--indigo);
}

.fill.personal {
  background: var(--jade);
}

.signal-list {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.signal-item {
  min-height: 54px;
  padding: 10px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm, 6px);
  background: rgba(255, 255, 255, 0.35);
}

.signal-item span {
  font-size: 12px;
}

.status-row {
  min-height: 28px;
  border-bottom: 1px dashed var(--border-color);
}

.status-row:last-child {
  border-bottom: none;
}

.empty-line {
  color: var(--text-muted);
  font-size: 13px;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(24px); }
  to { opacity: 1; transform: translateY(0); }
}

.anim-1 {
  animation: fadeInUp 0.6s 0.05s ease both;
}

@media (max-width: 1100px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .chart-grid,
  .detail-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 700px) {
  .overview-shell {
    padding: 22px 18px;
  }

  .overview-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .kpi-grid,
  .signal-list {
    grid-template-columns: 1fr;
  }

  .donut-layout {
    grid-template-columns: 1fr;
    justify-items: center;
  }

  .type-list {
    width: 100%;
  }

  .trend-chart {
    gap: 6px;
  }

  .bar {
    width: 10px;
  }
}
</style>
