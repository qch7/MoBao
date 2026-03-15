import { icons } from '../icons/extracted'

export const llmConfigTypes = [
  { id: 'default', name: '默认配置', desc: '全局默认文本模型。别的板块没有配置时激活。' },
  { id: 'interviewer', name: '访谈 Agent', desc: '负责澄清教学意图、需求收集对话。' },
  { id: 'supervisor', name: '主管 Agent', desc: '负责流程决策、处理流转与路由分发。' },
  { id: 'architect', name: '架构师 Agent', desc: '负责结构化大纲生成与整体内容规划。' },
]

export const llmProviderPresets = [
  {
    provider: 'qianwen',
    name: '通义千问',
    icon: icons.qwen,
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['qwen-plus', 'qwen-turbo', 'qwen-max'],
    default_model: 'qwen-plus',
    website: 'https://bailian.console.aliyun.com/',
    notes: '例如: 公司专用账号',
  },
  {
    provider: 'zhipu',
    name: '智谱GLM',
    icon: icons.zhipu,
    base_url: 'https://open.bigmodel.cn/api/paas/v4/',
    models: ['glm-4.7', 'glm-4-air', 'glm-4.6'],
    default_model: 'glm-4.7',
    website: 'https://bigmodel.cn/',
    notes: '例如: 公司专用账号',
  },
  {
    provider: 'deepseek',
    name: 'DeepSeek',
    icon: icons.deepseek,
    base_url: 'https://api.deepseek.com',
    models: ['deepseek-chat', 'deepseek-reasoner'],
    default_model: 'deepseek-chat',
    website: 'https://platform.deepseek.com/',
    notes: '例如: 公司专用账号',
  },
  {
    provider: 'openai',
    name: 'OpenAI',
    icon: icons.openai,
    base_url: 'https://api.openai.com/v1',
    models: ['gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo'],
    default_model: 'gpt-4o-mini',
    website: 'https://platform.openai.com/',
    notes: '例如: 公司专用账号',
  },
  {
    provider: 'other',
    name: '自定义',
    icon: '…',
    base_url: '',
    models: [],
    default_model: '',
    website: '',
    notes: '例如: 公司专用账号',
  },
]
