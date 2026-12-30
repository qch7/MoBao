-- 课件存储逻辑重构 - 数据库迁移脚本
-- 执行时间: 2026-03-31
-- 说明: 
--   1. outputed_files 新增 metadata 字段（JSONB）
--   2. courseware_results 删除 ppt_path/word_path/game_path/ppt_outline/lesson_plan 字段

-- ================================================================
-- 步骤 1：在 outputed_files 表添加 metadata_json 列
-- ================================================================
ALTER TABLE outputed_files ADD COLUMN IF NOT EXISTS metadata_json JSONB;

-- ================================================================
-- 步骤 2：（可选）将现有 courseware_results 中的数据迁移到 outputed_files
-- 如果你有历史数据需要保留，先执行这一步
-- ================================================================
-- UPDATE outputed_files AS o
-- SET metadata = CASE
--     WHEN o.kind = 'ppt' THEN c.ppt_outline
--     WHEN o.kind = 'word' THEN c.lesson_plan
--     ELSE NULL
-- END
-- FROM courseware_results AS c
-- WHERE o.courseware_id = c.id
--   AND o.kind IN ('ppt', 'word')
--   AND (c.ppt_outline IS NOT NULL OR c.lesson_plan IS NOT NULL);

-- ================================================================
-- 步骤 3：从 courseware_results 表删除旧字段
-- ================================================================
ALTER TABLE courseware_results DROP COLUMN IF EXISTS ppt_path;
ALTER TABLE courseware_results DROP COLUMN IF EXISTS word_path;
ALTER TABLE courseware_results DROP COLUMN IF EXISTS game_path;
ALTER TABLE courseware_results DROP COLUMN IF EXISTS ppt_outline;
ALTER TABLE courseware_results DROP COLUMN IF EXISTS lesson_plan;
