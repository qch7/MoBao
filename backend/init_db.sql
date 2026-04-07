-- ========================================
-- 多模态AI互动式教学智能体 - 数据库初始化
-- 数据库: edu_agent (PostgreSQL 15+)
-- 依赖: pgvector 扩展
-- ========================================

-- ========================================
-- ⚠️ 危险操作：删除所有表（按依赖顺序）
-- 使用前请去掉注释，执行后会清空所有数据！
-- ========================================
-- DROP TABLE IF EXISTS user_api_keys CASCADE;
-- DROP TABLE IF EXISTS teacher_profiles CASCADE;
-- DROP TABLE IF EXISTS knowledge_chunks CASCADE;
-- DROP TABLE IF EXISTS knowledge_documents CASCADE;
-- DROP TABLE IF EXISTS outputed_files CASCADE;
-- DROP TABLE IF EXISTS courseware_results CASCADE;
-- DROP TABLE IF EXISTS chat_messages CASCADE;
-- DROP TABLE IF EXISTS uploaded_files CASCADE;
-- DROP TABLE IF EXISTS chat_sessions CASCADE;
-- DROP TABLE IF EXISTS users CASCADE;

-- 启用向量扩展
CREATE EXTENSION IF NOT EXISTS vector;

-- 0. 用户表
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    username VARCHAR(100) UNIQUE NOT NULL,
    display_name VARCHAR(200) NOT NULL DEFAULT '',
    hashed_password VARCHAR(200) NOT NULL,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE users
ADD COLUMN IF NOT EXISTS email VARCHAR(200) NOT NULL DEFAULT '';

ALTER TABLE users
ADD COLUMN IF NOT EXISTS phone VARCHAR(50) NOT NULL DEFAULT '';

ALTER TABLE users
ADD COLUMN IF NOT EXISTS bio TEXT NOT NULL DEFAULT '';

ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar VARCHAR(500);

-- 1. 对话会话表
CREATE TABLE IF NOT EXISTS chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID REFERENCES users (id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL DEFAULT '新课件对话',
    teaching_intent JSONB,
    rag_context TEXT DEFAULT '',
    is_pinned BOOLEAN DEFAULT FALSE,
    pinned_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS rag_context TEXT DEFAULT '';
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS blueprint JSONB;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS pinned_at TIMESTAMPTZ;

-- 2. 对话消息表
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    reasoning TEXT,
    attachments JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS reasoning TEXT;

-- 3. 上传文件表
CREATE TABLE IF NOT EXISTS uploaded_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID REFERENCES users (id) ON DELETE CASCADE,
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    filename VARCHAR(500) NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    file_path VARCHAR(1000) NOT NULL,
    file_size INTEGER DEFAULT 0,
    description TEXT DEFAULT '',
    extracted_content TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE uploaded_files ADD COLUMN IF NOT EXISTS session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE;
-- 4. 课件生成结果表
CREATE TABLE IF NOT EXISTS courseware_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4.5 产出文件表（记录每次生成的具体文件）
CREATE TABLE IF NOT EXISTS outputed_files (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID REFERENCES users(id) ON DELETE CASCADE,
    session_id    UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    courseware_id UUID REFERENCES courseware_results(id) ON DELETE SET NULL,
    kind          VARCHAR(20) NOT NULL, -- ppt/word/game/other
    filename      VARCHAR(500) NOT NULL,
    file_path     VARCHAR(1000) NOT NULL,
    file_size     INTEGER DEFAULT 0,
    metadata_json JSONB,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- 5. 知识库文档表
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID REFERENCES users (id) ON DELETE CASCADE,
    filename VARCHAR(500) NOT NULL,
    description TEXT DEFAULT '',
    file_path VARCHAR(1000) NOT NULL,
    chunk_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. 知识库向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    doc_id UUID NOT NULL REFERENCES knowledge_documents (id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector (1024),
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6.5 会话级 RAG 向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS session_rag_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    turn_index INTEGER NOT NULL DEFAULT 0,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector (1024),
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6.6 跨会话长期 RAG 向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS long_term_rag_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    source_session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
    turn_index INTEGER NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    embedding vector (1024),
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. 教师身份卡表
CREATE TABLE IF NOT EXISTS teacher_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL DEFAULT '',
    grade VARCHAR(50) NOT NULL DEFAULT '',
    subject VARCHAR(50) NOT NULL DEFAULT '',
    gender VARCHAR(10) NOT NULL DEFAULT '',
    age INTEGER,
    teaching_years INTEGER,
    region VARCHAR(100) NOT NULL DEFAULT '',
    teaching_styles JSONB DEFAULT '[]',
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. 用户 API Key 配置表
CREATE TABLE IF NOT EXISTS user_api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid (),
    user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL DEFAULT '',
    provider_name VARCHAR(100) NOT NULL DEFAULT '',
    api_key VARCHAR(500) NOT NULL DEFAULT '',
    base_url VARCHAR(500) NOT NULL DEFAULT '',
    model_name VARCHAR(100) NOT NULL DEFAULT '',
    config_type VARCHAR(50) NOT NULL DEFAULT 'default',
    notes VARCHAR(500) NOT NULL DEFAULT '',
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS config_type VARCHAR(50) NOT NULL DEFAULT 'default';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS notes VARCHAR(500) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS model_type VARCHAR(50) NOT NULL DEFAULT 'text';

-- ========================================
-- 索引
-- ========================================
CREATE INDEX IF NOT EXISTS idx_teacher_profiles_user_id ON teacher_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_user_api_keys_user_id ON user_api_keys(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_session_time ON chat_messages(session_id, created_at);
CREATE INDEX IF NOT EXISTS idx_courseware_session ON courseware_results(session_id);
CREATE INDEX IF NOT EXISTS idx_outputed_files_session_time ON outputed_files(session_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_updated ON chat_sessions(updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_pinned ON chat_sessions(is_pinned, pinned_at DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON knowledge_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_session_rag_chunks_session_id ON session_rag_chunks(session_id);
CREATE INDEX IF NOT EXISTS idx_long_term_rag_chunks_user_id ON long_term_rag_chunks(user_id);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_uploaded_files_user ON uploaded_files(user_id);
CREATE INDEX IF NOT EXISTS idx_outputed_files_user ON outputed_files(user_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_user ON knowledge_documents(user_id);

-- ========================================
-- 9. 个人知识库表
-- ========================================
CREATE TABLE IF NOT EXISTS personal_libraries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    description TEXT DEFAULT '',
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 10. 个人知识库文档表
CREATE TABLE IF NOT EXISTS personal_library_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    library_id UUID NOT NULL REFERENCES personal_libraries(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename VARCHAR(500) NOT NULL,
    description TEXT DEFAULT '',
    file_path VARCHAR(1000),
    chunk_count INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 11. 个人知识库向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS personal_library_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id UUID NOT NULL REFERENCES personal_library_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ========================================
-- 个人知识库索引
-- ========================================
CREATE INDEX IF NOT EXISTS idx_personal_libraries_user_id ON personal_libraries(user_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_documents_library_id ON personal_library_documents(library_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_documents_user_id ON personal_library_documents(user_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_doc_id ON personal_library_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_embedding ON personal_library_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
