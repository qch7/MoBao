<template>
  <div class="asset-panel" v-if="assets.length > 0">
    <div class="asset-header">
      <span class="asset-title">副产物</span>
      <span class="asset-count">{{ assets.length }}</span>
    </div>
    <div class="asset-list">
      <div v-for="asset in assets" :key="asset.id" class="asset-item">
        <span class="asset-icon">{{ kindIcon(asset.kind) }}</span>
        <div class="asset-info">
          <span class="asset-name" :title="asset.filename">{{ asset.filename }}</span>
          <span class="asset-meta">{{ asset.kind }} &middot; {{ formatSize(asset.file_size) }}</span>
        </div>
        <button class="asset-dl-btn" title="下载" @click="$emit('download', asset.id, asset.filename)">
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
            <path d="M7 2v7M4 6l3 3 3-3M3 11h8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  assets: { type: Array, default: () => [] },
})

defineEmits(['download'])

const kindIcon = (kind) => {
  const map = { script: 'JS', image: 'IMG', text: 'TXT' }
  return map[kind] || kind.toUpperCase().slice(0, 3)
}

const formatSize = (bytes) => {
  if (!bytes || bytes === 0) return '—'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / 1048576).toFixed(1) + ' MB'
}
</script>

<style scoped>
.asset-panel {
  border: 1px solid var(--border-color, rgba(44,44,44,0.08));
  border-radius: var(--radius-md, 10px);
  background: rgba(255, 252, 245, 0.7);
  overflow: hidden;
}

.asset-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-color, rgba(44,44,44,0.06));
  background: rgba(201, 169, 110, 0.04);
}

.asset-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary, #6B6358);
  letter-spacing: 0.5px;
}

.asset-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: var(--amber, #C9A96E);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
}

.asset-list {
  display: flex;
  flex-direction: column;
}

.asset-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  transition: background 0.15s;
}

.asset-item:hover {
  background: rgba(201, 169, 110, 0.06);
}

.asset-item + .asset-item {
  border-top: 1px solid var(--border-color, rgba(44,44,44,0.04));
}

.asset-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: rgba(44, 44, 44, 0.06);
  color: var(--text-secondary, #6B6358);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.5px;
  flex-shrink: 0;
}

.asset-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.asset-name {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-black, #2C2C2C);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.asset-meta {
  font-size: 11px;
  color: var(--text-muted, #9C9488);
}

.asset-dl-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: 1px solid var(--border-color, rgba(44,44,44,0.1));
  border-radius: 6px;
  background: rgba(255,255,255,0.8);
  color: var(--text-secondary, #6B6358);
  cursor: pointer;
  flex-shrink: 0;
  transition: all 0.2s;
}

.asset-dl-btn:hover {
  border-color: var(--cinnabar, #C53D43);
  color: var(--cinnabar, #C53D43);
  background: rgba(197, 61, 67, 0.04);
}
</style>
