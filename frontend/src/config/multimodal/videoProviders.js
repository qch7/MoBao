export const videoModelType = {
  id: 'video',
  name: '视频模型',
  desc: '负责生成动态教学短片、动画演示等视频内容。',
}

export const videoPresets = [
  {
    model_type: 'video',
    provider: 'other',
    name: '自定义 (视频)',
    icon: '…',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '自定义视频模型 API',
  },
]
