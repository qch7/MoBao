-- 用户偏好设置：PPT 生成引擎选择（agent / codex / python-pptx，NULL 表示跟随服务器默认 PPT_ENGINE）
-- 后端启动时 SQLAlchemy create_all 也会自动创建该表；手动维护数据库时执行本脚本即可。
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id UUID PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    ppt_engine VARCHAR(32),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
