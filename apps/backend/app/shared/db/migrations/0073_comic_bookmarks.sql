CREATE TABLE comic_bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    page INTEGER NOT NULL CHECK (page >= 0),
    note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (resource_id, page)
);

CREATE INDEX idx_comic_bookmarks_resource ON comic_bookmarks (resource_id, page);
