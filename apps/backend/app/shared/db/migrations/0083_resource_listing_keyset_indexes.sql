-- 0083 批5 性能残余：混排列举 keyset 分支需要按 (status, created_at, id) 倒序直接取前 N 条
-- （原先只有 (private, created_at)，status 过滤后仍要排序，OR 游标条件也会退化成 MERGE 全量）。
-- 合集分支同理：collections 之前完全没有 updated_at 索引。
CREATE INDEX IF NOT EXISTS idx_resources_status_created_id
  ON resources(status, created_at, id);

CREATE INDEX IF NOT EXISTS idx_collections_updated_id
  ON collections(updated_at, id);
