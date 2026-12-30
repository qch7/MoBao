-- 个人知识库功能迁移脚本
-- 执行时间: 2026-04-07
-- 说明: 添加个人知识库相关的数据库表

-- ─── 1. 个人知识库表 ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS personal_libraries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    description TEXT DEFAULT '',
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_personal_libraries_user_id ON personal_libraries(user_id);

-- ─── 2. 个人知识库文档表 ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS personal_library_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    library_id UUID NOT NULL REFERENCES personal_libraries(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename VARCHAR(500) NOT NULL,
    description TEXT DEFAULT '',
    file_path VARCHAR(1000),
    chunk_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_personal_library_documents_library_id ON personal_library_documents(library_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_documents_user_id ON personal_library_documents(user_id);

-- ─── 3. 个人知识库向量块表 ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS personal_library_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id UUID NOT NULL REFERENCES personal_library_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector(1024),
    metadata_ JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_doc_id ON personal_library_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_personal_library_chunks_embedding ON personal_library_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ─── 4. 添加更新时间触发器 ────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

DROP TRIGGER IF EXISTS update_personal_libraries_updated_at ON personal_libraries;
CREATE TRIGGER update_personal_libraries_updated_at
    BEFORE UPDATE ON personal_libraries
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ─── 5. 授权说明 ────────────────────────────────────────
-- 个人知识库数据完全隔离：
-- - 每个用户只能访问自己创建的知识库
-- - API 层面通过 user_id 进行权限校验
-- - 删除用户时级联删除其所有个人知识库数据
