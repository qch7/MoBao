# 多模态AI互动式教学智能体 - API 接口文档

> **版本**: 1.0.0  
> **基础地址**: `http://localhost:8000`  
> **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)  
> **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
>
> 本文档为手工维护的概览，字段以运行中服务的 `/docs`（OpenAPI）为准；生产环境可用 `ENABLE_API_DOCS=false` 关闭在线文档。

---

## 目录

- [通用说明](#通用说明)
- [系统接口](#系统接口)
- [认证 /api/auth](#认证-apiauth)
- [个人中心 /api/profile](#个人中心-apiprofile)
- [对话交互 /api/agent/chat](#对话交互-apiagentchat)
- [文件管理 /api/files](#文件管理-apifiles)
- [课件生成 /api/courseware](#课件生成-apicourseware)
- [知识库管理 /api/knowledge](#知识库管理-apiknowledge)
- [数据模型](#数据模型)
- [错误处理](#错误处理)

---

## 通用说明

### 请求格式

- `Content-Type: application/json`（JSON 请求体）
- `Content-Type: multipart/form-data`（文件上传）

### 响应格式

所有接口返回 JSON 格式数据。成功时返回 HTTP 200，失败时返回对应的 HTTP 状态码及错误信息：

```json
{
  "detail": "错误描述信息"
}
```

### CORS 配置

允许的来源：`http://localhost:5173`、`http://localhost:3000`

### 认证方式

除认证接口外，所有 API 均需携带 JWT Token：

```
Authorization: Bearer <access_token>
```

未携带或 Token 无效时返回 `401 Unauthorized`。

---

## 系统接口

### `GET /` — 系统信息

返回应用基础信息。

**响应示例**：
```json
{
  "name": "多模态AI互动式教学智能体",
  "version": "1.0.0",
  "docs": "/docs",
  "status": "running"
}
```

---

### `GET /api/health` — 健康检查

**响应示例**：
```json
{
  "status": "healthy",
  "model": "deepseek-chat"
}
```

---

## 认证 `/api/auth`

用户注册、登录和身份验证。注册和登录接口不需要认证。

### `POST /api/auth/register` — 注册

**请求体**：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `username` | `string` | **是** | 用户名（唯一） |
| `password` | `string` | **是** | 密码 |
| `display_name` | `string` | 否 | 显示名称，默认与用户名相同 |

**响应** `TokenResponse`：

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": "a1b2c3d4-...",
    "username": "teacher1",
    "display_name": "张老师"
  }
}
```

**错误**: `400` — 用户名已存在

---

### `POST /api/auth/login` — 登录

**请求体**：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `username` | `string` | **是** | 用户名 |
| `password` | `string` | **是** | 密码 |

**响应**: 同注册接口，返回 `TokenResponse`

**错误**: `401` — 用户名或密码错误

---

### `GET /api/auth/me` — 获取当前用户

需要认证。

**响应** `UserInfo`：

```json
{
  "id": "a1b2c3d4-...",
  "username": "admin",
  "display_name": "管理员"
}
```

---

## 个人中心 `/api/profile`

用户资料管理和教师身份卡 CRUD。所有接口均需认证。

### `GET /api/profile/me` — 获取完整个人资料

返回用户基本信息和所有身份卡。

**响应** `UserProfile`：

```json
{
  "id": "a1b2c3d4-...",
  "username": "teacher1",
  "display_name": "李明华",
  "email": "limh@school.edu.cn",
  "phone": "13800006789",
  "bio": "从教十五年...",
  "teacher_profiles": [
    {
      "id": "p1-...",
      "name": "高二语文教师",
      "grade": "高二",
      "subject": "语文",
      "gender": "男",
      "age": 38,
      "teaching_years": 15,
      "school": "第一中学",
      "teaching_styles": ["启发引导", "互动讨论"],
      "is_default": true,
      "created_at": "2026-01-15T10:00:00Z",
      "updated_at": "2026-02-28T16:30:00Z"
    }
  ]
}
```

---

### `PUT /api/profile/me` — 更新个人信息

**请求体** `UserProfileUpdate`：

| 字段 | 类型 | 说明 |
|------|------|------|
| `display_name` | `string` | 显示名称 |
| `email` | `string` | 邮箱 |
| `phone` | `string` | 手机号 |
| `bio` | `string` | 个人简介 |

**响应**: `UserProfile`（同 GET /api/profile/me）

---

### `GET /api/profile/cards` — 获取身份卡列表

**响应**: `TeacherProfileResponse[]`

---

### `GET /api/profile/cards/{card_id}` — 获取单个身份卡

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `card_id` | path | `string` | 身份卡 ID |

**响应**: `TeacherProfileResponse`

**错误**: `404` — 身份卡不存在

---

### `POST /api/profile/cards` — 创建身份卡

**请求体** `TeacherProfileCreate`：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | `string` | **是** | 身份卡名称 |
| `grade` | `string` | 否 | 年级 |
| `subject` | `string` | 否 | 学科 |
| `gender` | `string` | 否 | 性别 |
| `age` | `int` | 否 | 年龄 |
| `teaching_years` | `int` | 否 | 教龄 |
| `school` | `string` | 否 | 学校 |
| `teaching_styles` | `string[]` | 否 | 教学风格 |
| `is_default` | `boolean` | 否 | 是否设为默认 |

**响应**: `201` + `TeacherProfileResponse`

> 第一张卡自动设为默认。设为默认时自动取消其他卡的默认状态。

---

### `PUT /api/profile/cards/{card_id}` — 更新身份卡

请求体同创建（不含 `is_default`）。

**响应**: `TeacherProfileResponse`

**错误**: `404` — 身份卡不存在

---

### `DELETE /api/profile/cards/{card_id}` — 删除身份卡

**响应**: `204 No Content`

> 删除默认卡时，自动将最早创建的卡设为默认。

**错误**: `404` — 身份卡不存在

---

### `PUT /api/profile/cards/{card_id}/default` — 设为默认

将指定身份卡设为默认，自动取消其他卡的默认状态。

**响应**: `TeacherProfileResponse`

**错误**: `404` — 身份卡不存在

---

## 对话交互 `/api/agent/chat`

教师与 AI 的多轮对话交互，用于引导和确定教学意图。

### `POST /api/agent/chat/send` — 发送对话消息

**请求体** `ChatRequest`：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `session_id` | `string` | 否 | 会话 ID，为空时创建新会话 |
| `message` | `string` | **是** | 用户消息内容 |
| `file_ids` | `string[]` | 否 | 关联的已上传文件 ID 列表 |

**请求示例**：
```json
{
  "message": "我想做一节小学三年级的数学课，主题是分数的认识",
  "file_ids": []
}
```

默认以 SSE（`text/event-stream`）返回：依次为 `session`、若干 `reasoning` / `chunk`，最后是携带 `ChatResponse` 的 `final`，失败时为 `error`。`ENABLE_STREAMING=false` 时直接返回 `ChatResponse`。超过每日条数（`CHAT_DAILY_LIMIT_PER_USER`，默认 200 条 / 24 小时）返回 `429`。

**响应** `ChatResponse`：

| 字段 | 类型 | 说明 |
|------|------|------|
| `session_id` | `string` | 会话 ID |
| `message` | `string` | AI 回复内容 |
| `teaching_intent` | `TeachingIntent?` | 当前解析出的教学意图 |
| `is_intent_complete` | `boolean` | 教学意图是否已完整 |
| `suggested_actions` | `string[]` | 建议的后续操作 |

**响应示例**：
```json
{
  "session_id": "a1b2c3d4-...",
  "message": "好的！小学三年级数学《分数的认识》。请问您希望这节课的时长是多少？...",
  "teaching_intent": {
    "subject": "数学",
    "topic": "分数的认识",
    "grade_level": "小学三年级",
    "is_complete": false
  },
  "is_intent_complete": false,
  "suggested_actions": ["补充课时时长", "上传参考资料"]
}
```

---

### `GET /api/agent/chat/sessions` — 获取会话列表

返回当前用户的对话会话列表。

**响应**: `ChatSession[]`

---

### `GET /api/agent/chat/sessions/{session_id}` — 获取会话详情

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `session_id` | path | `string` | 会话 ID |

**响应**: `ChatSession` 对象（含完整消息历史和教学意图）

**错误**: `404` — 会话不存在

---

### `GET /api/agent/chat/sessions/{session_id}/intent` — 获取教学意图

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `session_id` | path | `string` | 会话 ID |

**响应**: `TeachingIntent` 对象

**错误**: `404` — 会话不存在

---

## 文件管理 `/api/files`

教师上传的参考资料（PDF、Word、PPT、图片等）管理。

### `POST /api/files/upload` — 上传文件

**请求格式**: `multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | `file` | **是** | 上传的文件 |
| `description` | `string` | 否 | 文件用途描述（如"参照此PDF的格式"） |

**响应示例**：
```json
{
  "id": "f5e6d7c8-...",
  "filename": "分数教学参考.pdf",
  "file_type": "pdf",
  "file_size": 204800,
  "extracted_preview": "第一章 分数的基本概念...",
  "message": "文件上传并解析成功"
}
```

**支持的文件类型**：

| FileType | 说明 |
|----------|------|
| `pdf` | PDF 文档 |
| `word` | Word 文档 (.doc/.docx) |
| `ppt` | PPT 演示文稿 (.ppt/.pptx) |
| `image` | 图片文件 |
| `video` | 视频文件 |
| `other` | 其他类型 |

---

### `GET /api/files/{file_id}` — 获取文件信息

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `file_id` | path | `string` | 文件 ID |

**响应**: `UploadedFile` 对象

**错误**: `404` — 文件不存在

---

### `GET /api/files/{file_id}/content` — 获取解析后的文本内容

返回文件经 OCR / 文本提取后的纯文本内容。

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `file_id` | path | `string` | 文件 ID |

**响应示例**：
```json
{
  "content": "提取后的完整文本内容..."
}
```

**错误**: `404` — 文件不存在

---

### `GET /api/files/{file_id}/download` — 下载原始文件

直接返回文件二进制流。

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `file_id` | path | `string` | 文件 ID |

**响应**: 文件二进制流（`application/octet-stream`）

**错误**: `404` — 文件不存在

---

## 课件生成 `/api/courseware`

基于对话中确认的教学意图，生成 PPT、Word 教案和互动小游戏。

### `POST /api/courseware/tasks` — 提交生成任务（推荐）

生成在独立 Worker 中排队执行，接口立即返回 `202` 和任务对象，前端轮询进度。可带 `Idempotency-Key` 请求头（UUID）防止重复提交；同一会话已有进行中的任务时直接返回该任务。

**请求体** `GenerateRequest`：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `session_id` | `string` | **是** | — | 会话 ID |
| `generate_ppt` | `boolean` | 否 | `true` | 是否生成 PPT |
| `generate_word` | `boolean` | 否 | `true` | 是否生成 Word 教案 |
| `generate_game` | `boolean` | 否 | `false` | 是否生成互动游戏 |
| `game_type` | `string` | 否 | `"quiz"` | 游戏类型：`quiz` / `matching` / `sorting` |
| `enable_web_search` | `boolean` | 否 | `false` | PPT Agent 是否可联网搜索 |

**响应示例**（任务对象，`GET` 接口返回同样结构）：
```json
{
  "id": "5f0c...",
  "session_id": "a1b2c3d4-...",
  "courseware_id": "9a8b7c6d-...",
  "status": "running",
  "stage": "正在生成PPT 课件",
  "steps": {
    "context": {"label": "资料整理", "status": "completed"},
    "ppt": {"label": "PPT 课件", "status": "running", "detail": "PPT Agent 第 3 轮 · 已编写 2 页"},
    "word": {"label": "Word 教案", "status": "pending"}
  },
  "failed": {},
  "retryable": false,
  "recovery_count": 0
}
```

`status` 取值：`queued` / `running` / `completed` / `partial_success` / `failed`。完成的步骤带 `file_ids`，用 `GET /api/courseware/files/{file_id}/download` 下载。

**错误**：
- `404` — 会话不存在
- `400` — 教学意图未确定
- `409` — `Idempotency-Key` 已用于不同的请求
- `422` — 未选择任何生成内容
- `429` — 超过每日生成和修改次数（`GENERATION_DAILY_LIMIT_PER_USER`，默认 20 次 / 24 小时）

### `POST /api/courseware/tasks/edit` — 按意见修改某一版 PPT 或教案

同样进入任务队列并计入每日次数，返回上面的任务对象（`is_edit` 为 `true`）。结果保存为被修改版本的子版本，失败不影响原版本。支持 `Idempotency-Key`。

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `session_id` | `string` | **是** | 会话 ID |
| `target_kind` | `string` | 否 | `ppt`（默认）或 `word` |
| `target_file_id` | `string` | 否 | 基于哪个版本修改，默认最新版本 |
| `modification` | `string` | **是** | 修改意见，最多 4000 字 |

**错误**：`400` 不支持修改这种产物；`404` 找不到文件或它的可修改内容；`409` 会话里有其他任务正在执行；`429` 超过每日次数

### `GET /api/courseware/tasks/latest?session_id=...` — 会话最新任务

### `GET /api/courseware/tasks/{task_id}` — 查询任务进度

### `POST /api/courseware/tasks/{task_id}/retry` — 只重试失败的产物

---

### `POST /api/courseware/generate` — 同步生成（兼容旧前端）

请求体同上。内部同样进入任务队列，接口等待任务结束后返回；超过 `GENERATION_TASK_TIMEOUT × 2` 秒仍未结束时返回 `504`，此时任务仍在后台继续。

**响应示例**：
```json
{
  "id": "9a8b7c6d-...",
  "status": "completed",
  "files": [{"id": "...", "kind": "ppt", "filename": "分数的认识_ab12cd34.pptx"}],
  "failed": {},
  "message": "课件生成完成"
}
```

---

### `GET /api/courseware/{courseware_id}` — 获取课件结果

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `courseware_id` | path | `string` | 课件 ID |

**响应**: `CoursewareResult` 对象

**错误**: `404` — 课件不存在

---

### `GET /api/courseware/{courseware_id}/download/ppt` — 下载 PPT

**响应**: PPT 文件流（`application/vnd.openxmlformats-officedocument.presentationml.presentation`）

**错误**: `404` — PPT 文件不存在

---

### `GET /api/courseware/{courseware_id}/download/word` — 下载 Word 教案

**响应**: Word 文件流（`application/vnd.openxmlformats-officedocument.wordprocessingml.document`）

**错误**: `404` — Word 文件不存在

---

### `GET /api/courseware/{courseware_id}/download/game` — 下载互动游戏

**响应**: HTML 文件流（`text/html`）

**错误**: `404` — 游戏文件不存在

---

### `GET /api/courseware/{courseware_id}/preview/game` — 预览互动游戏

返回游戏的 HTML 源码，可直接嵌入前端 iframe。

**响应示例**：
```json
{
  "html": "<!DOCTYPE html><html>...</html>"
}
```

**错误**: `404` — 游戏文件不存在

---

## 知识库管理 `/api/knowledge`

基于 RAG（检索增强生成）的知识库管理，用于丰富课件生成的内容质量。

### `POST /api/knowledge/upload` — 上传知识库资料

**请求格式**: `multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | `file` | **是** | 知识库文件 |
| `description` | `string` | 否 | 资料描述 |

**响应示例**：
```json
{
  "doc_id": "d1e2f3a4-...",
  "filename": "课程标准.pdf",
  "chunk_count": 42,
  "text_preview": "义务教育数学课程标准（2022年版）...",
  "message": "知识库资料上传成功，已分割为42个文本块"
}
```

---

### `GET /api/knowledge/search` — 搜索知识库

| 参数 | 位置 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|------|--------|------|
| `query` | query | `string` | **是** | — | 搜索关键词 |
| `top_k` | query | `int` | 否 | `5` | 返回结果数量 |

**请求示例**：
```
GET /api/knowledge/search?query=分数加减法&top_k=3
```

**响应示例**：
```json
{
  "query": "分数加减法",
  "results": [
    {
      "content": "分数加减法的基本运算规则...",
      "metadata": { "filename": "课程标准.pdf" },
      "score": 0.92
    }
  ]
}
```

---

### `GET /api/knowledge/stats` — 知识库统计

**响应示例**：
```json
{
  "total_documents": 5,
  "total_chunks": 210
}
```

---

### `DELETE /api/knowledge/{doc_id}` — 删除文档

| 参数 | 位置 | 类型 | 说明 |
|------|------|------|------|
| `doc_id` | path | `string` | 文档 ID |

**响应示例**：
```json
{
  "message": "文档 d1e2f3a4-... 已删除"
}
```

---

## 数据模型

### `TeachingIntent` — 教学意图

| 字段 | 类型 | 说明 |
|------|------|------|
| `subject` | `string` | 学科 |
| `topic` | `string` | 主题 |
| `grade_level` | `string` | 年级/学段 |
| `duration` | `string` | 课时时长 |
| `teaching_goals` | `string[]` | 教学目标 |
| `knowledge_points` | `string[]` | 知识点清单 |
| `key_points` | `string[]` | 重点 |
| `difficult_points` | `string[]` | 难点 |
| `teaching_methods` | `string[]` | 教学方法 |
| `interaction_design` | `string[]` | 互动设计思路 |
| `style_preference` | `string` | 风格偏好 |
| `additional_notes` | `string` | 其他备注 |
| `is_complete` | `boolean` | 是否信息完整 |

### `ChatSession` — 对话会话

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | `string` | 会话 UUID |
| `title` | `string` | 会话标题（默认"新课件对话"） |
| `messages` | `ChatMessage[]` | 消息列表 |
| `teaching_intent` | `TeachingIntent?` | 教学意图 |
| `created_at` | `datetime` | 创建时间 |
| `updated_at` | `datetime` | 更新时间 |

### `ChatMessage` — 对话消息

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | `string` | 消息 UUID |
| `role` | `string` | 角色：`user` / `assistant` / `system` |
| `content` | `string` | 消息内容 |
| `timestamp` | `datetime` | 时间戳 |
| `attachments` | `string[]` | 关联文件 ID 列表 |

### `UploadedFile` — 上传文件

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | `string` | 文件 UUID |
| `filename` | `string` | 原始文件名 |
| `file_type` | `FileType` | 文件类型枚举 |
| `file_path` | `string` | 存储路径 |
| `file_size` | `int` | 文件大小（字节） |
| `description` | `string` | 用途描述 |
| `extracted_content` | `string` | 提取的文本内容 |
| `uploaded_at` | `datetime` | 上传时间 |

### `CoursewareResult` — 课件结果

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | `string` | 课件 UUID |
| `session_id` | `string` | 关联会话 ID |
| `status` | `string` | 状态：`pending` / `generating` / `completed` / `failed` |
| `ppt_path` | `string?` | PPT 文件路径 |
| `word_path` | `string?` | Word 文件路径 |
| `game_path` | `string?` | 游戏 HTML 路径 |
| `created_at` | `datetime` | 创建时间 |
| `error_message` | `string?` | 错误信息 |

---

## 错误处理

所有接口统一使用 HTTP 状态码 + JSON 错误体：

| 状态码 | 说明 |
|--------|------|
| `200` | 请求成功 |
| `400` | 请求参数错误（如教学意图未完成、用户名已存在） |
| `401` | 未认证或 Token 无效/过期 |
| `404` | 资源不存在（会话/文件/课件） |
| `500` | 服务器内部错误 |

**错误响应格式**：
```json
{
  "detail": "具体的错误描述信息"
}
```

---

## 接口总览

| 模块 | 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|------|
| 系统 | `GET` | `/` | ✖ | 系统信息 |
| 系统 | `GET` | `/api/health` | ✖ | 健康检查 |
| 认证 | `POST` | `/api/auth/register` | ✖ | 注册 |
| 认证 | `POST` | `/api/auth/login` | ✖ | 登录 |
| 认证 | `GET` | `/api/auth/me` | ✔ | 当前用户 |
| 个人中心 | `GET` | `/api/profile/me` | ✔ | 获取完整资料 |
| 个人中心 | `PUT` | `/api/profile/me` | ✔ | 更新个人信息 |
| 个人中心 | `GET` | `/api/profile/cards` | ✔ | 身份卡列表 |
| 个人中心 | `GET` | `/api/profile/cards/{card_id}` | ✔ | 单个身份卡 |
| 个人中心 | `POST` | `/api/profile/cards` | ✔ | 创建身份卡 |
| 个人中心 | `PUT` | `/api/profile/cards/{card_id}` | ✔ | 更新身份卡 |
| 个人中心 | `DELETE` | `/api/profile/cards/{card_id}` | ✔ | 删除身份卡 |
| 个人中心 | `PUT` | `/api/profile/cards/{card_id}/default` | ✔ | 设为默认 |
| 对话 | `POST` | `/api/agent/chat/send` | ✔ | 发送消息 |
| 对话 | `GET` | `/api/agent/chat/sessions` | ✔ | 会话列表 |
| 对话 | `GET` | `/api/agent/chat/sessions/{session_id}` | ✔ | 会话详情 |
| 对话 | `GET` | `/api/agent/chat/sessions/{session_id}/intent` | ✔ | 教学意图 |
| 文件 | `POST` | `/api/files/upload` | ✔ | 上传文件 |
| 文件 | `GET` | `/api/files/{file_id}` | ✔ | 文件信息 |
| 文件 | `GET` | `/api/files/{file_id}/content` | ✔ | 文件内容 |
| 文件 | `GET` | `/api/files/{file_id}/download` | ✔ | 下载文件 |
| 课件 | `POST` | `/api/courseware/generate` | ✔ | 生成课件 |
| 课件 | `GET` | `/api/courseware/{courseware_id}` | ✔ | 课件结果 |
| 课件 | `GET` | `/api/courseware/{courseware_id}/download/ppt` | ✔ | 下载 PPT |
| 课件 | `GET` | `/api/courseware/{courseware_id}/download/word` | ✔ | 下载 Word |
| 课件 | `GET` | `/api/courseware/{courseware_id}/download/game` | ✔ | 下载游戏 |
| 课件 | `GET` | `/api/courseware/{courseware_id}/preview/game` | ✔ | 预览游戏 |
| 课件 | `POST` | `/api/courseware/tasks` | ✔ | 提交生成任务 |
| 课件 | `POST` | `/api/courseware/tasks/edit` | ✔ | 提交修改任务 |
| 知识库 | `POST` | `/api/knowledge/upload` | ✔ | 上传资料 |
| 知识库 | `GET` | `/api/knowledge/search` | ✔ | 搜索知识库 |
| 知识库 | `GET` | `/api/knowledge/stats` | ✔ | 统计信息 |
| 知识库 | `DELETE` | `/api/knowledge/{doc_id}` | ✔ | 删除文档 |
