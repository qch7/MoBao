import { icons } from '../../icons/extracted'

export const imageModelType = {
  id: 'image',
  name: '图片模型',
  desc: '负责生成教学配套插图、封面、视觉素材等图像内容。',
}

export const imagePresets = [
  {
    model_type: 'image',
    provider: 'qianwen',
    name: '通义千问 (万相)',
    icon: icons.qwen,
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['wanx-v1'],
    default_model: 'wanx-v1',
    website: 'https://bailian.console.aliyun.com/',
    notes: '用于生图',
  },
  {
    model_type: 'image',
    provider: 'other',
    name: '自定义 (图片)',
    icon: '…',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '自定义图片模型 API',
  },
]
