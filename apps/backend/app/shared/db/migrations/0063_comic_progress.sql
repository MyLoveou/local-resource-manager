-- 0061 · 漫画阅读进度
-- 漫画按“页”阅读：一个 comic 资源的全部页文件属于同一资源，
-- 进度只需记录资源级当前页，不需要像视频那样按 file_id 记录。

CREATE TABLE IF NOT EXISTS comic_progress (
  resource_id  INTEGER PRIMARY KEY REFERENCES resources(id) ON DELETE CASCADE,
  current_page INTEGER NOT NULL DEFAULT 0 CHECK (current_page >= 0),
  total_pages  INTEGER NOT NULL DEFAULT 0 CHECK (total_pages >= 0),
  completed    INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
  updated_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_comic_progress_updated ON comic_progress(updated_at DESC);
