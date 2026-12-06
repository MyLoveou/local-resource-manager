-- 游戏会话：启动游戏时开一条，进程消失或手动结束时关闭。
-- duration_seconds 在结束时落定；last_seen_at 用于判断是否还在运行。
CREATE TABLE IF NOT EXISTS game_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    ended_at TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'launch'
);

CREATE INDEX IF NOT EXISTS idx_game_sessions_resource
    ON game_sessions (resource_id, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_game_sessions_open
    ON game_sessions (ended_at);
