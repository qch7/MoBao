<!-- src/components/Live2D/Live2DCharacter.vue -->
<template>
  <div 
    class="live2d-character" 
    :class="[`position-${position}`, `theme-${theme}`]"
    :style="containerStyle"
    @click="handleClick"
  >
    <div class="canvas-wrapper">
      <canvas 
        ref="canvasElement" 
        class="live2d-canvas"
        :width="width"
        :height="height"
        :style="canvasStyle"
      ></canvas>
    </div>
    
    <div class="controls-wrapper" :class="`controls-position-${controlsPosition}`" @click.stop>
      <Live2DControls
        v-if="showControls"
        :theme="theme"
        :enable-lip-sync="enableLipSync"
        :mic-enabled="micEnabled"
        :disabled="!isReady"
        @toggle-mic="toggleMicrophone"
        @wave="wave"
        @blink="blink"
        @random-motion="randomMotion"
        @fullscreen="toggleFullscreen"
      />
    </div>
    
    <Live2DLoading v-if="isLoading" :theme="theme" :text="loadingText" />
    
    <Live2DError 
      v-if="error" 
      :message="error" 
      :theme="theme" 
      @retry="reloadModel" 
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, onActivated, onDeactivated, watch, nextTick } from 'vue'
import { useLive2D } from './useLive2D'
import Live2DLoading from './Live2DLoading.vue'
import Live2DError from './Live2DError.vue'
import Live2DControls from './Live2DControls.vue'

export type Theme = 'light' | 'dark'
export type Position = 'bottom-right' | 'bottom-left' | 'top-right' | 'top-left'
export type ControlsPosition = 'bottom-right' | 'bottom-left' | 'top-right' | 'top-left'

const props = withDefaults(defineProps<{
  modelPath: string
  width?: number
  height?: number
  position?: Position
  bottom?: number
  right?: number
  top?: number
  left?: number
  showControls?: boolean
  autoBlink?: boolean
  enableLipSync?: boolean
  theme?: Theme
  greeting?: string
  loadingText?: string
  controlsPosition?: ControlsPosition
  // edge-tts 配置
  ttsApiUrl?: string          // edge-tts 后端地址
  ttsVoice?: string           // 默认语音名称
  ttsRate?: string            // 默认语速
}>(), {
  width: 400,
  height: 500,
  position: 'bottom-right',
  showControls: true,
  autoBlink: true,
  enableLipSync: false,
  theme: 'light',
  loadingText: '加载数字人中...',
  controlsPosition: 'bottom-right',
  ttsVoice: 'zh-CN-XiaoxiaoNeural',
  ttsRate: '+0%'
})

const emit = defineEmits<{
  ready: []
  error: [message: string]
  speak: [text: string]
  click: []
}>()

const canvasElement = ref<HTMLCanvasElement | null>(null)
const micEnabled = ref(false)

const {
  isLoading,
  isReady,
  error,
  isSpeaking,
  setParameter,
  playMotion,
  startAutoBlink,
  stopAutoBlink,
  speak: speakMethod,
  stopSpeaking,
  startMicrophoneLipSync,
  stopMicrophoneLipSync,
  initLive2D,
  cleanup
} = useLive2D({
  modelPath: props.modelPath,
  canvasWidth: props.width,
  canvasHeight: props.height,
  canvasElement: canvasElement,
  debug: true,
  enableLipSync: props.enableLipSync,
  edgeTtsApiUrl: props.ttsApiUrl   // 传递给 useLive2D
})

let isDeactivated = false

onMounted(() => {
  nextTick(() => {
    console.log('[Live2DCharacter] onMounted - canvasElement:', canvasElement.value)
  })
})

onUnmounted(() => {
  console.log('[Live2DCharacter] onUnmounted - 清理所有资源')
  if (props.autoBlink) stopAutoBlink()
  if (micEnabled.value) stopMicrophoneLipSync()
  cleanup()
})

onDeactivated(() => {
  console.log('[Live2DCharacter] onDeactivated - 组件被缓存，暂停资源')
  isDeactivated = true
  if (props.autoBlink) stopAutoBlink()
  if (micEnabled.value) stopMicrophoneLipSync()
  cleanup()
})

onActivated(async () => {
  if (!isDeactivated) return
  console.log('[Live2DCharacter] onActivated - 重新加载模型')
  isDeactivated = false
  await initLive2D()
  if (props.autoBlink) startAutoBlink(3000)
})

const containerStyle = computed(() => {
  const style: Record<string, string> = {}
  if (props.position === 'bottom-left') {
    style.left = `${props.left ?? 20}px`
    style.bottom = `${props.bottom ?? 20}px`
    style.right = 'auto'
    style.top = 'auto'
  } else if (props.position === 'bottom-right') {
    style.right = `${props.right ?? 20}px`
    style.bottom = `${props.bottom ?? 20}px`
    style.left = 'auto'
    style.top = 'auto'
  } else if (props.position === 'top-left') {
    style.left = `${props.left ?? 20}px`
    style.top = `${props.top ?? 20}px`
    style.right = 'auto'
    style.bottom = 'auto'
  } else {
    style.right = `${props.right ?? 20}px`
    style.top = `${props.top ?? 20}px`
    style.left = 'auto'
    style.bottom = 'auto'
  }
  return style
})

