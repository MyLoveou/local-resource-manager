-- Optional chapter boundaries inside a comic book.
CREATE TABLE comic_chapters (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  start_page INTEGER NOT NULL CHECK (start_page >= 0),
  end_page INTEGER NOT NULL CHECK (end_page >= 0),
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (resource_id, start_page)
);

CREATE INDEX idx_comic_chapters_resource ON comic_chapters(resource_id, start_page);
