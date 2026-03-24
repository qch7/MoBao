import { icons } from '../../icons/extracted'

export const visionModelType = {
  id: 'vision',
  name: '图片解析模型',
  desc: '负责识别、理解和描述图片内容，用于上传资料的视觉解析。',
}

export const visionPresets = [
  {
    model_type: 'vision',
    provider: 'openai',
    name: 'OpenAI Vision',
    icon: icons.openai,
    base_url: 'https://api.openai.com/v1',
    models: ['gpt-4o', 'gpt-4o-mini'],
    default_model: 'gpt-4o-mini',
    website: 'https://platform.openai.com/',
    notes: '用于图片理解与视觉解析',
  },
  {
    model_type: 'vision',
    provider: 'qianwen',
    name: '通义千问 Vision',
    icon: icons.qwen,
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['qwen-vl-max', 'qwen-vl-plus'],
    default_model: 'qwen-vl-max',
    website: 'https://bailian.console.aliyun.com/',
    notes: '用于图片理解与OCR提取',
  },
  {
    model_type: 'vision',
    provider: 'zhipu',
    name: '智谱 Vision',
    icon: icons.zhipu,
    base_url: 'https://open.bigmodel.cn/api/paas/v4/',
    models: ['glm-4v-plus', 'glm-4.1v-thinking-flash'],
    default_model: 'glm-4v-plus',
    website: 'https://bigmodel.cn/',
    notes: '用于图像理解和多模态问答',
  },
  {
    model_type: 'vision',
    provider: 'other',
    name: '自定义(图片解析)',
    icon: '•',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '自定义视觉理解模型 API',
  },
]
