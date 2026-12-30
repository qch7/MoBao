-- ==========================================================================
-- 产出文件版本树 + 副产物绑定 迁移脚本
-- 目标：将版本关系下沉到 outputed_files 表，退役 courseware_versions 表
-- ==========================================================================

-- 1. 加列
ALTER TABLE outputed_files
  ADD COLUMN IF NOT EXISTS parent_file_id UUID REFERENCES outputed_files(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS primary_file_id UUID REFERENCES outputed_files(id) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS user_prompt TEXT,
  ADD COLUMN IF NOT EXISTS seq INTEGER NOT NULL DEFAULT 0;

-- 普通索引（可先安全创建，不涉及数据冲突）
CREATE INDEX IF NOT EXISTS idx_outputed_files_parent ON outputed_files(parent_file_id);
CREATE INDEX IF NOT EXISTS idx_outputed_files_primary ON outputed_files(primary_file_id);
CREATE INDEX IF NOT EXISTS idx_outputed_files_session_kind ON outputed_files(session_id, kind, created_at);

-- 脚本唯一约束：同一主产物最多绑一个 script（primary_file_id 刚加完全是 NULL，此刻安全）
CREATE UNIQUE INDEX IF NOT EXISTS uq_outputed_files_primary_script
  ON outputed_files(primary_file_id) WHERE primary_file_id IS NOT NULL AND kind = 'script';

-- ⚠️ seq 唯一索引延后到回填完成后再建（此刻主产物 seq 全为 0，直接建会冲突）

-- 2. 回填 parent_file_id（从 courseware_versions 的父子关系推导）
-- 对每个 version，若其 X_file_id ≠ parent_version.X_file_id，说明本轮新生成
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'courseware_versions') THEN
    -- PPT 版本链
    WITH pairs AS (
      SELECT v.ppt_file_id AS new_id, p.ppt_file_id AS parent_id
      FROM courseware_versions v
      JOIN courseware_versions p ON v.parent_version_id = p.id
      WHERE v.ppt_file_id IS NOT NULL AND p.ppt_file_id IS NOT NULL
        AND v.ppt_file_id != p.ppt_file_id
      UNION ALL
      -- Word 版本链
      SELECT v.word_file_id, p.word_file_id
      FROM courseware_versions v
      JOIN courseware_versions p ON v.parent_version_id = p.id
      WHERE v.word_file_id IS NOT NULL AND p.word_file_id IS NOT NULL
        AND v.word_file_id != p.word_file_id
      UNION ALL
      -- JS 版本链
      SELECT v.js_file_id, p.js_file_id
      FROM courseware_versions v
      JOIN courseware_versions p ON v.parent_version_id = p.id
      WHERE v.js_file_id IS NOT NULL AND p.js_file_id IS NOT NULL
        AND v.js_file_id != p.js_file_id
    )
    UPDATE outputed_files f
    SET parent_file_id = pairs.parent_id
    FROM pairs WHERE f.id = pairs.new_id;

    -- 3. 回填 primary_file_id（JS → PPT）
    UPDATE outputed_files f
    SET primary_file_id = v.ppt_file_id
    FROM courseware_versions v
    WHERE f.id = v.js_file_id AND v.ppt_file_id IS NOT NULL;

    -- 4. 回填 user_prompt（仅归属到本轮真实新生成的文件）
    UPDATE outputed_files f
    SET user_prompt = v.user_prompt
    FROM courseware_versions v
    LEFT JOIN courseware_versions p ON v.parent_version_id = p.id
    WHERE (f.id = v.ppt_file_id  AND (p.id IS NULL OR p.ppt_file_id  IS DISTINCT FROM v.ppt_file_id))
       OR (f.id = v.word_file_id AND (p.id IS NULL OR p.word_file_id IS DISTINCT FROM v.word_file_id))
       OR (f.id = v.js_file_id   AND (p.id IS NULL OR p.js_file_id   IS DISTINCT FROM v.js_file_id));
  END IF;
END $$;

-- 5. 创建序号计数器表
CREATE TABLE IF NOT EXISTS file_seq_counters (
    session_id UUID NOT NULL,
    kind       VARCHAR(20) NOT NULL,
    next_seq   INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (session_id, kind)
);

-- 6. 回填 seq（按 session_id+kind 分组，按 created_at 排序递增编号）
WITH numbered AS (
  SELECT id, session_id, kind,
         ROW_NUMBER() OVER (PARTITION BY session_id, kind ORDER BY created_at) AS rn
  FROM outputed_files
  WHERE primary_file_id IS NULL  -- 仅主产物需要 seq
)
UPDATE outputed_files f SET seq = numbered.rn
FROM numbered WHERE f.id = numbered.id;

-- 7. seq 回填完成，现在安全建唯一索引
CREATE UNIQUE INDEX IF NOT EXISTS uq_outputed_files_seq
  ON outputed_files(session_id, kind, seq) WHERE primary_file_id IS NULL AND seq > 0;

-- 8. 从已有数据初始化计数器（next_seq = 当前最大 seq + 1）
INSERT INTO file_seq_counters (session_id, kind, next_seq)
SELECT session_id, kind, MAX(seq) + 1
FROM outputed_files
WHERE primary_file_id IS NULL AND seq > 0
GROUP BY session_id, kind
ON CONFLICT (session_id, kind) DO UPDATE SET next_seq = EXCLUDED.next_seq;

-- 9. 删除旧表
DROP TABLE IF EXISTS courseware_versions;
