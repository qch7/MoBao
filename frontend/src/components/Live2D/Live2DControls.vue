<!-- src/components/Live2D/Live2DControls.vue -->
<template>
  <div 
    class="live2d-controls" 
    :class="[`theme-${theme}`, { disabled: disabled }]"
    @click.stop
  >
    <button
      v-if="enableLipSync"
      @click.stop="handleClick('toggle-mic')"
      :class="{ active: micEnabled }"
      :title="micEnabled ? '关闭麦克风' : '开启麦克风'"
      :disabled="disabled"
    >
      {{ micEnabled ? '🎤' : '🎙️' }}
    </button>
    
    <button 
      @click.stop="handleClick('wave')" 
      title="打招呼"
      :disabled="disabled"
    >
      👋
    </button>
    
    <button 
      @click.stop="handleClick('blink')" 
      title="眨眼"
      :disabled="disabled"
    >
      😉
    </button>
    
    <button 
      @click.stop="handleClick('random-motion')" 
      title="随机动作"
      :disabled="disabled"
    >
      🎭
    </button>
    
    <button 
      @click.stop="handleClick('fullscreen')" 
      title="全屏"
      :disabled="disabled"
    >
      ⛶
    </button>
  </div>
</template>

<script setup lang="ts">
import type { Theme } from './Live2DCharacter.vue'

const props = withDefaults(defineProps<{
  theme?: Theme
  enableLipSync?: boolean
  micEnabled?: boolean
  disabled?: boolean
}>(), {
  theme: 'light',
  enableLipSync: false,
  micEnabled: false,
  disabled: false
})

const emit = defineEmits<{
  'toggle-mic': []
  wave: []
  blink: []
  'random-motion': []
  fullscreen: []
}>()

const handleClick = (event: string) => {
  if (props.disabled) return
  emit(event as any)
}
</script>

<style scoped>
.live2d-controls {
  display: flex;
  gap: 8px;
  background: rgba(255, 255, 255, 0.95);
  padding: 8px 12px;
  border-radius: 40px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  backdrop-filter: blur(8px);
  font-size: 18px;
  transition: all 0.2s ease;
}

.live2d-controls.theme-dark {
  background: rgba(45, 45, 45, 0.95);
}

.live2d-controls.disabled {
  opacity: 0.6;
  pointer-events: none;
}

.live2d-controls button {
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #666;
}

.live2d-controls.theme-dark button {
  color: #ccc;
}

.live2d-controls button:hover:not(:disabled) {
  background: rgba(0, 0, 0, 0.1);
  transform: scale(1.05);
  color: #ff6b6b;
}

.live2d-controls.theme-dark button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.2);
  color: #ff8a8a;
}

.live2d-controls button.active {
  background: #ff6b6b;
  color: white;
  transform: scale(1.05);
}

.live2d-controls button.active:hover:not(:disabled) {
  background: #ff5252;
  color: white;
}

.live2d-controls button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
</style>