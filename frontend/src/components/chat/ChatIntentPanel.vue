<template>
  <aside class="chat-side glass-card">
    <div class="section-header">
      <div class="title-wrap serif">
        <span class="header-seal">意</span>
        <span>意图与课件</span>
      </div>
    </div>

    <el-skeleton v-if="loadingIntent" animated :rows="4" />
    <template v-else>
      <div v-if="intentSummary" class="intent-card">
        <h4 class="serif">教学意图概览</h4>
        <p class="intent-text">{{ intentSummary }}</p>
        <div class="intent-seal">意</div>
      </div>
      <div v-if="agentStage || nextBestAction || latestToolSummary" class="intent-card agent-tools-panel">
        <h4 class="serif">Agent 状态</h4>
        <p v-if="agentStage" class="intent-text">阶段：{{ agentStage }}</p>
        <p v-if="nextBestAction" class="intent-text">下一步：{{ nextBestAction }}</p>
        <p v-if="latestToolSummary" class="agent-tool-summary">{{ latestToolSummary }}</p>
        <div v-if="latestToolSources.length" class="bubble-tool-tags">
          <span v-for="tool in latestToolSources" :key="tool" class="bubble-tool-tag">{{ toolLabelMap[tool] || tool }}</span>
        </div>
      </div>
      <EmptyStateArt
        v-if="!intentSummary && !agentStage && !nextBestAction && !latestToolSummary"
        class="intent-empty"
        size="md"
        description="完成一轮描述后，系统会自动析取教学意图。"
      />
    </template>

    <div class="ink-divider-side"></div>

    <div class="courseware-actions">
      <h4 class="serif">课件生成</h4>
      <p class="desc">
        对教学设计满意后，可一键生成 PPT、教案和互动小游戏。
      </p>
      <el-button
        type="success"
        :disabled="!currentSessionId"
        @click="$emit('generate')"
      >
        前往生成
      </el-button>
    </div>
  </aside>
</template>

<script setup>
import EmptyStateArt from '../EmptyStateArt.vue'

defineProps({
  intentSummary: { type: String, default: '' },
  agentStage: { type: String, default: '' },
  nextBestAction: { type: String, default: '' },
  latestToolSummary: { type: String, default: '' },
  latestToolSources: { type: Array, default: () => [] },
  loadingIntent: { type: Boolean, default: false },
  currentSessionId: { type: String, default: null },
})

defineEmits(['generate'])

const toolLabelMap = {
  search_uploaded_files: '附件检索',
  web_search: '网页搜索',
  search_pdf_pages: 'PDF检索',
  inspect_pdf_page_image: '页面读图',
}
</script>

<style scoped>
.chat-side {
  height: calc(100vh - 80px);
  display: flex;
  flex-direction: column;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 700;
  font-size: 15px;
  color: var(--ink-black);
  letter-spacing: 1px;
}

.header-seal {
  width: 22px;
  height: 22px;
  border: 1.5px solid var(--cinnabar);
  border-radius: 3px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 11px;
  color: var(--cinnabar);
  transform: rotate(-2deg);
}

.intent-card {
  padding: 12px 0;
  position: relative;
}

.intent-card h4 {
  font-size: 14px;
  margin-bottom: 8px;
  letter-spacing: 1px;
}

.intent-text {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.7;
}

.intent-seal {
  position: absolute;
  top: 8px;
  right: 0;
  width: 28px;
  height: 28px;
  border: 2px solid var(--cinnabar);
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 12px;
  color: var(--cinnabar);
  transform: rotate(-5deg);
  opacity: 0.5;
}

.ink-divider-side {
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--ink-faint), transparent);
  margin: 14px 0;
}

.courseware-actions h4 {
  font-size: 14px;
  margin-bottom: 6px;
  letter-spacing: 1px;
}

.courseware-actions .desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 12px;
  line-height: 1.6;
}

.bubble-tool-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.bubble-tool-tag {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(84, 107, 146, 0.12);
  color: #546b92;
  font-size: 12px;
  font-weight: 600;
}

.agent-tool-summary {
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
}

.agent-tools-panel {
  margin-top: 12px;
}

.intent-empty {
  padding-top: 6px;
}
</style>
