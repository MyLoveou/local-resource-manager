-- 通用系列：跨资源类型的作品系列（例如电影三部曲），与番剧的季/集无关。

CREATE TABLE franchises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    cover_file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE franchise_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    franchise_id INTEGER NOT NULL REFERENCES franchises(id) ON DELETE CASCADE,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    note TEXT,
    UNIQUE (franchise_id, resource_id)
);

CREATE INDEX idx_franchise_items_franchise_position ON franchise_items(franchise_id, position);
CREATE INDEX idx_franchise_items_resource ON franchise_items(resource_id);
CREATE INDEX idx_franchises_name ON franchises(name);
