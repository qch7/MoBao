-- 个人知识库分享功能迁移脚本
-- 执行时间: 2026-04-08
-- 说明: 添加知识库分享码字段

-- 添加 share_code 字段
ALTER TABLE personal_libraries
ADD COLUMN IF NOT EXISTS share_code VARCHAR(20) UNIQUE;

-- 创建索引加速分享码查询
CREATE INDEX IF NOT EXISTS idx_personal_libraries_share_code ON personal_libraries(share_code) WHERE share_code IS NOT NULL;
