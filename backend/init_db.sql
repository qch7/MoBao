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
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE users
ADD COLUMN IF NOT EXISTS username VARCHAR(100) UNIQUE NOT NULL;

ALTER TABLE users
ADD COLUMN IF NOT EXISTS display_name VARCHAR(200) NOT NULL DEFAULT '';

ALTER TABLE users
ADD COLUMN IF NOT EXISTS hashed_password VARCHAR(200) NOT NULL;

ALTER TABLE users
ADD COLUMN IF NOT EXISTS is_admin BOOLEAN DEFAULT FALSE;

ALTER TABLE users
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE users
ADD COLUMN IF NOT EXISTS email VARCHAR(200) NOT NULL DEFAULT '';

ALTER TABLE users
ADD COLUMN IF NOT EXISTS phone VARCHAR(50) NOT NULL DEFAULT '';

ALTER TABLE users
ADD COLUMN IF NOT EXISTS bio TEXT NOT NULL DEFAULT '';

ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar VARCHAR(500);

-- 1. 对话会话表
CREATE TABLE IF NOT EXISTS chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS title VARCHAR(255) NOT NULL DEFAULT '新课件对话';

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS teaching_intent JSONB;

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS rag_context TEXT DEFAULT '';

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS pinned_at TIMESTAMPTZ;

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE chat_sessions
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS blueprint JSONB;

-- 2. 对话消息表
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE chat_messages
ADD COLUMN IF NOT EXISTS session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE chat_messages
ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL;

ALTER TABLE chat_messages
ADD COLUMN IF NOT EXISTS content TEXT NOT NULL;

ALTER TABLE chat_messages ADD COLUMN IF NOT EXISTS reasoning TEXT;

ALTER TABLE chat_messages
ADD COLUMN IF NOT EXISTS attachments JSONB DEFAULT '[]';

ALTER TABLE chat_messages
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 3. 上传文件表
CREATE TABLE IF NOT EXISTS uploaded_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS session_id UUID REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS filename VARCHAR(500) NOT NULL;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS file_type VARCHAR(20) NOT NULL;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS file_path VARCHAR(1000) NOT NULL;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS file_size INTEGER DEFAULT 0;

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS extracted_content TEXT DEFAULT '';

ALTER TABLE uploaded_files
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 4. 课件生成结果表
CREATE TABLE IF NOT EXISTS courseware_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE courseware_results
ADD COLUMN IF NOT EXISTS session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE courseware_results
ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'pending';

ALTER TABLE courseware_results
ADD COLUMN IF NOT EXISTS error_message TEXT;

ALTER TABLE courseware_results
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 4.5 产出文件表（记录每次生成的具体文件）
CREATE TABLE IF NOT EXISTS outputed_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS courseware_id UUID REFERENCES courseware_results (id) ON DELETE SET NULL;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS kind VARCHAR(20) NOT NULL;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS filename VARCHAR(500) NOT NULL;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS file_path VARCHAR(1000) NOT NULL;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS file_size INTEGER DEFAULT 0;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS metadata_json JSONB;

ALTER TABLE outputed_files
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 4.6 课件版本表（支持对话修改版本树）
CREATE TABLE IF NOT EXISTS courseware_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS courseware_id UUID REFERENCES courseware_results (id) ON DELETE SET NULL;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS parent_version_id UUID REFERENCES courseware_versions (id) ON DELETE SET NULL;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS version_num INTEGER NOT NULL DEFAULT 1;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS js_file_path VARCHAR(1000);

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS pptx_file_path VARCHAR(1000);

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS word_file_path VARCHAR(1000);

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS target_kind VARCHAR(20) NOT NULL DEFAULT 'all';

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS user_prompt TEXT;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS ppt_file_id UUID REFERENCES outputed_files (id) ON DELETE SET NULL;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS word_file_id UUID REFERENCES outputed_files (id) ON DELETE SET NULL;

ALTER TABLE courseware_versions
ADD COLUMN IF NOT EXISTS js_file_id UUID REFERENCES outputed_files (id) ON DELETE SET NULL;

-- 5. 知识库文档表
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS filename VARCHAR(500) NOT NULL;

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS file_path VARCHAR(1000) NOT NULL;

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;

ALTER TABLE knowledge_documents
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 6. 知识库向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS doc_id UUID NOT NULL REFERENCES knowledge_documents (id) ON DELETE CASCADE;

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS chunk_index INTEGER NOT NULL;

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS content TEXT NOT NULL;

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS embedding vector (1024);

