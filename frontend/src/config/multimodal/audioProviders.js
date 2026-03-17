export const audioModelType = {
  id: 'audio',
  name: '音频模型',
  desc: '负责语音合成TTS、语音识别ASR及音效生成。',
}

export const audioPresets = [
  {
    model_type: 'audio',
    provider: 'other',
    name: '自定义 (音频)',
    icon: '…',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '自定义音频模型 API',
  },
]
