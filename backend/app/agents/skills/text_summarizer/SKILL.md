---
name: text_summarizer
description: "总结当前会话上传的纯文本、Markdown、代码等文件，也作为其他类型文件的兜底摘要工具。老师要求总结文本资料且不是 PDF/Word 时使用；可用 query 指定文件名，keyword 聚焦关键词。"
input_schema:
  query:
    type: string
    description: "要总结的文件名或文件中的关键词，用来在当前会话已上传的文件里定位目标文件；只有一个文件时可留空"
  keyword:
    type: string
    description: "可选，只围绕该关键词摘取相关段落再总结；不填则总结全文"
---

# 文本摘要

对当前会话上传的文本类文件生成摘要；不限定文件类型，可作为兜底。

- 处理器：`handler.py`；文件文本来自上传时已解析的 `extracted_content`，只在当前会话（及本轮附件）范围内查找。
- 程序内也可直接调用 `execute({}, text=..., keyword=...)`，此时不查库。
- 返回 `{"summary": ..., "filename": ...}`，由 `tool_adapter` 格式化后回灌给 Interviewer。
