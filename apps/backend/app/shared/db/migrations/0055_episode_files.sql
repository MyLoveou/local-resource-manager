-- 同一集的备选文件：episodes.file_id 仍是默认版本，这里只存附加版本。
CREATE TABLE IF NOT EXISTS episode_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    label TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT,
    UNIQUE(episode_id, file_id)
);

CREATE INDEX IF NOT EXISTS idx_episode_files_episode
    ON episode_files(episode_id, position);