ALTER TABLE knowledge_chunks ADD COLUMN IF NOT EXISTS metadata JSONB;

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 6.5 会话级 RAG 向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS session_rag_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE;

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS turn_index INTEGER NOT NULL DEFAULT 0;

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS chunk_index INTEGER NOT NULL;

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS content TEXT NOT NULL;

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS embedding vector (1024);

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS metadata JSONB;

ALTER TABLE session_rag_chunks
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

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
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS name VARCHAR(100) NOT NULL DEFAULT '';

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS grade VARCHAR(50) NOT NULL DEFAULT '';

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS subject VARCHAR(50) NOT NULL DEFAULT '';

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS gender VARCHAR(10) NOT NULL DEFAULT '';

ALTER TABLE teacher_profiles ADD COLUMN IF NOT EXISTS age INTEGER;

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS teaching_years INTEGER;

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS region VARCHAR(100) NOT NULL DEFAULT '';

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS teaching_styles JSONB DEFAULT '[]';

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS is_default BOOLEAN DEFAULT FALSE;

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE teacher_profiles
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

-- 8. 用户 API Key 配置表
CREATE TABLE IF NOT EXISTS user_api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS provider VARCHAR(50) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS provider_name VARCHAR(100) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS api_key VARCHAR(500) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS base_url VARCHAR(500) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS model_name VARCHAR(100) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS config_type VARCHAR(50) NOT NULL DEFAULT 'default';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS notes VARCHAR(500) NOT NULL DEFAULT '';

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT FALSE;

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE user_api_keys
ADD COLUMN IF NOT EXISTS model_type VARCHAR(50) NOT NULL DEFAULT 'text';

-- 9. 个人知识库表
CREATE TABLE IF NOT EXISTS personal_libraries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS name VARCHAR(200) NOT NULL;

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS is_default BOOLEAN DEFAULT FALSE;

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS share_code VARCHAR(20) UNIQUE;

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

-- 10. 个人知识库文档表
CREATE TABLE IF NOT EXISTS personal_library_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS library_id UUID NOT NULL REFERENCES personal_libraries (id) ON DELETE CASCADE;

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS filename VARCHAR(500) NOT NULL;

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS description TEXT DEFAULT '';

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS file_path VARCHAR(1000);

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0;

ALTER TABLE personal_library_documents
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- 11. 个人知识库向量块表 (pgvector)
CREATE TABLE IF NOT EXISTS personal_library_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid ()
);

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS doc_id UUID NOT NULL REFERENCES personal_library_documents (id) ON DELETE CASCADE;

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS chunk_index INTEGER NOT NULL;

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS content TEXT NOT NULL;

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS embedding vector (1024);

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS metadata JSONB DEFAULT '{}';

ALTER TABLE personal_library_chunks
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

-- ========================================
-- 索引
-- ========================================
CREATE INDEX IF NOT EXISTS idx_teacher_profiles_user_id ON teacher_profiles (user_id);

CREATE INDEX IF NOT EXISTS idx_user_api_keys_user_id ON user_api_keys (user_id);

CREATE INDEX IF NOT EXISTS idx_messages_session_time ON chat_messages (session_id, created_at);

CREATE INDEX IF NOT EXISTS idx_courseware_session ON courseware_results (session_id);

CREATE INDEX IF NOT EXISTS idx_outputed_files_session_time ON outputed_files (session_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_sessions_updated ON chat_sessions (updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions (user_id);

CREATE INDEX IF NOT EXISTS idx_sessions_pinned ON chat_sessions (
    is_pinned,
    pinned_at DESC,
    updated_at DESC
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON knowledge_chunks (doc_id);

CREATE INDEX IF NOT EXISTS idx_session_rag_chunks_session_id ON session_rag_chunks (session_id);

CREATE INDEX IF NOT EXISTS idx_long_term_rag_chunks_user_id ON long_term_rag_chunks (user_id);

CREATE INDEX IF NOT EXISTS idx_users_username ON users (username);

CREATE INDEX IF NOT EXISTS idx_uploaded_files_user ON uploaded_files (user_id);

CREATE INDEX IF NOT EXISTS idx_outputed_files_user ON outputed_files (user_id);

CREATE INDEX IF NOT EXISTS idx_knowledge_docs_user ON knowledge_documents (user_id);

CREATE INDEX IF NOT EXISTS idx_courseware_versions_session ON courseware_versions (session_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_personal_libraries_user_id ON personal_libraries (user_id);

CREATE INDEX IF NOT EXISTS idx_personal_libraries_share_code ON personal_libraries (share_code) WHERE share_code IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_personal_library_documents_library_id ON personal_library_documents (library_id);

CREATE INDEX IF NOT EXISTS idx_personal_library_documents_user_id ON personal_library_documents (user_id);

CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_doc_id ON personal_library_chunks (doc_id);

CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_embedding ON personal_library_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
