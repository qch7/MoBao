
declare module 'live2d-render' {
  export interface Live2dRenderConfig {
    /** Canvas 元素的 ID */
    CanvasId?: string
    /** Canvas 元素（与 CanvasId 二选一） */
    Canvas?: HTMLCanvasElement
    /** 背景色 RGBA，默认 [0,0,0,0] 透明 */
    BackgroundRGBA?: [number, number, number, number]
    /** 模型配置文件路径（.model3.json） */
    ResourcesPath: string
    /** 画布尺寸 */
    CanvasSize?: {
      width: number
      height: number
    }
    /** 是否显示工具栏，默认 false */
    ShowToolBox?: boolean
    /** 是否从缓存加载，默认 true */
    LoadFromCache?: boolean
    /** 是否自动更新动画，默认 true */
    AutoUpdate?: boolean
    /** 是否开启调试模式，默认 false */
    IsDebug?: boolean
  }

  export interface Live2DInstance {
    /** 更新动画（每帧调用） */
    update(): void
    /** 释放资源 */
    release(): void
    /** 设置参数值 */
    setParameterValueById(paramId: string, value: number): void
    /** 播放动作 */
    startMotion(motionGroup: string, motionIndex: number, priority?: number): void
    /** 获取参数值 */
    getParameterValueById(paramId: string): number
    /** 设置表情 */
    setExpression(expressionId: string): void
  }

  /** 初始化 Live2D */
  export function initializeLive2D(config: Live2dRenderConfig): Promise<Live2DInstance>
  
  /** 释放所有 Live2D 资源 */
  export function releaseLive2D(): void
}