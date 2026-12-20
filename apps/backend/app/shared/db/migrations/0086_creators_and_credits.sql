-- 0086 · 通用创作者 / 资源署名：替代 resources.author、audio_artists、persons 三条实体线。
-- 角色注册表与类型能力是代码常量（domain/credits.py、domain/type_profile.py）。
-- 既有数据由 creator_backfill 幂等回填；这里只建表、加关联列与索引。

CREATE TABLE creators (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  kind        TEXT NOT NULL DEFAULT 'person'
              CHECK (kind IN ('person', 'organization', 'other')),
  name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
  sort_name   TEXT,
  mbid        TEXT,
  bio         TEXT NOT NULL DEFAULT '',
  avatar_url  TEXT NOT NULL DEFAULT '',
  links       TEXT NOT NULL DEFAULT '[]',
  source      TEXT NOT NULL DEFAULT 'manual',
  created_at  TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX ux_creators_mbid
  ON creators(mbid) WHERE mbid IS NOT NULL;
CREATE INDEX ix_creators_name ON creators(name COLLATE NOCASE);
CREATE INDEX ix_creators_sort_name ON creators(sort_name COLLATE NOCASE);

CREATE TABLE resource_credits (
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  creator_id  INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK (length(trim(role)) > 0),
  position    INTEGER NOT NULL DEFAULT 0,
  credit      TEXT,
  source      TEXT NOT NULL DEFAULT 'manual',
  PRIMARY KEY (resource_id, creator_id, role)
);
CREATE INDEX ix_resource_credits_creator ON resource_credits(creator_id, role);
CREATE INDEX ix_resource_credits_role ON resource_credits(role);

ALTER TABLE audio_artists ADD COLUMN creator_id INTEGER REFERENCES creators(id) ON DELETE SET NULL;
CREATE INDEX ix_audio_artists_creator ON audio_artists(creator_id);

ALTER TABLE persons ADD COLUMN creator_id INTEGER REFERENCES creators(id) ON DELETE SET NULL;
CREATE INDEX ix_persons_creator ON persons(creator_id);

-- 每个旧来源对象只回填一次：用户删除/改名后重启不会把旧数据重新造回来。
CREATE TABLE creator_backfill_marks (
  scope      TEXT NOT NULL,
  key        TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (scope, key)
);
