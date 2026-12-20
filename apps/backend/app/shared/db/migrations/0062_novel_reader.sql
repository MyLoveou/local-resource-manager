-- 小说阅读增强：清理规则、规则命中记录、阅读进度、编辑审计
CREATE TABLE IF NOT EXISTS novel_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  pattern TEXT NOT NULL,
  replacement TEXT NOT NULL DEFAULT '',
  enabled INTEGER NOT NULL DEFAULT 1,
  builtin INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS novel_rule_hits (
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  rule_id INTEGER NOT NULL REFERENCES novel_rules(id) ON DELETE CASCADE,
  matches INTEGER NOT NULL DEFAULT 0,
  last_applied_at TEXT NOT NULL,
  PRIMARY KEY (resource_id, rule_id)
);

CREATE TABLE IF NOT EXISTS novel_progress (
  resource_id INTEGER PRIMARY KEY REFERENCES resources(id) ON DELETE CASCADE,
  mode TEXT NOT NULL DEFAULT 'native',
  locator_type TEXT NOT NULL DEFAULT 'text',
  locator TEXT,
  percent REAL NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS novel_edit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  chapter_index INTEGER NOT NULL,
  action TEXT NOT NULL,
  detail TEXT,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_novel_edit_log_resource
  ON novel_edit_log(resource_id, created_at);

INSERT INTO novel_rules(name, pattern, replacement, enabled, builtin, created_at, updated_at)
SELECT '下载站页眉', '^本书下载自.*$', '', 1, 1, datetime('now'), datetime('now')
WHERE NOT EXISTS (SELECT 1 FROM novel_rules WHERE builtin = 1 AND name = '下载站页眉');

INSERT INTO novel_rules(name, pattern, replacement, enabled, builtin, created_at, updated_at)
SELECT '备用地址', '^备用地址[：:].*$', '', 1, 1, datetime('now'), datetime('now')
WHERE NOT EXISTS (SELECT 1 FROM novel_rules WHERE builtin = 1 AND name = '备用地址');

INSERT INTO novel_rules(name, pattern, replacement, enabled, builtin, created_at, updated_at)
SELECT '合作导航', '^合作导航资源网站.*$', '', 1, 1, datetime('now'), datetime('now')
WHERE NOT EXISTS (SELECT 1 FROM novel_rules WHERE builtin = 1 AND name = '合作导航');

INSERT INTO novel_rules(name, pattern, replacement, enabled, builtin, created_at, updated_at)
SELECT '搜书吧域名', '(?i)^.*(soushu\d*\.com|daohangux\.com).*$', '', 1, 1, datetime('now'), datetime('now')
WHERE NOT EXISTS (SELECT 1 FROM novel_rules WHERE builtin = 1 AND name = '搜书吧域名');

INSERT INTO novel_rules(name, pattern, replacement, enabled, builtin, created_at, updated_at)
SELECT '公众号引流', '^.*(公众号|微信搜索|QQ群)[：: ].*$', '', 1, 1, datetime('now'), datetime('now')
WHERE NOT EXISTS (SELECT 1 FROM novel_rules WHERE builtin = 1 AND name = '公众号引流');
