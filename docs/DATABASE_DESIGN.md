# 数据库设计文档

> **项目**: 多模态AI互动式教学智能体  
> **数据库**: PostgreSQL 15+  
> **ORM**: SQLAlchemy 2.0 (asyncpg)  
> **版本**: v1.1  
> **更新日期**: 2026-02-27

---

## 目录

- [功能模块分析](#功能模块分析)
- [ER 关系图](#er-关系图)
- [数据表设计](#数据表设计)
- [索引设计](#索引设计)
- [设计决策](#设计决策)
- [数据库配置](#数据库配置)

---

## 功能模块分析

### 模块零：用户认证

负责用户注册、登录和身份认证，所有数据按用户隔离。

| 数据实体 | 说明 | 关键字段 |
|----------|------|---------|
| **用户 (User)** | 系统注册用户 | 用户名、密码哈希、管理员标志 |

**认证方式**: JWT + bcrypt，Token 有效期 7 天

---

### 模块一：对话交互

负责教师与 AI 智能体的多轮对话，逐步引导确认教学意图。

| 数据实体 | 说明 | 关键字段 |
|----------|------|---------|
| **会话 (ChatSession)** | 一次完整的教学设计对话 | 所属用户、标题、教学意图、时间戳 |
| **消息 (ChatMessage)** | 会话中的单条消息 | 角色、内容、附件引用 |
| **教学意图 (TeachingIntent)** | 从对话中提取的结构化教学需求 | 学科、主题、知识点等 13 个字段 |

**数据流向**: 教师发送消息 → AI 回复 → 消息存入会话 → 意图提取后更新会话

### 模块二：文件管理

教师上传参考资料（PDF/Word/PPT/图片/视频），系统自动解析提取文本。

| 数据实体 | 说明 | 关键字段 |
|----------|------|---------|
| **上传文件 (UploadedFile)** | 文件元数据及解析结果 | 所属用户、文件名、类型、路径、大小、解析文本 |

**数据流向**: 上传文件 → 保存到存储 → 解析提取文本 → 元数据入库

### 模块三：课件生成

基于确认的教学意图，生成 PPT、Word 教案和互动小游戏。

| 数据实体 | 说明 | 关键字段 |
|----------|------|---------|
| **课件结果 (CoursewareResult)** | 一次课件生成任务的状态和产出 | 关联会话、状态、各文件路径、大纲/教案结构 |

**数据流向**: 触发生成 → 创建任务记录 → LLM 生成内容 → 写入文件 → 更新任务状态

### 模块四：知识库管理

RAG 检索增强，上传教学资料到向量知识库供课件生成参考。

| 数据实体 | 说明 | 关键字段 |
|----------|------|---------|
| **知识库文档 (KnowledgeDocument)** | 文档元数据 | 所属用户、文件名、描述、chunk 数量 |
| **知识库向量块 (KnowledgeChunk)** | 文本分块 + embedding | 内容、向量、元数据 |

**数据流向**: 上传资料 → 文本提取 → 分块 + embedding → pgvector 存储

---

## ER 关系图

```mermaid
erDiagram
    users ||--o{ chat_sessions : "拥有"
    users ||--o{ uploaded_files : "上传"
    users ||--o{ knowledge_documents : "管理"
    chat_sessions ||--o{ chat_messages : "包含"
    chat_sessions ||--o{ courseware_results : "生成"
    knowledge_documents ||--o{ knowledge_chunks : "分块"

    users {
        uuid id PK "用户ID"
        varchar username UK "用户名(唯一)"
        varchar display_name "显示名称"
        varchar hashed_password "密码哈希(bcrypt)"
        boolean is_admin "管理员标志"
        timestamp created_at "注册时间"
    }

    chat_sessions {
        uuid id PK "会话ID"
        uuid user_id FK "所属用户"
        varchar title "会话标题"
        jsonb teaching_intent "教学意图(JSONB)"
        timestamp created_at "创建时间"
        timestamp updated_at "更新时间"
    }

    chat_messages {
        uuid id PK "消息ID"
        uuid session_id FK "所属会话"
        varchar role "角色(user/assistant/system)"
        text content "消息内容"
        jsonb attachments "附件文件ID列表"
        timestamp created_at "发送时间"
    }

    uploaded_files {
        uuid id PK "文件ID"
        uuid user_id FK "所属用户"
        varchar filename "原始文件名"
        varchar file_type "文件类型"
        varchar file_path "存储路径"
        integer file_size "文件大小(字节)"
        text description "用途描述"
        text extracted_content "解析后文本"
        timestamp created_at "上传时间"
    }

    courseware_results {
        uuid id PK "课件ID"
        uuid session_id FK "关联会话"
        varchar status "状态"
        varchar ppt_path "PPT文件路径"
        varchar word_path "Word文件路径"
        varchar game_path "游戏HTML路径"
        jsonb ppt_outline "PPT大纲"
        jsonb lesson_plan "教案内容"
        text error_message "错误信息"
        timestamp created_at "创建时间"
    }

    knowledge_documents {
        uuid id PK "文档ID"
        uuid user_id FK "所属用户"
        varchar filename "文件名"
        text description "描述"
        varchar file_path "存储路径"
        integer chunk_count "分块数量"
        timestamp created_at "上传时间"
    }

    knowledge_chunks {
        uuid id PK "块ID"
        uuid doc_id FK "所属文档"
        integer chunk_index "块序号"
        text content "文本内容"
        vector embedding "向量(1024维)"
        jsonb metadata "元数据"
        timestamp created_at "创建时间"
    }
```

---

## 数据表设计

### 0. `users` — 用户表

存储系统注册用户，所有业务数据通过 `user_id` 关联到用户。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 用户唯一标识 |
| `username` | `VARCHAR(100)` | `UNIQUE NOT NULL` | 登录用户名 |
| `display_name` | `VARCHAR(200)` | `NOT NULL DEFAULT ''` | 显示名称 |
| `hashed_password` | `VARCHAR(200)` | `NOT NULL` | bcrypt 密码哈希 |
| `is_admin` | `BOOLEAN` | `DEFAULT FALSE` | 管理员标志 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 注册时间 |

---

### 1. `chat_sessions` — 对话会话表

存储教师与 AI 的对话会话，每次"新建对话"创建一条记录。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 会话唯一标识 |
| `user_id` | `UUID` | `FK → users(id) ON DELETE CASCADE` | 所属用户 |
| `title` | `VARCHAR(255)` | `NOT NULL DEFAULT '新课件对话'` | 会话标题 |
| `teaching_intent` | `JSONB` | `NULL` | 结构化教学意图 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 最后更新时间 |

**`teaching_intent` JSONB 结构示例**：

```json
{
  "subject": "数学",
  "topic": "分数的认识",
  "grade_level": "小学三年级",
  "duration": "45分钟",
  "teaching_goals": ["认识分数的基本概念", "理解分数的意义"],
  "knowledge_points": ["分数的定义", "分子与分母"],
  "key_points": ["分数的意义"],
  "difficult_points": ["分数与除法的关系"],
  "teaching_methods": ["讲授法", "实物演示"],
  "interaction_design": ["分组讨论", "动手操作"],
  "style_preference": "趣味活泼",
  "additional_notes": "",
  "is_complete": true
}
```

---

### 2. `chat_messages` — 对话消息表

存储会话中的每条消息，按时间排序还原对话过程。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 消息唯一标识 |
| `session_id` | `UUID` | `FK → chat_sessions(id) ON DELETE CASCADE` | 所属会话 |
| `role` | `VARCHAR(20)` | `NOT NULL` | 角色：`user` / `assistant` / `system` |
| `content` | `TEXT` | `NOT NULL` | 消息文本内容 |
| `attachments` | `JSONB` | `DEFAULT '[]'` | 关联的文件 ID 列表 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 发送时间 |

---

### 3. `uploaded_files` — 上传文件表

存储教师上传的参考资料元数据，物理文件存放在对象存储或本地磁盘。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 文件唯一标识 |
| `user_id` | `UUID` | `FK → users(id) ON DELETE CASCADE` | 所属用户 |
| `filename` | `VARCHAR(500)` | `NOT NULL` | 原始文件名 |
| `file_type` | `VARCHAR(20)` | `NOT NULL` | 类型枚举：`pdf`/`word`/`ppt`/`image`/`video`/`other` |
| `file_path` | `VARCHAR(1000)` | `NOT NULL` | 存储路径（本地路径或对象存储 Key） |
| `file_size` | `INTEGER` | `DEFAULT 0` | 文件大小（字节） |
| `description` | `TEXT` | `DEFAULT ''` | 教师描述的用途 |
| `extracted_content` | `TEXT` | `DEFAULT ''` | 解析提取的文本内容 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 上传时间 |

---

### 4. `courseware_results` — 课件生成结果表

每次课件生成请求创建一条记录，同一会话可多次生成。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 课件唯一标识 |
| `session_id` | `UUID` | `FK → chat_sessions(id) ON DELETE CASCADE` | 关联的对话会话 |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'pending'` | 状态：`pending`/`generating`/`completed`/`failed` |
| `ppt_path` | `VARCHAR(1000)` | `NULL` | PPT 文件路径 |
| `word_path` | `VARCHAR(1000)` | `NULL` | Word 教案路径 |
| `game_path` | `VARCHAR(1000)` | `NULL` | 互动游戏 HTML 路径 |
| `ppt_outline` | `JSONB` | `NULL` | PPT 大纲结构 |
| `lesson_plan` | `JSONB` | `NULL` | 教案内容结构 |
| `error_message` | `TEXT` | `NULL` | 失败时的错误信息 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 创建时间 |

---

### 5. `knowledge_documents` — 知识库文档表

存储上传到 RAG 知识库的文档元数据。向量数据存储在 pgvector 的 `knowledge_chunks` 表中。

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `UUID` | `PK, DEFAULT gen_random_uuid()` | 文档唯一标识 |
| `user_id` | `UUID` | `FK → users(id) ON DELETE CASCADE` | 所属用户 |
| `filename` | `VARCHAR(500)` | `NOT NULL` | 原始文件名 |
| `description` | `TEXT` | `DEFAULT ''` | 资料描述 |
| `file_path` | `VARCHAR(1000)` | `NOT NULL` | 文件存储路径 |
| `chunk_count` | `INTEGER` | `DEFAULT 0` | 文本分块数量 |
| `created_at` | `TIMESTAMPTZ` | `DEFAULT NOW()` | 上传时间 |

---

## 索引设计

```sql
-- 消息按会话 + 时间排序（最频繁的查询模式）
CREATE INDEX idx_messages_session_time ON chat_messages(session_id, created_at);

-- 课件按会话查询
CREATE INDEX idx_courseware_session ON courseware_results(session_id);

-- 会话按更新时间倒序（会话列表）
CREATE INDEX idx_sessions_updated ON chat_sessions(updated_at DESC);

-- 会话按用户查询
CREATE INDEX idx_sessions_user ON chat_sessions(user_id);

-- 用户名唯一索引（username 列已有 UNIQUE 约束，自动创建）
CREATE INDEX idx_users_username ON users(username);

-- 文件 / 知识库按用户查询
CREATE INDEX idx_uploaded_files_user ON uploaded_files(user_id);
CREATE INDEX idx_knowledge_docs_user ON knowledge_documents(user_id);
```

---

## 设计决策

| 决策点 | 方案 | 理由 |
|--------|------|------|
| 用户认证方式 | **JWT + bcrypt** | 轻量无状态，不依赖第三方 OAuth，适合教学场景 |
| 数据隔离方式 | **user_id FK** 在顶层表 | 会话/文件/知识库通过 `user_id` 隔离，子表（消息/课件/向量块）通过 CASCADE 级联 |
| TeachingIntent 存储方式 | **JSONB 列**（非独立表） | 13 个字段，结构可能扩展，JSONB 更灵活；且与会话 1:1 关系，无需单独建表 |
| 消息附件引用 | **JSONB 数组** `["file-id-1"]` | 附件数量少（通常 0-3 个），无需关联表 |
| 课件大纲/教案内容 | **JSONB 列** | 嵌套结构复杂且主要用于序列化传输，不需要 SQL 查询内部字段 |
| 知识库向量存储 | **pgvector** | 直接在 PostgreSQL 中管理向量，减少外部依赖 |
| 文件物理存储 | **本地磁盘**（可后续迁移 MinIO） | 当前阶段优先简单，`file_path` 字段兼容本地路径和对象存储 Key |
| 级联删除 | `ON DELETE CASCADE` | 删除用户/会话时自动清理关联数据 |
| UUID 主键 | `gen_random_uuid()` | 与现有 Pydantic 模型一致，便于分布式场景 |

---

## 数据库配置

### 环境变量

```env
# PostgreSQL 连接（.env 文件）
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/edu_agent
```

### 建库命令

```sql
-- 以 postgres 超级用户执行
CREATE DATABASE edu_agent
    WITH ENCODING = 'UTF8'
         LC_COLLATE = 'zh_CN.UTF-8'
         LC_CTYPE = 'zh_CN.UTF-8';
```

> Windows 环境下如无 `zh_CN.UTF-8` 排序规则，可省略 `LC_COLLATE` 和 `LC_CTYPE` 参数。

### 完整建表 SQL

```sql
-- ========================================
-- 多模态AI互动式教学智能体 - 数据库初始化
-- ========================================

-- 1. 对话会话表
CREATE TABLE IF NOT EXISTS chat_sessions (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title            VARCHAR(255) NOT NULL DEFAULT '新课件对话',
    teaching_intent  JSONB,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);

-- 2. 对话消息表
CREATE TABLE IF NOT EXISTS chat_messages (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id  UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role        VARCHAR(20) NOT NULL,
    content     TEXT NOT NULL,
    attachments JSONB DEFAULT '[]',
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- 3. 上传文件表
CREATE TABLE IF NOT EXISTS uploaded_files (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename          VARCHAR(500) NOT NULL,
    file_type         VARCHAR(20) NOT NULL,
    file_path         VARCHAR(1000) NOT NULL,
    file_size         INTEGER DEFAULT 0,
    description       TEXT DEFAULT '',
    extracted_content TEXT DEFAULT '',
    created_at        TIMESTAMPTZ DEFAULT NOW()
);

-- 4. 课件生成结果表
CREATE TABLE IF NOT EXISTS courseware_results (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id    UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    status        VARCHAR(20) NOT NULL DEFAULT 'pending',
    ppt_path      VARCHAR(1000),
    word_path     VARCHAR(1000),
    game_path     VARCHAR(1000),
    ppt_outline   JSONB,
    lesson_plan   JSONB,
    error_message TEXT,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- 5. 知识库文档表
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename    VARCHAR(500) NOT NULL,
    description TEXT DEFAULT '',
    file_path   VARCHAR(1000) NOT NULL,
    chunk_count INTEGER DEFAULT 0,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ========================================
-- 索引
-- ========================================
CREATE INDEX IF NOT EXISTS idx_messages_session_time ON chat_messages(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_courseware_session ON courseware_results(session_id);
CREATE INDEX IF NOT EXISTS idx_sessions_updated ON chat_sessions(updated_at DESC);
```

---

## 数据量估算

| 表 | 单条大小（估算） | 预期数据量 | 说明 |
|---|---|---|---|
| `users` | ~0.5 KB | 百级 | 密码哈希 ~60 字节 |
| `chat_sessions` | ~2 KB | 千级 | 教学意图 JSONB 约 1-2 KB |
| `chat_messages` | ~1 KB | 万级 | 每会话约 10-30 条消息 |
| `uploaded_files` | ~10 KB - 1 MB | 千级 | extracted_content 可能较大 |
| `courseware_results` | ~5 KB | 千级 | JSONB 大纲/教案各约 2 KB |
| `knowledge_documents` | ~0.5 KB | 百级 | 仅元数据 |
| `knowledge_chunks` | ~5 KB | 万级 | 含 1024 维向量 |

> 整体数据量较小，PostgreSQL 单机轻松承载，无需分库分表。
