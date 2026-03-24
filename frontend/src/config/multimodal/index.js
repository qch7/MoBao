import { imageModelType, imagePresets } from './imageProviders'
import { visionModelType, visionPresets } from './visionProviders'
import { videoModelType, videoPresets } from './videoProviders'
import { audioModelType, audioPresets } from './audioProviders'
import { embeddingModelType, embeddingPresets } from './embeddingProviders'

export const multimodalModelTypes = [
  imageModelType,
  visionModelType,
  videoModelType,
  audioModelType,
  embeddingModelType,
]

export const multimodalPresets = [
  ...imagePresets,
  ...visionPresets,
  ...videoPresets,
  ...audioPresets,
  ...embeddingPresets,
]

// 同时导出各子模块，方便按需引入
export { imageModelType, imagePresets } from './imageProviders'
export { visionModelType, visionPresets } from './visionProviders'
export { videoModelType, videoPresets } from './videoProviders'
export { audioModelType, audioPresets } from './audioProviders'
export { embeddingModelType, embeddingPresets } from './embeddingProviders'
