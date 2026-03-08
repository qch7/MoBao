<div align="center">

# 🖌️ 墨宝 MoBao

**多模态 AI 互动式教学智能体**

*笔墨丹青 · 教学相长*

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Vue 3](https://img.shields.io/badge/Vue-3.5+-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-336791?logo=postgresql&logoColor=white)](https://postgresql.org)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## ✨ 项目简介

**墨宝**是一款面向教师的 AI 教学辅助系统，通过多轮对话引导教师明确教学意图，自动生成 **PPT 课件**、**Word 教案** 和 **互动小游戏**，让备课效率提升数倍。

系统采用「**墨韵书卷**」中国风设计语言，以朱砂红 + 水墨黑为主色调，打造沉浸式教学设计体验。

### 🎯 核心功能

| 模块 | 功能 | 说明 |
|------|------|------|
| 💬 **智能对话** | 多轮意图引导 | 通过自然对话逐步确认学科、主题、知识点、教学方法等 13 项教学要素 |
| 📄 **课件生成** | PPT + Word + 游戏 | 基于结构化教学意图，一键生成三种课件 |
| 📎 **文件解析** | 多格式参考资料 | 支持 PDF / Word / PPT / 图片上传，自动提取文本内容辅助课件生成 |
| 📚 **知识库 RAG** | 向量检索增强 | 上传教学资料到 pgvector 知识库，课件生成时自动检索相关内容 |
| 👤 **个人中心** | 身份卡管理 | 多张教师身份卡（年级/学科/教学风格），支持默认卡切换、个性化课件生成 |
| 🔐 **用户系统** | JWT 认证 | 多用户数据隔离，支持注册 / 登录 / 管理员 |

---

## 🏗️ 技术架构

```
┌──────────────────────────────────┐
│         Frontend (Vue 3)         │
│  Vite · Element Plus · Pinia     │
│  Axios · Vue Router · KaTeX      │
└──────────────┬───────────────────┘
               │ REST API (JWT)
┌──────────────▼───────────────────┐
│        Backend (FastAPI)         │
│  SQLAlchemy · asyncpg · bcrypt   │
│  python-jose · python-pptx       │
├──────────────┬───────────────────┤
│  LLM Service │  RAG Service      │
│  (DeepSeek)  │  (pgvector)       │
└──────────────┴───────────────────┘
               │
┌──────────────▼───────────────────┐
│     PostgreSQL 15+ (pgvector)    │
│  users · sessions · files · ...  │
└──────────────────────────────────┘
```

---

## 🚀 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- PostgreSQL 15+ (需安装 pgvector 扩展)

### 1. 克隆项目

```bash
git clone https://gitee.com/m0rtyr/mo-bao.git
cd mobao
```

### 2. 后端配置

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
# conda
conda create -n eduAgent python=3.12
conda activate eduAgent

# 安装依赖
cd 到项目目录\backend
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入数据库连接和 API Key
```

`.env` 关键配置：

```env
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/edu_agent
DEEPSEEK_API_KEY=your_api_key_here
```

### 3. 初始化数据库
```sql
-- 创建数据库
CREATE DATABASE edu_agent;

-- 执行初始化脚本
\i init_db.sql
```

或启动后端时自动建表（SQLAlchemy `create_all`）。

安装pgvector
https://github.com/pgvector/pgvector
方法一：
安装docker
```bash
docker pull pgvector/pgvector:pg18-trixie
docker run -d --name pgvector -e POSTGRES_PASSWORD=toor -e POSTGRES_USER=postgres -e POSTGRES_DB=edu_agent -p 5432:5432 pgvector/pgvector:pg18-trixie
```

方法二（不推荐）：
安装Visual Studio
以管理员身份运行 x64 Native Tools Command Prompt for VS [version]
```bash
set "PGROOT=C:\Program Files\PostgreSQL\18"
cd %TEMP%
git clone --branch v0.8.2 https://github.com/pgvector/pgvector.git
cd pgvector
nmake /F Makefile.win
nmake /F Makefile.win install
```

### 4. 启动后端

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

默认管理员账号：`admin` / `toor`

### 5. 前端配置

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173

---

## 📁 项目结构

```
mobao/
├── backend/                # 后端服务
│   ├── app/
│   │   ├── models/         # 数据模型 (Pydantic + SQLAlchemy)
│   │   ├── routers/        # API 路由 (auth/chat/files/courseware/knowledge/profile)
│   │   ├── services/       # 业务逻辑 (dialog/auth/llm/rag/ppt/word/game)
│   │   ├── config.py       # 应用配置
│   │   ├── database.py     # 数据库连接
│   │   └── main.py         # FastAPI 入口
│   ├── init_db.sql         # 数据库建表脚本
│   └── requirements.txt
├── frontend/               # 前端应用
│   └── src/
│       ├── api/            # API 封装 (Axios + 认证拦截器)
│       ├── stores/         # Pinia 状态管理
│       ├── views/          # 页面组件 (Login/Home/Chat/Preview/Knowledge/Profile)
│       ├── router/         # 路由 + 守卫
│       └── App.vue         # 根组件 (墨韵侧边栏)
└── docs/                   # 文档
    ├── DATABASE_DESIGN.md  # 数据库设计
    └── API_DOCUMENTATION.md # API 接口文档
```

---

## 📊 数据库设计

8 张核心表：

| 表名 | 用途 |
|------|------|
| `users` | 用户认证（bcrypt + JWT） |
| `teacher_profiles` | 教师身份卡（年级/学科/教学风格） |
| `chat_sessions` | 对话会话（含教学意图 JSONB） |
| `chat_messages` | 对话消息历史 |
| `uploaded_files` | 上传的参考资料 |
| `courseware_results` | 课件生成结果 |
| `knowledge_documents` | 知识库文档元数据 |
| `knowledge_chunks` | 知识库向量分块（pgvector） |

> 详细设计见 [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)

---

## 📡 API 概览

| 模块 | 端点 | 认证 |
|------|------|------|
| 认证 | `POST /api/auth/register` · `POST /api/auth/login` · `GET /api/auth/me` | 部分 |
| 个人中心 | `GET|PUT /api/profile/me` · `CRUD /api/profile/cards` | ✔️ |
| 对话 | `POST /api/chat/send` · `GET /api/chat/sessions` | ✔️ |
| 文件 | `POST /api/files/upload` · `GET /api/files/{id}` | ✔️ |
| 课件 | `POST /api/courseware/generate` · `GET /api/courseware/{id}/download/*` | ✔️ |
| 知识库 | `POST /api/knowledge/upload` · `GET /api/knowledge/search` | ✔️ |

> 完整文档见 [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) 或 Swagger UI (`/docs`)

---

## 🎨 设计语言

- **主题**：「墨韵书卷」中国风
- **主色**：朱砂红 `#C24A3A` + 水墨黑 `#2C2C2C`
- **字体**：思源宋体 (Noto Serif SC) + 思源黑体
- **特色**：印章 Logo、毛笔笔画分隔线、宣纸质感背景

---

## 📜 License

[MIT](LICENSE)
