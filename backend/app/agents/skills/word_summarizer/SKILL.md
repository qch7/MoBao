---
name: word_summarizer
description: "总结老师在当前会话上传的 Word 文档（教案、讲义、试卷等）。老师问“这个 Word 讲了什么”“概括这份教案”“围绕某知识点总结文档”时使用；可用 query 指定文件名，keyword 聚焦关键词。"
input_schema:
  query:
    type: string
    description: "要总结的文件名或文件中的关键词，用来在当前会话已上传的文件里定位目标文件；只有一个文件时可留空"
  keyword:
    type: string
    description: "可选，只围绕该关键词摘取相关段落再总结；不填则总结全文"
---

# Word 摘要

对当前会话上传的 Word 文档生成全文摘要，或按关键词聚焦摘要。

- 处理器：`handler.py`；文件文本来自上传时已解析的 `extracted_content`，只在当前会话（及本轮附件）范围内查找。
- 程序内也可直接调用 `execute({}, text=..., keyword=...)`，此时不查库。
- 返回 `{"summary": ..., "filename": ...}`，由 `tool_adapter` 格式化后回灌给 Interviewer。
