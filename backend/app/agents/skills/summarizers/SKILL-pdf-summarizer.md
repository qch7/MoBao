---
name: pdf-summarizer
description: 总结 PDF 文档内容，支持全文摘要和关键词聚焦摘要。基于 file_parser_service 已提取的文本，通过 LLM 分块摘要生成结构化总结。
---

# PDF Summarizer

对已上传的 PDF 文档生成结构化摘要，建立在 `file_parser_service` 提取的文本之上（不重复解析文件）。

## 触发场景

- "总结这个 PDF"
- "这个 PDF 讲了什么"
- "帮我概括这份文档的内容"
- "围绕 XX 关键词总结这个 PDF"

## 工作流程

1. 从 `DBUploadedFile.extracted_content` 获取已提取的 PDF 全文
2. 若提供关键词，先通过 `extract_relevant_text` 过滤相关段落
3. 调用 `summarize_with_llm` 进行分块摘要 + 合并

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `text` | str | 是 | 已提取的 PDF 文本 |
| `keyword` | str | 否 | 关键词，聚焦摘要 |
| `llm_config` | dict | 否 | LLM 配置覆盖 |

## 输出格式

```json
{"summary": "1. 概述\n2. 关键要点（3-7条）\n3. 不确定性说明（如有）"}
```

## 质量规则

- 保留关键数字、日期、人名等事实信息
- 源事实与推断分开陈述
- 长文档自动分块摘要后合并，避免遗漏
- 若关键词未匹配到内容，明确告知用户

## 与 file_parser_service 的关系

- `file_parser_service._parse_pdf` → 文件上传时提取原始文本，存入 `extracted_content`
- `PDFSummarizerSkill` → 对话中按需调用，将已提取文本压缩为结构化摘要
- 两者是**上下游关系**，不重复
