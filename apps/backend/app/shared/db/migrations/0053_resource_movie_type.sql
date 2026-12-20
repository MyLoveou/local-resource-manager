-- 0053 · 新增 movie 资源类型（SQLite 不能改 CHECK，重建 resources）
-- 列对齐 0032/0050 之后的现状：含 sha256、timeline_visible、map_visible、source_name。

PRAGMA foreign_keys=OFF;

CREATE TABLE resources_new (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  type          TEXT NOT NULL CHECK (type IN (
                  'image','video','anime','av','audio','novel','game','model','comic','movie','work_directory'
                )),
  title         TEXT NOT NULL DEFAULT '',
  description   TEXT,
  rating        REAL CHECK (rating BETWEEN 0 AND 10),
  cover_path    TEXT,
  status        TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','trashed','lost')),
  deleted_at    TEXT,
  last_scraped_at TEXT,
  scraped_source TEXT,
  extra         TEXT NOT NULL DEFAULT '{}',
  created_at    TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at    TEXT NOT NULL DEFAULT (datetime('now')),
  category_id   INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  author        TEXT,
  storage_kind  TEXT NOT NULL DEFAULT 'owned'
                CHECK (storage_kind IN ('owned','indexed')),
  synopsis      TEXT,
  sha256        TEXT NOT NULL DEFAULT '',
  timeline_visible INTEGER,
  map_visible   INTEGER,
  source_name   TEXT
);

INSERT INTO resources_new (
  id, type, title, description, rating, cover_path, status, deleted_at,
  last_scraped_at, scraped_source, extra, created_at, updated_at, category_id, author,
  storage_kind, synopsis, sha256, timeline_visible, map_visible, source_name
)
SELECT
  id, type, title, description, rating, cover_path, status, deleted_at,
  last_scraped_at, scraped_source, extra, created_at, updated_at, category_id, author,
  storage_kind, synopsis, sha256, timeline_visible, map_visible, source_name
FROM resources;

DROP TABLE resources;
ALTER TABLE resources_new RENAME TO resources;

CREATE INDEX idx_resources_type ON resources(type);
CREATE INDEX idx_resources_status ON resources(status);
CREATE INDEX IF NOT EXISTS idx_resources_category ON resources(category_id);
CREATE INDEX IF NOT EXISTS idx_resources_status_type_created_id
  ON resources(status, type, created_at, id);
CREATE INDEX IF NOT EXISTS idx_resources_map_visible ON resources(map_visible);
CREATE INDEX IF NOT EXISTS idx_resources_type_status_id
  ON resources(type, status, id);

-- 0050 的 FTS 同步触发器随 DROP TABLE 一并消失，这里重建。
CREATE TRIGGER resources_fts_ai AFTER INSERT ON resources BEGIN
    INSERT INTO resource_fts(rowid, title, author, description, synopsis)
    VALUES (new.id, new.title, new.author, new.description, new.synopsis);
END;
CREATE TRIGGER resources_fts_au AFTER UPDATE ON resources BEGIN
    INSERT INTO resource_fts(resource_fts, rowid, title, author, description, synopsis)
    VALUES ('delete', old.id, old.title, old.author, old.description, old.synopsis);
    INSERT INTO resource_fts(rowid, title, author, description, synopsis)
    VALUES (new.id, new.title, new.author, new.description, new.synopsis);
END;
CREATE TRIGGER resources_fts_ad AFTER DELETE ON resources BEGIN
    INSERT INTO resource_fts(resource_fts, rowid, title, author, description, synopsis)
    VALUES ('delete', old.id, old.title, old.author, old.description, old.synopsis);
END;

PRAGMA foreign_keys=ON;
