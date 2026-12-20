-- 0049 · 时间线 keyset 分页索引（大库分页/窗口化）
-- 排序键：先按拍摄时间倒序、同时间按资源 id 倒序；无拍摄时间按 id 倒序。
CREATE INDEX IF NOT EXISTS idx_files_role_taken_at_id
  ON files(role, exif_taken_at, id);
CREATE INDEX IF NOT EXISTS idx_resources_type_status_id
  ON resources(type, status, id);
