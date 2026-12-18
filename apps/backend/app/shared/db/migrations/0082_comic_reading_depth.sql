-- Original page names (relative to the import root / archive member) for automatic chapter recognition.
CREATE TABLE comic_page_sources (
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  page_index INTEGER NOT NULL CHECK (page_index >= 0),
  name TEXT NOT NULL,
  PRIMARY KEY (resource_id, page_index)
);

-- User-chosen volume covers; a missing row falls back to the first page of the volume's first chapter.
CREATE TABLE comic_volume_covers (
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  volume INTEGER NOT NULL CHECK (volume >= 1),
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (resource_id, volume)
);

CREATE INDEX idx_comic_volume_covers_file ON comic_volume_covers(file_id);
