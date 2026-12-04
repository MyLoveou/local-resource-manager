-- 0050 资源搜索 FTS5（trigram 分词：中文/英文均按 3 字滑窗，支持子串匹配）
-- external content 表：正文仍存 resources，resource_fts 只存倒排索引；
-- 触发器保持 INSERT/UPDATE/DELETE 同步，SQLAlchemy 普通写入即可覆盖。
DROP TRIGGER IF EXISTS resources_fts_ai;
DROP TRIGGER IF EXISTS resources_fts_au;
DROP TRIGGER IF EXISTS resources_fts_ad;
CREATE VIRTUAL TABLE IF NOT EXISTS resource_fts USING fts5(
    title,
    author,
    description,
    synopsis,
    content='resources',
    content_rowid='id',
    tokenize='trigram'
);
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
-- 回填已有资源；rebuild 为 external content 官方重建命令，可重复执行。
INSERT INTO resource_fts(resource_fts) VALUES('rebuild');
