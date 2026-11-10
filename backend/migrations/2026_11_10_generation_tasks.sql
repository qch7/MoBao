-- API 启动时 create_all 也会创建此表。本脚本供单独部署 Worker 的环境执行。
CREATE TABLE IF NOT EXISTS generation_tasks (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    courseware_id UUID NOT NULL REFERENCES courseware_results(id) ON DELETE CASCADE,
    retry_of_id UUID UNIQUE REFERENCES generation_tasks(id) ON DELETE SET NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'queued',
    stage VARCHAR(100) NOT NULL DEFAULT '等待生成',
    request_json JSONB NOT NULL,
    steps JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    worker_id UUID,
    heartbeat_at TIMESTAMPTZ,
    recovery_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_generation_tasks_queue ON generation_tasks(status, created_at);
CREATE INDEX IF NOT EXISTS idx_generation_tasks_session ON generation_tasks(session_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS uq_generation_tasks_active_session
    ON generation_tasks(session_id) WHERE status IN ('queued', 'running');
