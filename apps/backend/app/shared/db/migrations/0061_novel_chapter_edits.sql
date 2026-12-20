-- 小说章节编辑覆盖：按资源+章节序号保存用户改写的标题/正文
CREATE TABLE IF NOT EXISTS novel_chapter_edits (
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  chapter_index INTEGER NOT NULL,
  title TEXT,
  content TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (resource_id, chapter_index)
);

CREATE INDEX IF NOT EXISTS idx_novel_chapter_edits_resource
  ON novel_chapter_edits(resource_id);
