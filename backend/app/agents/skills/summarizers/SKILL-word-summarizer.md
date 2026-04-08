---
name: word-summarizer
description: 总结 Word 文档内容，支持全文摘要和关键词聚焦摘要。基于 file_parser_service 已提取的文本，通过 LLM 分块摘要生成结构化总结。
---

# Word Summarizer

对已上传的 Word 文档（.doc/.docx）生成结构化摘要。

## 触发场景

- "总结这个 Word 文档"
- "这份报告讲了什么"
- "帮我概括这个 docx 的内容"
- "围绕 XX 关键词总结这份文档"

## 工作流程

1. 从 `DBUploadedFile.extracted_content` 获取已提取的 Word 全文
2. 若提供关键词，先通过 `extract_relevant_text` 过滤相关段落
3. 调用 `summarize_with_llm` 进行分块摘要 + 合并

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `text` | str | 是 | 已提取的 Word 文本 |
| `keyword` | str | 否 | 关键词，聚焦摘要 |
| `llm_config` | dict | 否 | LLM 配置覆盖 |

## 输出格式

```json
{"summary": "1. 概述\n2. 关键要点（3-7条）\n3. 不确定性说明（如有）"}
```

## 质量规则

- 保留标题层级结构中的关键信息
- 表格内容如含重要数据应纳入摘要
- 长文档自动分块摘要后合并
- 若关键词未匹配到内容，明确告知用户

## 与 test/skill 版本的区别

- 不依赖 Node.js 的 `to-markdown.mjs` 转换链路
- 直接使用 `file_parser_service._parse_word`（python-docx）已提取的文本
- 异步执行，使用项目统一的 LLM 配置
