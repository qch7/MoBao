<div align="center">

# 墨宝 MoBao

**多模态 AI 互动式教学智能体**

*笔墨丹青 · 教学相长*

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Vue 3](https://img.shields.io/badge/Vue-3.5+-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-336791?logo=postgresql&logoColor=white)](https://postgresql.org)
[![Redis](https://img.shields.io/badge/Redis-5+-DC382D?logo=redis&logoColor=white)](https://redis.io)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 项目简介

**墨宝**是一款面向教师的 AI 教学辅助系统，基于 **LangGraph 多智能体架构**，通过多轮对话引导教师明确教学意图，自动生成 **PPT 课件**、**Word 教案** 和 **互动小游戏**，让备课效率提升数倍。

系统采用「**墨韵书卷**」中国风设计语言，以朱砂红 + 水墨黑为主色调，融合 **Live2D 虚拟形象** 与 **Three.js 沉浸场景**，打造优雅的教学设计体验。

### 核心功能

| 模块 | 功能 | 说明 |
|------|------|------|
| **多智能体对话** | LangGraph 工作流 | Supervisor 路由 → Interviewer 意图引导 → Architect 蓝图设计，多轮对话逐步确认教学要素 |
| **课件生成** | PPT + Word + 游戏 | 三种 PPT 引擎可在「模型配置」中选择：自研 Agent 引擎、Codex 引擎、模板快速生成（python-pptx，兼作兜底）；版本化管理与增量编辑 |
| **文件解析** | 多格式参考资料 | 支持 PDF / Word / PPT / 图片上传，自动提取文本内容辅助课件生成 |
| **知识库 RAG** | 多层向量检索 | 系统知识库 + 个人知识库（支持分享码），会话 RAG + 跨会话长期记忆 |
| **多模态 RAG** | ColPALI 视觉检索 | 基于 ColPALI 引擎的 PDF 页面级视觉向量检索 |
| **智能记忆** | 多层记忆体系 | Active/Short-term/Summary/UserProfile 四层记忆，Redis 缓存加速 |
| **语音合成** | Edge-TTS | AI 回复实时语音播放 |
| **个人中心** | 身份卡 + API Key | 多张教师身份卡管理，用户自定义 LLM/Embedding/图像/视频/音频模型配置 |
| **用户系统** | JWT 认证 | 多用户数据隔离，MinIO 对象存储 |

---

## 技术架构

```
┌────────────────────────────────────────────────────┐
│                Frontend (Vue 3)                    │
│  Vite · Element Plus · Pinia · Vue Router          │
│  Three.js · Live2D · KaTeX · Marked · Howler       │
├──── Components ────────────────────────────────────┤
│  Chat (Input/MessageList/SessionList/IntentPanel)  │
│  Generate (ControlPanel/Preview)                   │
│  Layout (SideBar/UserCorner) · Profile · Live2D    │
└────────────────────┬───────────────────────────────┘
                     │ REST API (JWT) + SSE Streaming
┌────────────────────▼───────────────────────────────┐
│               Backend (FastAPI)                    │
│  SQLAlchemy 2.0 · asyncpg · Pydantic v2            │
│  python-jose · bcrypt · aiofiles · httpx           │
├────────────────────────────────────────────────────┤
│  ┌─ Agents (LangGraph) ─────────────────────────┐  │
│  │  Supervisor → Interviewer (Chat) / Architect  │  │
│  │  Reviewer (审查) · Workflow (StateGraph)       │  │
│  ├─ Memory ──────────────────────────────────────┤  │
│  │  Active · Short-term · Summary · UserProfile  │  │
│  │  MemoryManager · SessionManager (Redis)       │  │
│  ├─ Tools ───────────────────────────────────────┤  │
│  │  PDF Page Tools (ColPALI) · RAG Retrieval     │  │
│  ├─ Skills / Prompts (SOUL.md) / MCP Client      │  │
│  └───────────────────────────────────────────────┘  │
├────────────────────────────────────────────────────┤
│  Services: Dialog · GraphDialog · LLM · RAG        │
│  PPT 引擎：Agent / Codex (pptxgenjs) · python-pptx │
│  Word Generator · Game Generator · File Parser      │
│  Memory Service · Auth · MinIO · Redis · TTS        │
└────────────────────┬───────────────────────────────┘
                     │
┌────────────────────▼───────────────────────────────┐
│          Infrastructure Services                   │
│  PostgreSQL 15+ (pgvector) · Redis · MinIO         │
└────────────────────────────────────────────────────┘
```

### LangGraph 对话工作流

```
START → [Supervisor]
          ├──→ [Architect] ──→ END
          ├──→ END (→ 前端触发课件生成)
          │
          └──→ [Interviewer]
                    │
                    v
              +---------------------------+
              |     Reason / Decide       |
              +---------------------------+
                    │
                    v
              +---------------------------+
              |         Tool Call         |
              +---------------------------+
                │      │      │      │
                │      │      │      └──→ pdf/word/text/video_summarizer (Skills)
                │      │      └─────────→ inspect_pdf_page_image
                │      └────────────────→ search_pdf_pages
                └───────────────────────→ search_uploaded_files / web_search
                    │
                    v
              +---------------------------+
              |    Observe Tool Results   |
              +---------------------------+
                    │
                    v
              +---------------------------+
              | Ask / Clarify / Summarize |
              +---------------------------+
                    │
          信息不足 ───┘
                    │
                    └────────────────────→ 回到 [Reason / Decide]

          信息充分 ──────────────────────→ END
```

- **Supervisor**：分析用户意图，路由到 Interviewer（继续对话）或 Architect（生成蓝图）
- **Interviewer**：多轮引导教师完善 13 项教学要素，并采用 ReAct 风格的“思考 → 工具调用 → 观察 → 继续追问/总结”流程
- **Interviewer 工具能力**：按需调用 `search_uploaded_files`、`web_search`、`search_pdf_pages`、`inspect_pdf_page_image`，以及由 `backend/app/agents/skills/*/SKILL.md` 自动注册的 `pdf_summarizer` / `word_summarizer` / `text_summarizer` / `video_summarizer`（视频摘要需配置百度语音识别），对附件、网页资料、教材 PDF 页面和页面截图内容进行检索与解析
- **Interviewer 工具回灌机制**：工具返回结果会被追加回当前节点上下文，供模型继续生成追问、澄清、阶段性总结与教学意图补全，而不是只做一次静态检索
- **Architect**：将结构化教学意图转化为课件蓝图
- **Reviewer**（不在对话图中，由 PPT 引擎调用）：Agent 引擎下对照蓝图审查构建出的课件内容；Codex 引擎下审查生成的 pptxgenjs 脚本；审查意见回灌给引擎修改
- **Agent PPT 引擎**：工具调用循环（写页面 / 局部修改 / 构建 / 结束），页面在 Node.js 权限沙箱中构建，根据报错、越界、文字溢出、重叠报告自行修正

---

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 25+（PPT Agent / Codex 引擎；仅用 python-pptx 时 18+ 即可）
- PostgreSQL 15+（需安装 pgvector 扩展）
- Redis 5+
- MinIO（对象存储服务）

### 1. 克隆项目

```bash
git clone https://gitee.com/m0rtyr/mo-bao.git
cd mo-bao
```

### 2. 后端配置

```bash
cd backend

# 创建虚拟环境（二选一）
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 或使用 conda
conda create -n eduAgent python=3.12
conda activate eduAgent

# 安装依赖
pip install -r requirements.txt -c constraints.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入数据库连接、LLM API Key、Redis、MinIO 等配置
```

`.env` 关键配置：

```env
# 数据库
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/edu_agent

# LLM（支持 DeepSeek / 通义千问 / 智谱GLM / OpenAI 等 OpenAI 兼容接口）
LLM_PROVIDER=qianwen
LLM_API_KEY=your_api_key_here
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL=qwen-plus

# Embedding
EMBEDDING_MODEL=text-embedding-v3

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# MinIO
MINIO_ENDPOINT=localhost:9010
MINIO_ACCESS_KEY=admin
MINIO_SECRET_KEY=12345678
```

### 3. 初始化数据库

```sql
-- 创建数据库
CREATE DATABASE edu_agent;
```

表结构由 Alembic 管理，启动后端时自动升级到最新版本，空库和旧版本留下的库都适用。也可在 `backend` 下手动执行：

```bash
python -m alembic upgrade head                              # 升级
python -m alembic revision --autogenerate -m "add xxx"      # 修改 app/entity/db.py 后生成新迁移
```

`backend/migrations/legacy/` 是改用 Alembic 之前的 SQL 脚本，由基线迁移按需执行，不要再往里面加文件。

**安装 pgvector：**

方法一（推荐 Docker）：
```bash
docker pull pgvector/pgvector:pg18-trixie
docker run -d --name pgvector \
  -e POSTGRES_PASSWORD=toor \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_DB=edu_agent \
  -p 5432:5432 \
  pgvector/pgvector:pg18-trixie
```

方法二（Windows 原生编译）：
```bash
# 以管理员身份运行 x64 Native Tools Command Prompt for VS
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

管理员账号：不再内置默认密码。在 `.env` 中设置 `ADMIN_PASSWORD`（可选 `ADMIN_USERNAME`，默认 `admin`）后启动，才会创建管理员；旧版本自动创建的 `admin/toor` 会在启动时被锁定，设置 `ADMIN_PASSWORD` 后重启即可恢复使用。

PPT 生成引擎在前端「个人中心 → 模型配置 → PPT 生成引擎」中按用户选择，未选择时使用 `.env` 的 `PPT_ENGINE`（默认 `agent`），所选引擎不可用或失败时自动回退到 python-pptx：

| 引擎 | 说明 | 依赖 |
|------|------|------|
| `agent` 自研 Agent 引擎 | 大模型通过工具逐页编写 pptxgenjs 页面，在 Node.js 权限沙箱中构建，根据报错、越界、文字溢出、重叠报告自行修正，结束前由审查智能体对照蓝图检查内容；约 5–10 分钟 | 支持工具调用的模型（可在「PPT Agent」板块单独配置） |
| `codex` Codex 引擎 | Codex CLI 编写完整 pptxgenjs 脚本，经审查后在同一沙箱中构建；约 15–20 分钟 | 安装并登录 Codex CLI，`CODEX_ENABLED=true` |
| `python-pptx` 模板快速生成 | 大模型生成大纲后套用固定模板；约 1 分钟 | 无 |

`agent` 和 `codex` 都需要先在 `backend/pptxgenjs` 下执行 `npm ci`，并要求 Node.js ≥ 25：更早版本的权限模型不限制网络，默认拒绝执行生成脚本并回退到 python-pptx（本机可信环境可设 `PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION=true`）。

生成任务在独立 Worker 中执行，默认每个 Worker 同时处理 `GENERATION_WORKER_CONCURRENCY=2` 个任务；需要更多并发时可关闭 `GENERATION_WORKER_ENABLED`，另起多个 `python -m app.workers.courseware` 进程（任务通过数据库行锁分配）。

**公网部署前请确认**（启动日志会对仍在使用默认值的配置给出提醒）：

- 修改 MinIO / PostgreSQL 默认账号密码，备份 `data/.jwt_secret` 与 `data/.data_key`（用户 API Key 加密密钥，丢失后需重新填写）
- 按需关闭开放注册 `ALLOW_REGISTRATION=false`，调整每日生成次数 `GENERATION_DAILY_LIMIT_PER_USER` 和对话条数 `CHAT_DAILY_LIMIT_PER_USER`；登录与注册已有进程内限流，多实例部署时还需在网关层限流
- 用户填写的模型地址默认只允许公网地址（`ALLOW_PRIVATE_MODEL_ENDPOINTS`）
- Node.js 权限模型不能抵御恶意代码，生成 Worker 应运行在容器或低权限账号中，并限制出站网络
- 生产环境设置 `ENABLE_API_DOCS=false`，并在 HTTPS 反向代理之后运行（此时开启 `TRUST_PROXY_HEADERS`）

### 5. 前端配置

```bash
cd frontend
npm install
npm run dev
```

访问 http://localhost:5173

课件生成通过 PostgreSQL 持久化队列执行。API 默认自动启动独立 Python Worker，
课件工坊展示资料整理及各产物的实际状态，刷新或重新打开会话会恢复任务进度。
Worker 中断后会从尚未完成的产物继续执行，自动恢复最多三次。
心跳短暂失败会在 90 秒租约内重试，持续失联会停止当前执行并重新入队。取消和超时会等待 Node、Codex 及其子进程退出，已保存的产物继续保留。

流式对话先提交用户消息并返回会话标识。刷新或离开页面会终止当前回复，已输出文本以中断状态保存，重新打开会话可查看。记忆指令与正常回复均只保存一个回复记录。
PPT、Word、游戏分别提交产物，失败后可点击「仅重试失败项」。
恢复粒度为单个产物，中断的 PPT 生成会重新执行该 PPT。

需要单独部署 Worker 时，在 `.env` 设置 `GENERATION_WORKER_ENABLED=false`，
先启动 API 创建任务表，再在 `backend` 下运行 `python -m app.workers.courseware`。
也可先执行 `python -m alembic upgrade head` 创建任务表。

新增任务接口包括 `POST /api/courseware/tasks`、
`GET /api/courseware/tasks/latest?session_id=...`、
`GET /api/courseware/tasks/{task_id}` 和 `POST /api/courseware/tasks/{task_id}/retry`。
提交接口返回 HTTP 202，可通过 UUID 格式的 `Idempotency-Key` 请求头避免重复提交。
对已有 PPT、教案的修改走 `POST /api/courseware/tasks/edit`，同样排队执行、可重试。
原 `POST /api/courseware/generate` 继续返回同步生成结果。

在 `backend` 目录运行 `venv/Scripts/python -m unittest discover -s tests -v` 可验证队列与恢复逻辑。
测试使用独立 PostgreSQL schema 和模拟生成器。

`/outputs/<session_id>/...` 生成资源需要当前会话拥有者的 Bearer 令牌。
PDF 页面查看只接受服务端页面库已登记且通过图片校验的文件。
共享知识库导入的数据通过引用保护共用不可变文件对象；删除文档会提交持久化清理任务，
生成 Worker 在确认没有文档引用后清理文件，存储暂不可用时自动重试。

教案、小游戏及教案编辑使用用户激活的默认文本模型。模板 PPT 和 Agent 引擎回退优先使用
用户的「PPT Agent」模型，其次使用用户默认模型。用户配置为空时使用服务器配置。
PPT 编辑和脚本审查也会读取用户配置。
教案、小游戏和模板 PPT 的用户模型客户端会在调用结束后释放连接。

Agent PPT 内容修改后会重新审查，最终导出前会核对实际输出的内容。
Codex 修复后的脚本需要再次审查，审查持续不通过会回退到模板引擎。课件预览会显示回退原因。模板生成及超时后使用已有脚本的情况会标记为未完成独立内容审查。
审查服务异常时会保留生成结果，并在预览页显示人工核对提示。
课件元数据中保存审查状态、布局提示数量和构建失败的页面。
在 `frontend` 下运行 `npm run test:unit` 可验证任务断线重连和切换会话的行为。

### 服务器部署

生产环境请使用 Docker Compose 部署套件（Nginx + API + 生成 Worker + PostgreSQL/pgvector + Redis + MinIO），步骤、HTTPS、备份与上线检查清单见 [deploy/README.md](deploy/README.md)。

### 6. 一键启动（可选）

项目根目录提供启动脚本：
- **Windows**：`start.bat` / `_run_backend.bat` + `_run_frontend.bat`
- **Linux/Mac**：`start.sh`

---

## 项目结构

```
mobao/
├── backend/                        # 后端服务
│   ├── app/
│   │   ├── agents/                 # LangGraph 多智能体系统
│   │   │   ├── agents/             # 智能体实现
│   │   │   │   ├── SupervisorAgent/    # 路由决策
│   │   │   │   ├── ChatAgent/          # 对话引导 (Interviewer)
│   │   │   │   ├── ArchitectAgent/     # 蓝图设计
│   │   │   │   └── ReviewerAgent/      # 内容审查
│   │   │   ├── core/               # 核心组件 (State, LLM Factory, Prompt Loader)
│   │   │   ├── memory/             # 多层记忆体系
│   │   │   │   ├── active_memory.py        # 活跃记忆
│   │   │   │   ├── short_term_memory.py    # 短期滑动窗口
│   │   │   │   ├── summary_memory.py       # 摘要记忆
│   │   │   │   ├── user_profile_memory.py  # 用户画像
│   │   │   │   ├── memory_manager.py       # 记忆调度中心
│   │   │   │   ├── session_manager.py      # 会话管理
│   │   │   │   └── redis_backend.py        # Redis 存储后端
│   │   │   ├── tools/              # 工具集 (PDF/RAG 检索)
│   │   │   ├── skills/             # 技能模块
│   │   │   ├── prompts/            # 系统 Prompt (SOUL.md)
│   │   │   ├── mcp/               # MCP 协议客户端
│   │   │   ├── debug/              # Prompt 调试
│   │   │   ├── services/           # Agent 内部服务
│   │   │   └── workflow.py         # LangGraph 工作流编排
│   │   ├── entity/                 # 数据模型
│   │   │   ├── db.py               # SQLAlchemy ORM (14+ 表)
│   │   │   └── schemas.py          # Pydantic 请求/响应模型
│   │   ├── routers/                # API 路由
│   │   │   ├── auth_router.py          # 认证 (注册/登录)
│   │   │   ├── graph_chat_router.py    # LangGraph 对话 (SSE)
│   │   │   ├── courseware_router.py     # 课件生成/版本/下载/编辑
│   │   │   ├── file_router.py          # 文件上传/解析
│   │   │   ├── knowledge_router.py     # 知识库 (系统+个人)
│   │   │   ├── profile_router.py       # 个人中心/身份卡/API Key
│   │   │   ├── workspace_router.py     # 工作空间
│   │   │   └── TTS_router.py           # 语音合成
│   │   ├── services/               # 业务服务
│   │   │   ├── auth_service.py         # JWT 认证
│   │   │   ├── minio_service.py        # MinIO 对象存储
│   │   │   └── redis_service.py        # Redis 连接管理
│   │   ├── config.py               # 应用配置 (Pydantic Settings)
│   │   ├── database.py             # 数据库连接 (asyncpg)
│   │   ├── bootstrap.py            # 应用初始化
│   │   └── main.py                 # FastAPI 入口
│   ├── data/                       # 运行时数据 (uploads/outputs/knowledge)
│   ├── migrations/                 # Alembic 迁移（versions/）与历史 SQL（legacy/）
│   ├── pptxgenjs/                  # Agent / Codex PPT 引擎运行时 (pptxgenjs + 构建框架 deck_runner)
│   ├── alembic.ini                 # Alembic 配置
│   ├── scripts/                    # 教材导入脚本
│   ├── requirements.txt            # 直接依赖
│   ├── requirements-textbook.txt   # 可选：教材视觉检索
│   └── constraints.txt             # 锁定的完整依赖版本
│
├── frontend/                       # 前端应用
│   ├── src/
│   │   ├── views/                  # 页面
│   │   │   ├── LoginView.vue           # 登录/注册
│   │   │   ├── LobbyView.vue           # 大厅首页
│   │   │   ├── HomeView.vue             # 主工作台
│   │   │   ├── ChatView.vue             # 对话页
│   │   │   ├── GenerateView.vue         # 课件生成页
│   │   │   ├── KnowledgeView.vue        # 知识库管理
│   │   │   └── ProfileView.vue          # 个人中心
│   │   ├── components/             # 组件
│   │   │   ├── chat/                   # 对话组件
│   │   │   │   ├── ChatInput.vue           # 输入框 (附件/语音)
│   │   │   │   ├── ChatMessageList.vue     # 消息列表 (Markdown/KaTeX)
│   │   │   │   ├── ChatSessionList.vue     # 会话历史
│   │   │   │   └── ChatIntentPanel.vue     # 教学意图面板
│   │   │   ├── generate/              # 生成组件
│   │   │   │   ├── GenerateControlPanel.vue # 生成控制台
│   │   │   │   └── GeneratePreview.vue      # 课件预览
│   │   │   ├── layout/                # 布局组件
│   │   │   │   ├── SideBar.vue             # 墨韵侧边栏
│   │   │   │   └── UserCorner.vue          # 用户角标
│   │   │   ├── profile/               # 个人中心组件
│   │   │   │   ├── ProfileInfo.vue         # 基本信息
│   │   │   │   ├── TeacherCardList.vue     # 身份卡列表
│   │   │   │   ├── TeacherCardModal.vue    # 身份卡编辑
│   │   │   │   ├── ApiKeyManager.vue       # API Key 管理
│   │   │   │   ├── ApiKeyFormModal.vue     # Key 表单
│   │   │   │   ├── AccountSecurity.vue     # 账号安全
│   │   │   │   └── DataOverview.vue        # 数据总览
│   │   │   ├── Live2D/                # Live2D 虚拟形象
│   │   │   ├── ThreeBackground.vue    # Three.js 粒子背景
│   │   │   └── ThreeAmbient.vue       # Three.js 环境光
│   │   ├── api/                    # API 封装 (Axios + JWT 拦截器)
│   │   ├── stores/                 # Pinia 状态管理 (auth)
│   │   ├── composables/            # 组合式函数
│   │   │   ├── useChatSessions.js      # 会话管理
│   │   │   ├── useErrorHandler.js      # 错误处理
│   │   │   └── useModal.js             # 弹窗状态
│   │   ├── config/                 # LLM 供应商配置 / 多模态配置
│   │   ├── constants/              # 常量 (教育领域枚举)
│   │   ├── utils/                  # 工具函数 (Markdown渲染/文件处理)
│   │   ├── lib/Framework/          # 内置 UI 框架库
│   │   ├── router/                 # Vue Router + 路由守卫
│   │   └── App.vue                 # 根组件
│   └── vite.config.js
│
├── docs/                           # 文档
│   ├── DATABASE_DESIGN.md              # 数据库设计
│   ├── API_DOCUMENTATION.md            # API 接口文档
│   └── GIT_GUIDE.md                    # Git 协作规范
│
├── start.bat / start.sh            # 一键启动脚本
└── ssh_tunnel.bat                  # SSH 隧道 (远程开发)
```

---

## 数据库设计

14+ 张核心表，覆盖用户、对话、课件、知识库全链路：

| 表名 | 用途 |
|------|------|
| `users` | 用户认证（bcrypt + JWT） |
| `teacher_profiles` | 教师身份卡（年级/学科/教学风格） |
| `user_api_keys` | 用户自定义模型 API Key 配置 |
| `chat_sessions` | 对话会话（含教学意图 JSONB + 蓝图） |
| `chat_messages` | 对话消息历史（含 reasoning 字段） |
| `uploaded_files` | 上传的参考资料 |
| `outputed_files` | 生成的产出文件（JSONB 元数据） |
| `courseware_results` | 课件生成任务记录 |
| `courseware_versions` | 课件版本链（支持增量编辑） |
| `knowledge_documents` | 系统知识库文档 |
| `knowledge_chunks` | 系统知识库向量块（pgvector） |
| `personal_libraries` | 个人知识库（支持分享码） |
| `personal_library_documents` | 个人知识库文档 |
| `personal_library_chunks` | 个人知识库向量块 |
| `session_rag_chunks` | 会话级 RAG 向量块 |
| `long_term_rag_chunks` | 跨会话长期记忆向量 |
| `documents` / `pages` / `page_patches` | PDF 多模态 RAG（ColPALI 视觉向量） |

> 详细设计见 [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)

---

## API 概览

| 模块 | 端点 | 认证 |
|------|------|------|
| 认证 | `POST /api/auth/register` · `POST /api/auth/login` · `GET /api/auth/me` | 部分 |
| 个人中心 | `GET/PUT /api/profile/me` · `CRUD /api/profile/cards` · `CRUD /api/profile/api-keys` | ✔️ |
| 对话 | `POST /api/agent/chat/send` (SSE Streaming) · `GET /api/agent/chat/sessions` | ✔️ |
| 文件 | `POST /api/files/upload` · `GET /api/files/{id}` | ✔️ |
| 课件 | `POST /api/courseware/tasks`（异步任务）· `POST /api/courseware/generate` · 版本管理 · 下载 · 编辑 | ✔️ |
| 知识库 | `POST /api/knowledge/system/upload` · `GET /api/knowledge/search` · 个人知识库 CRUD | ✔️ |
| 工作空间 | `GET /api/workspace/*` | ✔️ |
| 语音合成 | `GET/POST /api/tts` | ✔️ |

> 完整文档见 [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) 或 Swagger UI (`/docs`)

---

## 智能体与记忆架构

### 多智能体系统

基于 **LangGraph StateGraph** 构建，采用 Supervisor 路由模式：

- **SupervisorAgent**：分析对话上下文，决策路由（继续采访 / 生成蓝图 / 结束）
- **ChatAgent (Interviewer)**：基于 SOUL.md 系统提示，采用 ReAct 架构按需调用附件检索、网页搜索、PDF 页面检索与页面解析等工具，多轮引导教师明确教学意图
- **ArchitectAgent**：将结构化意图转化为可执行的课件蓝图 (Blueprint)
- **ReviewerAgent**：在 PPT 引擎内对照蓝图审查课件内容 / 脚本，不是对话图的节点

对话图本身是 `START → Supervisor → Interviewer | Architect → END` 的单轮路由；Interviewer 的“思考 → 工具 → 观察”循环在节点内部完成（最多 4 轮工具调用）。课件生成不经过对话图，由前端提交到持久化任务队列。

### 多层记忆体系

| 层级 | 类型 | 存储 | 说明 |
|------|------|------|------|
| L1 | Active Memory | Redis | 当前对话的实时工作记忆 |
| L2 | Short-term Memory | Redis | 滑动窗口（可配置大小） |
| L3 | Summary Memory | DB + Redis | 超阈值自动摘要压缩 |
| L4 | User Profile Memory | DB | 长期用户画像与偏好 |

### RAG 检索增强

- **系统知识库**：全局共享，管理员上传
- **个人知识库**：用户自建，支持分享码共享
- 对话的系统库、个人库、混合或关闭选择会随会话保存。生成任务入队时固定资料范围，失败项重试沿用原任务范围，历史会话默认使用系统库。
- 上传后立即返回，向量由生成 Worker 在后台分批建立（Worker 未运行时会一直显示“正在建立索引”）。
- 文档显示索引状态及已完成的向量块数量。索引失败保留文本，可由个人文档拥有者或系统库管理员重建，同模型重试只补齐失败块，模型配置变更需完整重建。历史索引按实际向量数量回填状态，完整的旧索引继续可用。
- **会话 RAG**：当前对话上下文向量化检索
- **跨会话 RAG**：长期记忆，带时间衰减权重
- **多模态 RAG**：ColPALI 引擎，PDF 页面级视觉向量检索。页面库用 `python scripts/import_textbooks.py 教材目录 --grade 初二 --subject 数学` 导入，默认按关键词检索 PDF 文字层；视觉向量需另装 `requirements-textbook.txt` 并下载 ColQwen2 权重，再加 `--embed` 导入。未导入时该工具返回空结果

---

## 设计语言

- **主题**：「墨韵书卷」中国风
- **主色**：朱砂红 `#C24A3A` + 水墨黑 `#2C2C2C`
- **字体**：思源宋体 (Noto Serif SC) + 思源黑体
- **特色**：印章 Logo、毛笔笔画分隔线、宣纸质感背景
- **3D 场景**：Three.js 粒子背景 + 环境光效
- **虚拟形象**：Live2D 助教角色

---

## 技术栈一览

| 层级 | 技术 |
|------|------|
| **前端框架** | Vue 3.5 · Vite 5 · Vue Router 4 · Pinia |
| **UI 组件** | Element Plus · Three.js · Live2D |
| **渲染** | Marked (Markdown) · KaTeX (数学公式) · Howler (音频) |
| **后端框架** | FastAPI · Uvicorn · Pydantic v2 · SQLAlchemy 2.0 (async) |
| **AI 框架** | LangGraph · LangChain · OpenAI SDK |
| **向量数据库** | PostgreSQL + pgvector · ColPALI (colpali-engine) |
| **文档处理** | python-pptx · python-docx · pdfplumber · PyMuPDF · Pillow |
| **PPT 引擎** | 自研 Agent 引擎 / Codex CLI + pptxgenjs (Node.js 沙箱) · python-pptx (兜底) |
| **存储服务** | PostgreSQL 15+ · Redis 5+ · MinIO |
| **认证** | python-jose (JWT) · bcrypt |
| **语音** | edge-tts |
| **可观测性** | LangSmith（可选） |

---

## License

[MIT](LICENSE)
