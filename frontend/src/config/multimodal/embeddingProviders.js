export const embeddingModelType = {
  id: 'embedding',
  name: 'Embedding模型',
  desc: '负责知识库文本切片的向量化处理。',
}

export const embeddingPresets = [
  {
    model_type: 'embedding',
    provider: 'other',
    name: '自定义 (Embedding)',
    icon: '…',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '自定义向量化模型 API',
  },
]