const canvasStyle = computed(() => ({
  width: `${props.width}px`,
  height: `${props.height}px`
}))

const reloadModel = async () => {
  console.log('[Live2DCharacter] 重新加载模型')
  if (props.autoBlink) stopAutoBlink()
  if (micEnabled.value) stopMicrophoneLipSync()
  cleanup()
  await nextTick()
  await initLive2D()
  if (props.autoBlink) startAutoBlink(3000)
}

const speak = async (text: string, options?: {
  voice?: string
  rate?: string
  volume?: number
}): Promise<void> => {
  if (!isReady.value) {
    console.warn('Live2D 未就绪')
    return
  }
  emit('speak', text)
  try {
    playMotion('talk', 0)
  } catch (err) {}
  await speakMethod(text, {
    voice: options?.voice ?? props.ttsVoice,
    rate: options?.rate ?? props.ttsRate,
    volume: options?.volume,
    onStart: () => console.log('开始说话:', text),
    onEnd: () => console.log('说话结束'),
    onError: (err) => console.error('说话失败:', err)
  })
}

const wave = () => {
  try {
    playMotion('wave', 0)
  } catch (err) {
    console.warn('挥手动作不存在')
  }
}

const blink = () => {
  if (isReady.value) {
    setParameter('ParamEyeLOpen', 0)
    setParameter('ParamEyeROpen', 0)
    setTimeout(() => {
      if (isReady.value) {
        setParameter('ParamEyeLOpen', 1)
        setParameter('ParamEyeROpen', 1)
      }
    }, 150)
  }
}

const randomMotion = () => {
  const motions = ['idle', 'talk', 'wave', 'happy', 'sad']
  const randomIndex = Math.floor(Math.random() * motions.length)
  try {
    playMotion(motions[randomIndex], 0)
  } catch (err) {
    console.warn('随机动作失败')
  }
}

const toggleFullscreen = () => {
  const container = document.querySelector('.live2d-character')
  if (!container) return
  if (!document.fullscreenElement) {
    container.requestFullscreen()
  } else {
    document.exitFullscreen()
  }
}

const toggleMicrophone = async () => {
  if (micEnabled.value) {
    stopMicrophoneLipSync()
    micEnabled.value = false
  } else {
    await startMicrophoneLipSync()
    micEnabled.value = true
  }
}

const handleClick = (event: MouseEvent) => {
  const target = event.target as HTMLElement
  if (target.closest('.controls-wrapper') || target.closest('.live2d-controls')) {
    return
  }
  emit('click')
  if (props.greeting) {
    speak(props.greeting)
  }
}

watch(isReady, (ready) => {
  if (ready) {
    emit('ready')
    if (props.autoBlink) {
      startAutoBlink(3000)
    }
  }
})

watch(error, (err) => {
  if (err) {
    emit('error', err)
  }
})

defineExpose({
  speak,
  stopSpeaking,
  wave,
  blink,
  randomMotion,
  setParameter,
  playMotion,
  isReady,
  isSpeaking,
  startMicrophoneLipSync,
  stopMicrophoneLipSync,
  reloadModel
})
</script>

<style scoped>
.live2d-character {
  position: fixed;
  z-index: 1000;
  cursor: pointer;
  isolation: isolate;
}

.canvas-wrapper {
  position: relative;
  width: v-bind(width + 'px');
  height: v-bind(height + 'px');
  z-index: 1;
}

.live2d-canvas {
  display: block;
  border-radius: 12px;
  background: transparent;
  cursor: pointer;
  width: 100%;
  height: 100%;
}

.controls-wrapper {
  position: absolute;
  z-index: 9999;
  pointer-events: auto;
}

.controls-position-bottom-right {
  bottom: 16px;
  right: 16px;
  top: auto;
  left: auto;
}

.controls-position-bottom-left {
  bottom: 16px;
  left: 16px;
  top: auto;
  right: auto;
}

.controls-position-top-right {
  top: 16px;
  right: 16px;
  bottom: auto;
  left: auto;
}

.controls-position-top-left {
  top: 16px;
  left: 16px;
  bottom: auto;
  right: auto;
}

.live2d-character :deep(.live2d-loading),
.live2d-character :deep(.live2d-error) {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 100;
  pointer-events: auto;
}

.live2d-character.position-bottom-right {
  bottom: 20px;
  right: 20px;
  left: auto;
  top: auto;
}

.live2d-character.position-bottom-left {
  bottom: 20px;
  left: 20px;
  right: auto;
  top: auto;
}

.live2d-character.position-top-right {
  top: 20px;
  right: 20px;
  left: auto;
  bottom: auto;
}

.live2d-character.position-top-left {
  top: 20px;
  left: 20px;
  right: auto;
  bottom: auto;
}
</style>