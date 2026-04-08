---
name: text-summarizer
description: 总结纯文本内容，支持 LLM 全文摘要和关键词聚焦摘要。适用于 .txt/.md/.csv/.json 等文本文件。
---

# Text Summarizer

对已上传的纯文本文件生成结构化摘要。

## 触发场景

- "总结这个文本文件"
- "帮我概括这份 txt 的内容"
- "这个 markdown 文件讲了什么"
- "围绕 XX 关键词总结"

## 支持的文件类型

`.txt`、`.md`、`.csv`、`.json`、`.xml` 以及其他被 `file_parser_service` 归类为 TEXT 的格式。

## 工作流程

1. 从 `DBUploadedFile.extracted_content` 获取已提取的文本
2. 若提供关键词，先通过 `extract_relevant_text` 过滤相关段落
3. 调用 `summarize_with_llm` 进行分块摘要 + 合并

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `text` | str | 是 | 纯文本内容 |
| `keyword` | str | 否 | 关键词，聚焦摘要 |
| `llm_config` | dict | 否 | LLM 配置覆盖 |

## 输出格式

```json
{"summary": "1. 概述\n2. 关键要点（3-7条）\n3. 不确定性说明（如有）"}
```

## 质量规则

- 对于结构化文本（JSON/CSV），优先提取数据特征和统计信息
- 对于 Markdown 文档，保留章节结构信息
- 长文本自动分块摘要后合并
- 若关键词未匹配到内容，明确告知用户

## 未来扩展

- 抽取式摘要（TextRank/LSA/频率）：test/skill/text-summarizer 中已有实现，可按需引入作为无 LLM 的轻量替代方案
