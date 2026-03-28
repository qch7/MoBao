<!-- src/components/Live2D/Live2DError.vue -->
<template>
  <div class="live2d-error" :class="`theme-${theme}`">
    <i class="fa fa-exclamation-triangle"></i>
    <span>{{ message }}</span>
    <button @click="$emit('retry')" class="retry-btn">重试</button>
  </div>
</template>

<script setup lang="ts">
import type { Theme } from './Live2DCharacter.vue'

withDefaults(defineProps<{
  message?: string
  theme?: Theme
}>(), {
  message: '加载失败',
  theme: 'light'
})

defineEmits<{
  retry: []
}>()
</script>

<style scoped>
.live2d-error {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
  background: rgba(255, 255, 255, 0.95);
  padding: 20px 30px;
  border-radius: 16px;
  backdrop-filter: blur(10px);
  z-index: 10;
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 14px;
  color: #e74c3c;
  min-width: 200px;
}

.live2d-error.theme-dark {
  background: rgba(45, 45, 45, 0.95);
  color: #ff6b6b;
}

.live2d-error i {
  font-size: 32px;
}

.retry-btn {
  margin-top: 8px;
  padding: 8px 20px;
  background: #e74c3c;
  color: white;
  border: none;
  border-radius: 24px;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s;
}

.retry-btn:hover {
  background: #c0392b;
  transform: scale(1.02);
}
</style>