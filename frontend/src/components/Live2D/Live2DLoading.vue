<!-- src/components/Live2D/Live2DLoading.vue -->
<template>
  <div class="live2d-loading" :class="`theme-${theme}`">
    <div class="spinner"></div>
    <span>{{ text }}</span>
  </div>
</template>

<script setup lang="ts">
import type { Theme } from './Live2DCharacter.vue'

withDefaults(defineProps<{
  text?: string
  theme?: Theme
}>(), {
  text: '加载数字人中...',
  theme: 'light'
})
</script>

<style scoped>
.live2d-loading {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  background: rgba(255, 255, 255, 0.95);
  padding: 20px 30px;
  border-radius: 40px;
  backdrop-filter: blur(10px);
  z-index: 10;
  font-size: 14px;
  color: #666;
  white-space: nowrap;
}

.live2d-loading.theme-dark {
  background: rgba(45, 45, 45, 0.95);
  color: #ccc;
}

.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid #e0e0e0;
  border-top: 3px solid #ff6b6b;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

.live2d-loading.theme-dark .spinner {
  border-color: #555;
  border-top-color: #ff8a8a;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}
</style>