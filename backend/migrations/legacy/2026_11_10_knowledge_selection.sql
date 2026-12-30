ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS knowledge_source VARCHAR(20) NOT NULL DEFAULT 'system';
ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS library_id UUID;
