<template>
  <div class="version-tree" :class="{ compact }">
    <div v-if="!nodes.length" class="tree-empty">暂无版本记录</div>
    <div v-else class="tree-track">
      <div
        v-for="node in nodes"
        :key="node.id"
        class="tree-node"
        :class="{
          active: node.id === currentFileId,
          root: !node.parent_file_id,
          branched: node.depth > 0,
        }"
        :style="{ marginLeft: node.depth * 18 + 'px' }"
        @click="$emit('select', node.id)"
      >
        <span class="node-dot" />
        <span class="node-label">v{{ node.seq }}</span>
        <span
          v-if="node.asset_count > 0"
          class="node-badge"
          :title="`${node.asset_count} 个副产物`"
        >{{ node.asset_count }}</span>
        <el-tooltip
          v-if="node.user_prompt"
          :content="node.user_prompt"
          placement="top"
          :show-after="300"
        >
          <span class="node-prompt">{{ truncate(node.user_prompt, 16) }}</span>
        </el-tooltip>
        <button
          v-if="node.id === currentFileId"
          class="branch-btn"
          title="基于此版本编辑"
          @click.stop="$emit('branch', node.id)"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M6 1v4M6 5L3 8M6 5l3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  nodes: { type: Array, default: () => [] },
  currentFileId: { type: String, default: '' },
  compact: { type: Boolean, default: false },
})

defineEmits(['select', 'branch'])

const truncate = (str, max) => {
  if (!str) return ''
  return str.length > max ? str.slice(0, max) + '...' : str
}
</script>

<style scoped>
.version-tree {
  padding: 8px 0;
}

.tree-empty {
  color: var(--text-muted, #9C9488);
  font-size: 12px;
  padding: 8px 12px;
}

.tree-track {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: var(--radius-sm, 6px);
  cursor: pointer;
  transition: background 0.2s ease, box-shadow 0.2s ease;
  font-size: 13px;
  color: var(--text-secondary, #6B6358);
  position: relative;
}

.tree-node:hover {
  background: rgba(201, 169, 110, 0.08);
}

.tree-node.active {
  background: rgba(197, 61, 67, 0.06);
  box-shadow: inset 2px 0 0 var(--cinnabar, #C53D43);
}

.tree-node.active .node-label {
  color: var(--cinnabar, #C53D43);
  font-weight: 700;
}

.node-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--border-color, rgba(44,44,44,0.15));
  flex-shrink: 0;
  transition: background 0.2s;
}

.tree-node.active .node-dot {
  background: var(--cinnabar, #C53D43);
  box-shadow: 0 0 0 3px rgba(197, 61, 67, 0.15);
}

.tree-node.root .node-dot {
  background: var(--amber, #C9A96E);
}

.node-label {
  font-weight: 600;
  font-size: 12px;
  min-width: 24px;
  color: var(--ink-black, #2C2C2C);
}

.node-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  background: var(--amber, #C9A96E);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  flex-shrink: 0;
}

.node-prompt {
  color: var(--text-muted, #9C9488);
  font-size: 12px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 120px;
}

.branch-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: 1px solid var(--border-color, rgba(44,44,44,0.12));
  border-radius: 4px;
  background: rgba(255,255,255,0.9);
  color: var(--text-secondary, #6B6358);
  cursor: pointer;
  margin-left: auto;
  flex-shrink: 0;
  transition: all 0.2s;
}

.branch-btn:hover {
  border-color: var(--cinnabar, #C53D43);
  color: var(--cinnabar, #C53D43);
  background: rgba(197, 61, 67, 0.04);
}

/* Compact mode for GeneratePreview inline usage */
.compact .tree-track {
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
}

.compact .tree-node {
  padding: 4px 10px;
  gap: 6px;
  margin-left: 0 !important;
}

.compact .node-prompt {
  display: none;
}

.compact .branch-btn {
  display: none;
}
</style>
