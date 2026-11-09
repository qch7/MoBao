// src/components/Live2D/useLive2D.ts
import { ref, onMounted, onUnmounted, nextTick, type Ref } from 'vue'
import * as live2d from 'live2d-render'
import { storage, STORAGE_KEYS } from '@/utils/storage'

export interface Live2DConfig {
  modelPath: string
  canvasId?: string
  canvasWidth?: number
  canvasHeight?: number
  canvasElement?: Ref<HTMLCanvasElement | null>
  background?: [number, number, number, number]
  autoStart?: boolean
  enableLipSync?: boolean
  debug?: boolean
  // edge-tts 后端 API 地址，例如 https://your-server.com/tts
  edgeTtsApiUrl?: string
}

export interface SpeakOptions {
  voice?: string          // 可选：语音名称，如 'zh-CN-XiaoxiaoNeural'
  rate?: string           // 可选：语速，如 '+0%' 或 '-10%'
  volume?: number
  onStart?: () => void
  onEnd?: () => void
  onError?: (error: Error) => void
}

export function useLive2D(config: Live2DConfig) {
  const internalCanvasRef = ref<HTMLCanvasElement | null>(null)
  const canvasRef = config.canvasElement || internalCanvasRef

  const isLoading = ref(true)
  const isReady = ref(false)
  const error = ref<string | null>(null)
  let live2DInstance: any = null
  let animationFrameId: number | null = null
  let isCleanedUp = false

  // 语音相关状态
  let audioContext: AudioContext | null = null
  let mediaStream: MediaStream | null = null
  let lipSyncInterval: ReturnType<typeof setInterval> | null = null
  let currentAudio: HTMLAudioElement | null = null
  let isSpeakingRef = ref(false)

  const debug = config.debug ?? import.meta.env.DEV

  const log = (message: string, ...args: any[]) => {
    if (debug) {
      console.log(`[Live2D] ${message}`, ...args)
    }
  }

  const logError = (message: string, error: any) => {
    if (debug) {
      console.error(`[Live2D] ${message}`, error)
    }
  }

  const getCore = () => {
    return (window as any).Live2DCubismCore || (window as any).live2dcubismcore
  }

  const checkCoreStatus = () => {
    const core = getCore()
    const hasCore = typeof core !== 'undefined'
    log(`Core 库状态: ${hasCore ? '✅ 已加载' : '❌ 未加载'}`)
    return hasCore
  }

  const waitForCore = (): Promise<void> => {
    return new Promise((resolve, reject) => {
      if (checkCoreStatus()) {
        resolve()
        return
      }

      let attempts = 0
      const maxAttempts = 50

      const checkCore = () => {
        if (getCore()) {
          log('✅ Live2D Core 库已加载')
          resolve()
        } else if (attempts >= maxAttempts) {
          reject(new Error('Live2D Core 库加载超时'))
        } else {
          attempts++
          setTimeout(checkCore, 100)
        }
      }
      checkCore()
    })
  }

  const ensureCanvas = async (): Promise<HTMLCanvasElement> => {
    return new Promise((resolve, reject) => {
      let attempts = 0
      const maxAttempts = 50

      const checkCanvas = () => {
        const canvas = canvasRef.value
        log(`检查 Canvas (尝试 ${attempts + 1}/${maxAttempts}):`, canvas)

        if (canvas) {
          log('✅ Canvas 元素已找到')
          resolve(canvas)
        } else if (attempts >= maxAttempts) {
          console.error('Canvas 查找失败，可能的原因：')
          console.error('1. canvasRef 是否正确传递到 useLive2D')
          console.error('2. 模板中是否有 <canvas ref="canvasElement">')
          console.error('3. 组件是否已挂载完成')
          console.error('当前 canvasRef.value:', canvasRef.value)
          console.error('DOM 中的 canvas 元素:', document.querySelector('canvas'))
          reject(new Error('Canvas 元素未找到，请确保 canvas 元素已正确挂载'))
        } else {
          attempts++
          setTimeout(checkCanvas, 100)
        }
      }
      checkCanvas()
    })
  }

  const initLive2D = async (): Promise<boolean> => {
    try {
      isCleanedUp = false
      isLoading.value = true
      error.value = null

      log('开始初始化 Live2D...')
      log('模型路径:', config.modelPath)
      log('canvasRef 是否传入:', !!config.canvasElement)

      await waitForCore()
      const canvas = await ensureCanvas()
      log('Canvas 已就绪:', canvas)

      if (!canvas.id) {
        canvas.id = config.canvasId || `live2d-canvas-${Date.now()}`
      }

      canvas.width = config.canvasWidth || 400
      canvas.height = config.canvasHeight || 500
      canvas.style.width = `${config.canvasWidth || 400}px`
      canvas.style.height = `${config.canvasHeight || 500}px`

      log('Canvas ID:', canvas.id)
      log('Canvas 尺寸:', canvas.width, 'x', canvas.height)

      if (!live2d || typeof live2d.initializeLive2D !== 'function') {
        throw new Error('live2d-render 库未正确加载')
      }
      log('✅ live2d-render 库已加载')

      log('开始初始化渲染器...')
      live2DInstance = await live2d.initializeLive2D({
        CanvasId: canvas.id,
        BackgroundRGBA: config.background || [0.0, 0.0, 0.0, 0.0],
        ResourcesPath: config.modelPath,
        CanvasSize: {
          height: config.canvasHeight || 500,
          width: config.canvasWidth || 400
        },
        ShowToolBox: config.debug || false,
        LoadFromCache: true,
        AutoUpdate: true,
        IsDebug: config.debug || false
      })

      log('✅ Live2D 初始化成功')
      isReady.value = true
      isLoading.value = false

      startAnimationLoop()
      return true
    } catch (err: any) {
      logError('Live2D 初始化失败', err)
      error.value = err.message || 'Live2D 初始化失败'
      isLoading.value = false
      return false
    }
  }

  const startAnimationLoop = () => {
    const update = () => {
      if (isCleanedUp) return
      if (live2DInstance && isReady.value) {
        try {
          live2DInstance.update()
        } catch (err) {
          // 静默处理
        }
      }
      animationFrameId = requestAnimationFrame(update)
    }
    update()
    log('动画循环已启动')
  }

  const setParameter = (paramId: string, value: number): void => {
    if (live2DInstance && isReady.value) {
      try {
        live2DInstance.setParameterValueById(paramId, value)
      } catch (err) {
        // 静默处理
      }
    }
  }

  const playMotion = (motionGroup: string, motionIndex: number = 0): void => {
    if (live2DInstance && isReady.value) {
      try {
        live2DInstance.startMotion(motionGroup, motionIndex)
      } catch (err) {
        // 静默处理
      }
    }
  }

  const playAudio = async (audioUrl: string): Promise<void> => {
    if (!live2DInstance) return
    try {
      const audio = new Audio(audioUrl)
      await audio.play()
    } catch (err) {
      logError('播放音频失败', err)
    }
  }

  /**
   * 播放音频文件并同步唇形
   */
  const playAudioFile = async (audioUrl: string, options?: SpeakOptions): Promise<void> => {
    return new Promise((resolve, reject) => {
      const audio = new Audio(audioUrl)
      currentAudio = audio

      if (options?.volume !== undefined) {
        audio.volume = Math.min(1, Math.max(0, options.volume))
      }

      audio.onplay = () => {
        log('开始播放音频，唇形同步已启动')
        isSpeakingRef.value = true
        options?.onStart?.()

        if (config.enableLipSync) {
          startLipSyncWithAudio(audio)
        }
      }

      audio.onended = () => {
        log('音频播放结束')
        isSpeakingRef.value = false
        options?.onEnd?.()
        stopLipSync()
        resetMouthShape()
        resolve()
        currentAudio = null
      }

      audio.onerror = (err) => {
        logError('音频播放失败', err)
        isSpeakingRef.value = false
        stopLipSync()
        reject(err)
        currentAudio = null
      }

      audio.play().catch(reject)
    })
  }

  /**
   * 调用 edge-tts 后端服务生成并播放语音
   */
const fetchEdgeTtsAudio = async (text: string, options?: SpeakOptions): Promise<void> => {
  if (!config.edgeTtsApiUrl) {
    throw new Error('edgeTtsApiUrl 未配置，无法使用 edge-tts 语音合成')
  }

  const requestBody = {
    text: text,
    voice: options?.voice || 'zh-CN-YunxiaNeural',
    rate: options?.rate || '+0%'
  }

  log('请求 edge-tts (POST):', config.edgeTtsApiUrl, requestBody)

  // 后端 TTS 接口需要登录
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = storage.get(STORAGE_KEYS.TOKEN)
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(config.edgeTtsApiUrl, {
    method: 'POST',
    headers,
    body: JSON.stringify(requestBody),
  })

  if (!response.ok) {
    throw new Error(`edge-tts 请求失败: ${response.status} ${response.statusText}`)
  }

  const blob = await response.blob()
  const audioUrl = URL.createObjectURL(blob)

  try {
    await playAudioFile(audioUrl, {
      ...options,
      onEnd: () => {
        URL.revokeObjectURL(audioUrl)
        options?.onEnd?.()
      }
    })
  } catch (err) {
    URL.revokeObjectURL(audioUrl)
    throw err
  }
}

  /**
   * 说话方法 - 仅支持 edge-tts（文本转语音）
   */
  const speak = async (textOrUrl: string, options?: SpeakOptions): Promise<void> => {
    if (!isReady.value) {
      log('Live2D 未就绪，无法播放语音')
      options?.onError?.(new Error('Live2D 未就绪'))
      return
    }

    // 停止当前正在播放的语音
    await stopSpeaking()

    // 判断是 URL 还是文本
    const isUrl = textOrUrl.startsWith('http') ||
                  textOrUrl.startsWith('/') ||
                  textOrUrl.includes('.mp3') ||
                  textOrUrl.includes('.wav') ||
                  textOrUrl.includes('.ogg')

    // 播放说话动作
    try {
      playMotion('talk', 0)
    } catch (err) {
      try { playMotion('idle', 0) } catch (e) {}
    }

    try {
      if (isUrl) {
        await playAudioFile(textOrUrl, options)
      } else {
        // 使用 edge-tts
        await fetchEdgeTtsAudio(textOrUrl, options)
      }
    } catch (err) {
      logError('说话失败', err)
      options?.onError?.(err as Error)
    } finally {
      // 恢复待机动作
      setTimeout(() => {
        if (isReady.value) {
          try { playMotion('idle', 0) } catch (err) {}
        }
      }, 500)
    }
  }

  // ========== 唇形同步相关 ==========

  const startLipSyncWithAudio = (audio: HTMLAudioElement): void => {
    if (!config.enableLipSync) return

    try {
      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext
      if (AudioContextClass) {
        audioContext = new AudioContextClass()
        const source = audioContext.createMediaElementSource(audio)
        const analyser = audioContext.createAnalyser()
        analyser.fftSize = 256

        source.connect(analyser)
        analyser.connect(audioContext.destination)

        const dataArray = new Uint8Array(analyser.frequencyBinCount)

        const updateLipSync = () => {
          if (!isSpeakingRef.value || !live2DInstance || !isReady.value) return

          analyser.getByteFrequencyData(dataArray)
          let average = 0
          for (let i = 0; i < dataArray.length; i++) {
            average += dataArray[i]
          }
          average /= dataArray.length

          const volume = Math.min(1, average / 128)
          const mouthOpenValue = volume * 0.8 + 0.1
          setParameter('ParamMouthOpenY', mouthOpenValue)
          setParameter('ParamMouthForm', volume * 0.7)

          requestAnimationFrame(updateLipSync)
        }

        updateLipSync()
      } else {
        startSimulatedLipSync()
      }
    } catch (err) {
      logError('音频分析失败，使用模拟唇形同步', err)
      startSimulatedLipSync()
    }
  }

  const startSimulatedLipSync = (): void => {
    if (lipSyncInterval) clearInterval(lipSyncInterval)

    let time = 0
    lipSyncInterval = setInterval(() => {
      if (!isSpeakingRef.value || !live2DInstance || !isReady.value) return

      time += 0.2
      const simulatedVolume = 0.3 + Math.sin(time) * 0.3 + Math.random() * 0.2
      const volume = Math.min(0.9, Math.max(0.2, simulatedVolume))
      const mouthOpenValue = volume
      setParameter('ParamMouthOpenY', mouthOpenValue)
      setParameter('ParamMouthForm', mouthOpenValue * 0.8)
    }, 80)
  }

  const startMicrophoneLipSync = async (): Promise<void> => {
    if (!config.enableLipSync) return

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      mediaStream = stream

      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext
      audioContext = new AudioContextClass()
      const source = audioContext.createMediaStreamSource(stream)
      const analyser = audioContext.createAnalyser()
      analyser.fftSize = 256

      source.connect(analyser)
      const dataArray = new Uint8Array(analyser.frequencyBinCount)

      const updateLipSync = () => {
        if (!live2DInstance || !isReady.value) return

        analyser.getByteFrequencyData(dataArray)
        let average = 0
        for (let i = 0; i < dataArray.length; i++) {
          average += dataArray[i]
        }
        average /= dataArray.length

        const volume = Math.min(1, average / 128)
        const mouthOpenValue = volume * 0.8 + 0.1
        setParameter('ParamMouthOpenY', mouthOpenValue)
        setParameter('ParamMouthForm', volume * 0.7)

        requestAnimationFrame(updateLipSync)
      }

      updateLipSync()
      log('麦克风唇形同步已启动')
    } catch (err) {
      logError('无法访问麦克风', err)
    }
  }

  const stopMicrophoneLipSync = (): void => {
    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop())
      mediaStream = null
    }
    if (audioContext) {
      audioContext.close()
      audioContext = null
    }
    resetMouthShape()
  }

  const stopLipSync = (): void => {
    if (lipSyncInterval) {
      clearInterval(lipSyncInterval)
      lipSyncInterval = null
    }
    resetMouthShape()
  }

  const resetMouthShape = (): void => {
    if (live2DInstance && isReady.value) {
      setParameter('ParamMouthOpenY', 0)
      setParameter('ParamMouthForm', 0)
    }
  }

  const stopSpeaking = async (): Promise<void> => {
    if (currentAudio) {
      currentAudio.pause()
      currentAudio.currentTime = 0
      currentAudio = null
    }

    isSpeakingRef.value = false
    stopLipSync()
    resetMouthShape()
  }

  // ========== 眨眼 ==========

  let blinkInterval: ReturnType<typeof setInterval> | null = null
  const startAutoBlink = (intervalMs: number = 3000): void => {
    if (blinkInterval) clearInterval(blinkInterval)

    blinkInterval = setInterval(() => {
      if (live2DInstance && isReady.value && !isSpeakingRef.value) {
        setParameter('ParamEyeLOpen', 0)
        setParameter('ParamEyeROpen', 0)
        setTimeout(() => {
          if (live2DInstance && isReady.value) {
            setParameter('ParamEyeLOpen', 1)
            setParameter('ParamEyeROpen', 1)
          }
        }, 150)
      }
    }, intervalMs)
  }

  const stopAutoBlink = (): void => {
    if (blinkInterval) {
      clearInterval(blinkInterval)
      blinkInterval = null
    }
  }

  // ========== 清理资源 ==========

  const cleanup = (): void => {
    log('开始清理 Live2D 资源')
    isCleanedUp = true

    if (animationFrameId) {
      cancelAnimationFrame(animationFrameId)
      animationFrameId = null
    }

    if (blinkInterval) {
      clearInterval(blinkInterval)
      blinkInterval = null
    }

    stopSpeaking()
    stopMicrophoneLipSync()
    stopLipSync()

    if (live2DInstance) {
      if (typeof live2DInstance.destroy === 'function') {
        live2DInstance.destroy()
      } else if (typeof live2DInstance.dispose === 'function') {
        live2DInstance.dispose()
      } else if (typeof live2DInstance.release === 'function') {
        live2DInstance.release()
      }
      live2DInstance = null
    }

    const canvas = canvasRef.value
    if (canvas) {
      const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl')
      if (gl) {
        const loseContext = gl.getExtension('WEBGL_lose_context')
        if (loseContext) {
          loseContext.loseContext()
          log('WebGL 上下文已释放')
        }
      }
    }

    isReady.value = false
    log('Live2D 资源清理完成')
  }

  onMounted(() => {
    log('useLive2D onMounted')
    nextTick(() => {
      log('useLive2D nextTick - 开始初始化')
      initLive2D()
    })
  })

  onUnmounted(() => {
    cleanup()
  })

  return {
    canvasRef,
    isLoading,
    isReady,
    error,
    isSpeaking: isSpeakingRef,
    setParameter,
    playMotion,
    playAudio,
    startAutoBlink,
    stopAutoBlink,
    speak,
    stopSpeaking,
    startMicrophoneLipSync,
    stopMicrophoneLipSync,
    initLive2D,
    cleanup
  }
}